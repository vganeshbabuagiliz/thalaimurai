"""Private question and invitation workflows with accountless, browser-bound contributions."""
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from typing import Literal
from uuid import UUID

from fastapi import Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .audio import MAX_AUDIO_BYTES, normalize_audio
from .media import MediaUnavailable
from .models import Asset, Contribution, Exhibit, InterviewQuestion, Invitation, ProcessingJob, RemovalReceipt, TranscriptVersion, User, new_id

CONSENT_VERSION="interview-2026-12-v3"
CONSENT_TEXT="Your answer and original recording will be stored in this private family museum. The curator can play your submitted recording. If the curator approves a story that uses your answer, invited museum members can read quoted words and play the recording. Sarvam processes recordings for transcription, produces question audio and uses your reviewed text to draft the story. You can review and correct the transcript before submitting. Save your separate private removal link after submission. Removal withdraws access immediately; storage cleanup and provider/backup retention are reported separately."

# Outlives the 1-hour sign-in session so a relative can come back for as long as the invitation lasts.
ACTOR_COOKIE="thalaimurai_interviewer"

def now(): return datetime.now(timezone.utc)
def aware(value): return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
def token_hash(secret,token,purpose="invite"): return hmac.new(secret.encode(),(purpose+":"+token).encode(),sha256).hexdigest()
def invitation_active(inv): return bool(inv and not inv.revoked_at and aware(inv.expires_at)>now())
def question_json(q): return {"id":q.id,"en":q.text_en,"ta":q.text_ta,"revision":q.revision,"model":q.model}
def job_json(job): return {"id":job.id,"kind":job.kind,"status":job.status,"error_code":job.error_code,"retryable":job.status=="failed" and job.attempts<3}

class QuestionEdit(BaseModel):
 en:str=Field(min_length=5,max_length=600)
 ta:str=Field(min_length=5,max_length=600)
 revision:int=Field(ge=1)
class InviteInput(BaseModel): recipient_label:str=Field(default="",max_length=120)
class TokenInput(BaseModel): token:str=Field(min_length=16,max_length=512)
class ConsentInput(BaseModel):
 accepted:Literal[True]
 language:Literal["ta-IN","en-IN"]
 policy_version:Literal[CONSENT_VERSION]
class TranscriptInput(BaseModel): text:str=Field(min_length=1,max_length=20000)
class SubmitInput(BaseModel):
 confirmed:Literal[True]
 transcript_id:str=Field(min_length=1,max_length=36)

def add_job(session,museum_id,exhibit_id,kind,key,contribution_id=None,payload=None):
 prior=session.scalar(select(ProcessingJob).where(ProcessingJob.museum_id==museum_id,ProcessingJob.kind==kind,ProcessingJob.request_key==key))
 if prior:return prior
 job=ProcessingJob(id=new_id(),museum_id=museum_id,exhibit_id=exhibit_id,kind=kind,request_key=key,contribution_id=contribution_id,payload=payload or {})
 session.add(job);session.flush();return job

def withdraw(session,c):
  if c.deleted_at:return
  keys=[c.normalized_blob_key] if c.normalized_blob_key else []
  asset_ids=[key for key in [c.original_asset_id,c.prompt_asset_id] if key]
  for key in asset_ids:
   asset=session.get(Asset,key)
   if asset:keys.append(asset.blob_key)
  if c.submitted_at:
   from .story import invalidate
   invalidate(session,c)
  c.deleted_at=now();c.state="deleted_cleanup_pending";c.original_asset_id=None;c.prompt_asset_id=None;c.normalized_blob_key=None
  session.execute(delete(TranscriptVersion).where(TranscriptVersion.contribution_id==c.id))
  for job in session.scalars(select(ProcessingJob).where(ProcessingJob.contribution_id==c.id,ProcessingJob.kind!="deletion")).all():job.status="cancelled"
  session.flush()
  for key in asset_ids:
   asset=session.get(Asset,key)
   if asset:session.delete(asset)
  add_job(session,c.museum_id,c.exhibit_id,"deletion",c.id,contribution_id=c.id,payload={"keys":keys})

def cleanup_status(session,c):
  graph=session.scalar(select(ProcessingJob).where(ProcessingJob.kind=="graph_cleanup",ProcessingJob.request_key==c.id,ProcessingJob.museum_id==c.museum_id))
  graph_complete=not graph or graph.status=="succeeded"
  return {"id":c.id,"language":c.language,"state":c.state,"access_removed":bool(c.deleted_at),
          "storage_complete":c.state=="deleted","graph_complete":graph_complete,
          "graph_failed":bool(graph and graph.status=="failed"),"cleanup_complete":c.state=="deleted" and graph_complete}

def audio_response(request,raw,mime):
  headers={"Accept-Ranges":"bytes","Content-Disposition":'inline; filename="recording"'};status=200
  value=request.headers.get("range")
  if value:
   try:
    if not value.startswith("bytes=") or "," in value:raise ValueError()
    start,end=value[6:].split("-",1)
    if not start:lo=max(0,len(raw)-int(end));hi=len(raw)-1
    else:lo=int(start);hi=min(int(end) if end else len(raw)-1,len(raw)-1)
    if lo<0 or lo>=len(raw) or hi<lo:raise ValueError()
   except ValueError:raise HTTPException(416,"This audio range is unavailable.")
   headers["Content-Range"]=f"bytes {lo}-{hi}/{len(raw)}";raw=raw[lo:hi+1];status=206
  return Response(raw,status_code=status,media_type=mime,headers=headers)

def invite_json(inv):return {"id":inv.id,"question_id":inv.question_id,"recipient_label":inv.recipient_label,"expires_at":inv.expires_at.isoformat(),"status":"revoked" if inv.revoked_at else "submitted" if inv.finalized_at else "active" if invitation_active(inv) else "expired"}

def issue_invitation(session,q,label,secret,origin):
  token=secrets.token_urlsafe(32)
  inv=Invitation(id=new_id(),museum_id=q.museum_id,exhibit_id=q.exhibit_id,question_id=q.id,token_hash=token_hash(secret,token),recipient_label=label.strip(),question_en=q.text_en,question_ta=q.text_ta,expires_at=now()+timedelta(days=7))
  session.add(inv);session.commit();return {**invite_json(inv),"url":origin+"/contribute#token="+token}

def register_interview_routes(app,db,actor,mutation,membership,storage,secret,origin):
 def curator_exhibit(session,exhibit_id,user):
  item=session.get(Exhibit,exhibit_id)
  if not item:raise HTTPException(404,"This private resource is unavailable.")
  membership(session,item.museum_id,user.id,curator=True);return item
 def contribution_for(session,invite):return session.scalar(select(Contribution).where(Contribution.invite_id==invite.id).with_for_update().execution_options(populate_existing=True))
 def claim(request):return token_hash(secret,request.state.actor if hasattr(request.state,"actor") else request.cookies.get(ACTOR_COOKIE,""),"actor")
 def interview_scope(request:Request,session:Session=Depends(db)):
  inv=session.scalar(select(Invitation).where(Invitation.id==request.session.get("interview_id","")).with_for_update().execution_options(populate_existing=True))
  if not invitation_active(inv):raise HTTPException(404,"This invitation is unavailable. Ask the person who shared it for a new link.")
  contribution=contribution_for(session,inv)
  if contribution and (not secrets.compare_digest(contribution.claim_hash,claim(request)) or contribution.deleted_at):raise HTTPException(404,"This invitation is unavailable in this browser.")
  return inv,contribution
 def require_draft(scope,consent=True):
  inv,c=scope
  if consent and not c:raise HTTPException(403,"Please agree to the recording and processing consent first.")
  if inv.finalized_at or (c and c.state=="submitted"):raise HTTPException(409,"This contribution has already been submitted.")
  return inv,c
 def transcript_rows(session,c):return session.scalars(select(TranscriptVersion).where(TranscriptVersion.contribution_id==c.id).order_by(TranscriptVersion.created_at,TranscriptVersion.id)).all()
 def scope_receipt(request:Request,session:Session=Depends(db)):
  receipt=session.get(RemovalReceipt,request.session.get("removal_id",""))
  if not receipt:raise HTTPException(404,"This removal link is unavailable.")
  return receipt,session.scalar(select(Contribution).where(Contribution.id==receipt.contribution_id).with_for_update())
 def receipt_link(session,c):
  receipt=session.scalar(select(RemovalReceipt).where(RemovalReceipt.contribution_id==c.id))
  if not receipt:
   receipt=RemovalReceipt(id=new_id(),museum_id=c.museum_id,exhibit_id=c.exhibit_id,contribution_id=c.id,token_hash="pending")
   token=token_hash(secret,receipt.id,"removal-token");receipt.token_hash=token_hash(secret,token,"removal");session.add(receipt);session.flush()
  token=token_hash(secret,receipt.id,"removal-token")
  return origin+"/remove#token="+token

 @app.get("/api/v1/exhibits/{exhibit_id}/questions")
 def questions(exhibit_id:str,user:User=Depends(actor),session:Session=Depends(db)):
  item=curator_exhibit(session,exhibit_id,user)
  return [question_json(q) for q in session.scalars(select(InterviewQuestion).where(InterviewQuestion.exhibit_id==item.id,InterviewQuestion.museum_id==item.museum_id,InterviewQuestion.active.is_(True)).order_by(InterviewQuestion.id)).all()]

 @app.post("/api/v1/exhibits/{exhibit_id}/questions/generate",status_code=202,dependencies=[Depends(mutation)])
 def generate(request:Request,exhibit_id:str,user:User=Depends(actor),session:Session=Depends(db)):
  item=curator_exhibit(session,exhibit_id,user)
  try:key=str(UUID(request.headers.get("Idempotency-Key","")))
  except ValueError:raise HTTPException(400,"Refresh the question screen and try again.")
  payload={"title":item.title,"context":item.context}
  job=add_job(session,item.museum_id,item.id,"questions",user.id+":"+key,payload=payload)
  if job.exhibit_id!=item.id or any(job.payload.get(k)!=v for k,v in payload.items()):raise HTTPException(409,"This request was already used for different object details.")
  session.commit();return job_json(job)

 @app.patch("/api/v1/questions/{question_id}",dependencies=[Depends(mutation)])
 def edit_question(question_id:str,data:QuestionEdit,user:User=Depends(actor),session:Session=Depends(db)):
  q=session.scalar(select(InterviewQuestion).where(InterviewQuestion.id==question_id).with_for_update())
  if not q:raise HTTPException(404,"This question is unavailable.")
  curator_exhibit(session,q.exhibit_id,user)
  if not q.active or q.revision!=data.revision:raise HTTPException(409,"This question has changed. Refresh it before saving.")
  q.text_en=data.en.strip();q.text_ta=data.ta.strip()
  if len(q.text_en)<5 or len(q.text_ta)<5:raise HTTPException(422,"Enter both English and Tamil question text.")
  q.revision+=1;session.commit();return question_json(q)

 @app.post("/api/v1/questions/{question_id}/invitations",status_code=201,dependencies=[Depends(mutation)])
 def invite(question_id:str,data:InviteInput,user:User=Depends(actor),session:Session=Depends(db)):
  q=session.get(InterviewQuestion,question_id)
  if not q or not q.active:raise HTTPException(404,"This question is unavailable.")
  curator_exhibit(session,q.exhibit_id,user)
  return issue_invitation(session,q,data.recipient_label,secret,origin)

 @app.get("/api/v1/exhibits/{exhibit_id}/invitations")
 def invitations(exhibit_id:str,user:User=Depends(actor),session:Session=Depends(db)):
  item=curator_exhibit(session,exhibit_id,user)
  return [invite_json(i) for i in session.scalars(select(Invitation).where(Invitation.exhibit_id==item.id,Invitation.museum_id==item.museum_id).order_by(Invitation.created_at.desc())).all()]

 @app.post("/api/v1/invitations/{invite_id}/revoke",dependencies=[Depends(mutation)])
 def revoke(invite_id:str,user:User=Depends(actor),session:Session=Depends(db)):
  inv=session.scalar(select(Invitation).where(Invitation.id==invite_id).with_for_update())
  if not inv:raise HTTPException(404,"This invitation is unavailable.")
  curator_exhibit(session,inv.exhibit_id,user);inv.revoked_at=now()
  c=contribution_for(session,inv)
  if c and not c.deleted_at and not c.submitted_at and not inv.finalized_at:withdraw(session,c)
  session.commit();return invite_json(inv)

 @app.post("/api/v1/invitations/exchange",dependencies=[Depends(mutation)])
 def exchange(request:Request,response:Response,data:TokenInput,session:Session=Depends(db)):
  inv=session.scalar(select(Invitation).where(Invitation.token_hash==token_hash(secret,data.token)))
  if not invitation_active(inv):raise HTTPException(404,"This invitation is unavailable. Ask the person who shared it for a new link.")
  request.state.actor=request.cookies.get(ACTOR_COOKIE) or secrets.token_urlsafe(32)
  c=contribution_for(session,inv)
  if c and (not secrets.compare_digest(c.claim_hash,claim(request)) or c.deleted_at):raise HTTPException(404,"This invitation is unavailable in this browser.")
  request.session["interview_id"]=inv.id
  response.set_cookie(ACTOR_COOKIE,request.state.actor,max_age=7*24*3600,path="/api/v1",httponly=True,samesite="lax",secure=origin.startswith("https:"))
  return {"ready":True}

 @app.get("/api/v1/interview")
 def interview(scope=Depends(interview_scope),session:Session=Depends(db)):
  inv,c=scope;item=session.get(Exhibit,inv.exhibit_id)
  result={"question":{"en":inv.question_en,"ta":inv.question_ta},"object_title":item.title,"context":item.context,"object_photo_url":"/api/v1/interview/object-photo","expires_at":inv.expires_at.isoformat(),"consent_version":CONSENT_VERSION,"consent_text":CONSENT_TEXT,"language":c.language if c else "ta-IN","state":c.state if c else "consent_required","contribution":None}
  if c:
   versions=transcript_rows(session,c)
   jobs=session.scalars(select(ProcessingJob).where(ProcessingJob.contribution_id==c.id,ProcessingJob.kind.in_(["tts","transcription"])).order_by(ProcessingJob.created_at)).all()
   result["contribution"]={"id":c.id,"state":c.state,"duration_ms":c.duration_ms,"audio_url":"/api/v1/interview/audio/original" if c.original_asset_id else None,"question_audio_url":"/api/v1/interview/audio/question" if c.prompt_asset_id else None,"transcripts":[{"id":v.id,"kind":v.kind,"text":v.text,"accepted":v.accepted} for v in versions],"jobs":[job_json(j) for j in jobs]}
  return result

 @app.get("/api/v1/interview/object-photo")
 def interview_photo(scope=Depends(interview_scope),session:Session=Depends(db)):
  inv,_=scope
  asset=session.scalar(select(Asset).where(Asset.museum_id==inv.museum_id,Asset.exhibit_id==inv.exhibit_id,Asset.kind=="cover",Asset.preview_blob_key.is_not(None)))
  if not asset:raise HTTPException(404,"This photograph is unavailable.")
  return Response(storage().get(asset.preview_blob_key),media_type="image/jpeg")

 @app.post("/api/v1/interview/consent",dependencies=[Depends(mutation)])
 def consent(request:Request,data:ConsentInput,scope=Depends(interview_scope),session:Session=Depends(db)):
  inv,c=require_draft(scope,False)
  if c and c.language!=data.language:raise HTTPException(409,"The interview language is already set in this browser.")
  if not c:
   c=Contribution(id=new_id(),museum_id=inv.museum_id,exhibit_id=inv.exhibit_id,invite_id=inv.id,claim_hash=claim(request),language=data.language,consent_at=now(),consent_version=CONSENT_VERSION)
   session.add(c);session.commit()
  return {"consented":True,"contribution_id":c.id}

 def enqueue(scope,kind,session):
  inv,c=require_draft(scope)
  if kind=="transcription" and not c.original_asset_id:raise HTTPException(409,"Save a recording before requesting transcription.")
  job=add_job(session,c.museum_id,c.exhibit_id,kind,c.id,contribution_id=c.id)
  if job.status=="failed":
   if kind=="transcription" and c.state=="review_ready":raise HTTPException(409,"Your typed answer is saved. Review it before submitting.")
   if job.attempts>=3:raise HTTPException(429,"This request has failed repeatedly. You can type your answer or read the question instead.")
   job.status="queued";job.error_code=None;job.lease_until=None;job.provider_job_id=None;job.payload={}
   if kind=="transcription":c.state="uploaded"
  session.commit();return job_json(job)

 @app.post("/api/v1/interview/question-audio",status_code=202,dependencies=[Depends(mutation)])
 def question_audio(scope=Depends(interview_scope),session:Session=Depends(db)):return enqueue(scope,"tts",session)

 @app.post("/api/v1/interview/contribution",dependencies=[Depends(mutation)])
 def upload(request:Request,audio:UploadFile|None=File(None),text:str|None=Form(None,max_length=10000),scope=Depends(interview_scope),session:Session=Depends(db)):
  inv,c=require_draft(scope)
  try:UUID(request.headers.get("Idempotency-Key",""))
  except ValueError:raise HTTPException(400,"Refresh the interview before trying again.")
  existing=transcript_rows(session,c)
  if audio is None:
   value=(text or "").strip()
   if not value:raise HTTPException(422,"Record an answer or type a response.")
   if existing:
    if existing[-1].text==value:return {"saved":True}
    raise HTTPException(409,"Your typed answer is saved. Use transcript review to edit it.")
   if c.original_asset_id and c.state!="transcription_failed":raise HTTPException(409,"Your recording is saved. Review its transcript or retry transcription.")
   session.add(TranscriptVersion(museum_id=c.museum_id,exhibit_id=c.exhibit_id,contribution_id=c.id,kind="typed",text=value,model="contributor"));c.state="review_ready";session.commit();return {"saved":True}
  if text and text.strip():raise HTTPException(422,"Choose either a recording or a typed answer.")
  raw=audio.file.read(MAX_AUDIO_BYTES+1);mime=(audio.content_type or "").split(";")[0]
  if len(raw)>MAX_AUDIO_BYTES:raise HTTPException(413,"Keep your recording under 25 MB.")
  if c.original_asset_id:
   prior=session.get(Asset,c.original_asset_id)
   if prior.checksum==sha256(raw).hexdigest():return {"saved":True}
   raise HTTPException(409,"Your original recording is already saved. Review its transcript or retry transcription.")
  if existing:raise HTTPException(409,"Your typed answer is saved. Review it before submitting.")
  try:normalized,duration=normalize_audio(raw,mime)
  except ValueError as exc:raise HTTPException(422,str(exc))
  store=storage();asset_id=new_id();original_key=f"{c.museum_id}/{c.exhibit_id}/{asset_id}/original-audio";normalized_key=f"{c.museum_id}/{c.exhibit_id}/{asset_id}/normalized.wav";stored=[]
  try:
   store.put(original_key,raw,mime);stored.append(original_key);store.put(normalized_key,normalized,"audio/wav");stored.append(normalized_key)
   session.add(Asset(id=asset_id,museum_id=c.museum_id,exhibit_id=c.exhibit_id,kind="interview_audio",blob_key=original_key,mime=mime,source_label="Original contributor recording",byte_size=len(raw),checksum=sha256(raw).hexdigest()));session.flush()
   c.original_asset_id=asset_id;c.normalized_blob_key=normalized_key;c.duration_ms=duration;c.state="uploaded"
   add_job(session,c.museum_id,c.exhibit_id,"transcription",c.id,contribution_id=c.id);session.commit()
  except Exception:
   session.rollback()
   for key in stored:
    try:store.delete(key)
    except MediaUnavailable:pass
   raise MediaUnavailable("Your recording could not be saved. Keep the preview and try again.")
  return {"saved":True}

 @app.post("/api/v1/interview/transcribe/retry",status_code=202,dependencies=[Depends(mutation)])
 def retry_transcription(scope=Depends(interview_scope),session:Session=Depends(db)):return enqueue(scope,"transcription",session)

 @app.patch("/api/v1/interview/transcript",dependencies=[Depends(mutation)])
 def correct(data:TranscriptInput,scope=Depends(interview_scope),session:Session=Depends(db)):
  _,c=require_draft(scope)
  if c.state!="review_ready":raise HTTPException(409,"Wait for the transcript before editing it.")
  value=data.text.strip()
  if not value:raise HTTPException(422,"Enter your answer before submitting.")
  versions=transcript_rows(session,c)
  if versions and versions[-1].text==value:return {"id":versions[-1].id}
  version=TranscriptVersion(id=new_id(),museum_id=c.museum_id,exhibit_id=c.exhibit_id,contribution_id=c.id,kind="contributor_corrected",text=value,model="contributor");session.add(version);session.commit();return {"id":version.id}

 @app.post("/api/v1/interview/submit",dependencies=[Depends(mutation)])
 def submit(data:SubmitInput,scope=Depends(interview_scope),session:Session=Depends(db)):
  inv,c=scope
  if not c:raise HTTPException(409,"Review an answer before submitting.")
  if c.state=="submitted":return {"submitted":True,"removal_url":receipt_link(session,c)}
  if c.state!="review_ready":raise HTTPException(409,"Review the transcript before submitting.")
  versions=transcript_rows(session,c)
  if not versions or versions[-1].id!=data.transcript_id:raise HTTPException(409,"The transcript changed. Review the current version before submitting.")
  versions[-1].accepted=True;c.state="submitted";c.submitted_at=now();inv.finalized_at=now()
  item=session.scalar(select(Exhibit).where(Exhibit.id==c.exhibit_id).with_for_update());item.evidence_revision+=1
  if session.scalar(select(ProcessingJob.id).where(ProcessingJob.exhibit_id==item.id,ProcessingJob.kind=="story").limit(1)):
   add_job(session,c.museum_id,c.exhibit_id,"story","revision:"+item.id+":"+str(item.evidence_revision))
  removal=receipt_link(session,c);session.commit();return {"submitted":True,"removal_url":removal}

 @app.get("/api/v1/interview/audio/{kind}")
 def contributor_audio(request:Request,kind:Literal["original","question"],scope=Depends(interview_scope),session:Session=Depends(db)):
  _,c=scope
  asset=session.get(Asset,(c.original_asset_id if kind=="original" else c.prompt_asset_id)) if c else None
  if not asset or asset.museum_id!=c.museum_id or asset.exhibit_id!=c.exhibit_id:raise HTTPException(404,"This recording is unavailable.")
  return audio_response(request,storage().get(asset.blob_key),asset.mime)

 @app.get("/api/v1/jobs/{job_id}")
 def job_status(job_id:str,user:User=Depends(actor),session:Session=Depends(db)):
  job=session.get(ProcessingJob,job_id)
  if not job:raise HTTPException(404,"This request is unavailable.")
  curator_exhibit(session,job.exhibit_id,user);return job_json(job)

 @app.post("/api/v1/jobs/{job_id}/retry",dependencies=[Depends(mutation)])
 def retry_job(job_id:str,user:User=Depends(actor),session:Session=Depends(db)):
  job=session.get(ProcessingJob,job_id)
  if not job or job.kind not in ("questions","story"):raise HTTPException(404,"This request is unavailable.")
  curator_exhibit(session,job.exhibit_id,user)
  if job.status!="failed" or job.attempts>=3:raise HTTPException(409,"This request cannot be retried now.")
  job.status="queued";job.lease_until=None;job.error_code=None;session.commit();return job_json(job)

 @app.get("/api/v1/exhibits/{exhibit_id}/contributions")
 def contributions(exhibit_id:str,user:User=Depends(actor),session:Session=Depends(db)):
  item=curator_exhibit(session,exhibit_id,user);result=[]
  for c in session.scalars(select(Contribution).where(Contribution.museum_id==item.museum_id,Contribution.exhibit_id==item.id,Contribution.state=="submitted",Contribution.deleted_at.is_(None))).all():
   inv=session.get(Invitation,c.invite_id);versions=transcript_rows(session,c)
   result.append({"id":c.id,"contributor_label":inv.recipient_label or "Relative","identity_status":"reported label","language":c.language,"transcript":next((v.text for v in versions if v.accepted),""),"audio_url":f"/api/v1/contributions/{c.id}/audio" if c.original_asset_id else None})
  return result

 @app.get("/api/v1/contributions/{contribution_id}/audio")
 def curator_audio(request:Request,contribution_id:str,user:User=Depends(actor),session:Session=Depends(db)):
  c=session.get(Contribution,contribution_id)
  if not c or c.state!="submitted" or c.deleted_at or not c.original_asset_id:raise HTTPException(404,"This recording is unavailable.")
  curator_exhibit(session,c.exhibit_id,user);asset=session.get(Asset,c.original_asset_id);return audio_response(request,storage().get(asset.blob_key),asset.mime)

 @app.delete("/api/v1/contributions/{contribution_id}",dependencies=[Depends(mutation)])
 def curator_remove(contribution_id:str,user:User=Depends(actor),session:Session=Depends(db)):
  c=session.get(Contribution,contribution_id,with_for_update=True)
  if not c:raise HTTPException(404,"This private resource is unavailable.")
  curator_exhibit(session,c.exhibit_id,user)
  withdraw(session,c);session.commit();return cleanup_status(session,c)

 @app.get("/api/v1/exhibits/{exhibit_id}/removals")
 def removals(exhibit_id:str,user:User=Depends(actor),session:Session=Depends(db)):
  item=curator_exhibit(session,exhibit_id,user)
  return [cleanup_status(session,c) for c in session.scalars(select(Contribution).where(Contribution.exhibit_id==item.id,Contribution.museum_id==item.museum_id,Contribution.deleted_at.is_not(None))).all()]

 @app.post("/api/v1/deletion/exchange",dependencies=[Depends(mutation)])
 def removal_exchange(request:Request,data:TokenInput,session:Session=Depends(db)):
  receipt=session.scalar(select(RemovalReceipt).where(RemovalReceipt.token_hash==token_hash(secret,data.token,"removal")))
  if not receipt:raise HTTPException(404,"This removal link is unavailable.")
  request.session["removal_id"]=receipt.id;return {"ready":True}

 @app.get("/api/v1/deletion")
 def removal_status(scope=Depends(scope_receipt),session:Session=Depends(db)):
  _,c=scope;return cleanup_status(session,c)

 @app.delete("/api/v1/interview/contribution",dependencies=[Depends(mutation)])
 def remove(scope=Depends(scope_receipt),session:Session=Depends(db)):
  _,c=scope
  if c.deleted_at:return {"access_removed":True,"state":c.state}
  withdraw(session,c);session.commit()
  return {"access_removed":True,"state":c.state}
