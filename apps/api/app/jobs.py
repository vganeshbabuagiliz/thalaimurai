"""A bounded PostgreSQL-backed worker. Provider calls run outside database transactions."""
import asyncio
import logging
from uuid import uuid4
from datetime import timedelta
from sqlalchemy import or_,select
from .models import Exhibit, Asset, Contribution, InterviewQuestion, Invitation, ProcessingJob, TranscriptVersion, new_id
from .interviews import withdraw, invitation_active,now
from .sarvam import ProviderError,QuestionSet
from .media import MediaUnavailable
from .story import check_items,gather_sources,save_story
from .graph import failure

logger=logging.getLogger(__name__)

DELETE_DELAYS = (1, 5, 30, 120)

def collect_drafts(db):
 cutoff=now()-timedelta(hours=24)
 drafts=db.scalars(select(Contribution).join(Invitation,Invitation.id==Contribution.invite_id).where(
  Contribution.deleted_at.is_(None),Contribution.submitted_at.is_(None),
  Invitation.finalized_at.is_(None),or_(Invitation.revoked_at.is_not(None),Invitation.expires_at<=cutoff)
 ).limit(20).with_for_update(skip_locked=True)).all()
 for draft in drafts:withdraw(db,draft)
 db.commit()

def process_one(app):
 sessions=app.state.sessions
 with sessions() as db:
  if getattr(app.state,"next_sweep",None) is None or now()>=app.state.next_sweep:
   collect_drafts(db)
   app.state.next_sweep=now()+timedelta(minutes=1)
  job=db.scalar(select(ProcessingJob).where(or_((ProcessingJob.kind=="deletion") & (ProcessingJob.status=="failed") & (ProcessingJob.attempts<5),(ProcessingJob.status=="queued") & or_(ProcessingJob.lease_until.is_(None),ProcessingJob.lease_until<now()),(ProcessingJob.status=="running") & (ProcessingJob.lease_until<now()))).order_by(ProcessingJob.created_at).with_for_update(skip_locked=True).limit(1))
  if not job:return False
  if job.kind=="deletion" and job.attempts>=5:
   job.status="failed";job.error_code="cleanup_lease_expired"
   db.get(Contribution,job.contribution_id).state="cleanup_failed"
   db.commit()
   logger.error("cleanup_intervention_required job_id=%s",job.id)
   return True
  job.status="running";job.lease_until=now()+timedelta(minutes=15 if job.kind=="story" else 3)  # a story makes many slow provider calls
  claim_id=uuid4().hex;job.payload={**job.payload,"_claim":claim_id}
  if job.kind=="transcription" and "deadline" not in job.payload:
   job.payload={**job.payload,"deadline":(now()+timedelta(minutes=30)).timestamp()}
  if not job.provider_job_id:job.attempts+=1
  job_id=job.id;kind=job.kind;payload=dict(job.payload);contribution_id=job.contribution_id;provider_job_id=job.provider_job_id;db.commit()
 try:
  provider=app.state.sarvam_provider
  with sessions() as db:
   c=db.get(Contribution,contribution_id) if contribution_id else None
   if contribution_id and kind!="deletion":
    inv=db.get(Invitation,c.invite_id) if c else None
    if not c or c.deleted_at or not invitation_active(inv):
     db.get(ProcessingJob,job_id).status="cancelled";db.commit();return True
   language=c.language if c else None
   normalized=c.normalized_blob_key if c else None
   duration=c.duration_ms if c else None
   text=(inv.question_ta if language=="ta-IN" else inv.question_en) if c and kind=="tts" else None
  if kind=="questions":output=QuestionSet.model_validate({"questions":provider.questions(payload["title"],payload["context"])}).questions
  elif kind=="tts":output=provider.speak(text,language)
  elif kind=="story":
   with sessions() as db:
    item=db.get(Exhibit,db.get(ProcessingJob,job_id).exhibit_id)
    title,evidence_revision,sources=item.title,item.evidence_revision,gather_sources(db,item)
   if not any(s["contribution_id"] for s in sources):raise ProviderError("source_unavailable")
   output=provider.story(title,[{"ref":s["ref"],"text":s["text"]} for s in sources])
   verdict=provider.verify(check_items(sources,output))
  elif kind=="deletion":
   for key in payload.get("keys",[]):app.state.get_storage().delete(key)
   output=True
  elif kind=="graph_cleanup":
   from .graph import purge
   with sessions() as db:
    job=db.get(ProcessingJob,job_id)
    item=db.scalar(select(Exhibit).where(Exhibit.id==job.exhibit_id).with_for_update())
    purge(db,item);db.commit()
   output=True
  elif kind=="transcription":
   if not normalized:raise ProviderError("source_unavailable")
   if duration<=30000:output=provider.transcribe(app.state.get_storage().get(normalized),language)
   else:
    if now().timestamp()>=payload["deadline"]:raise ProviderError("provider_timeout")
    if not provider_job_id:
     provider_job_id=provider.create_batch(language)
     with sessions() as db:
      j=db.get(ProcessingJob,job_id,with_for_update=True)
      if j.status!="running" or j.payload.get("_claim")!=claim_id:return True
      j.provider_job_id=provider_job_id;j.payload={**j.payload,"batch_stage":"created"};db.commit()
     payload={**payload,"batch_stage":"created"}
    if payload.get("batch_stage")=="created":
     provider.start_batch(provider_job_id,app.state.get_storage().get(normalized))
     with sessions() as db:
      j=db.get(ProcessingJob,job_id,with_for_update=True)
      if j.status!="running" or j.payload.get("_claim")!=claim_id:return True
      j.payload={**j.payload,"batch_stage":"started"};db.commit()
    output=provider.poll_batch(provider_job_id)
    if now().timestamp()>=payload["deadline"]:raise ProviderError("provider_timeout")
    if output is None:
     with sessions() as db:
      j=db.get(ProcessingJob,job_id,with_for_update=True)
      if j.status!="running" or j.payload.get("_claim")!=claim_id:return True
      j.status="queued";j.lease_until=now()+timedelta(seconds=5)
      db.commit()
     return True
  else:raise ProviderError("unknown_job")
  with sessions() as db:
   c=db.get(Contribution,contribution_id) if contribution_id else None
   inv=None
   if c and kind!="deletion":
    inv=db.scalar(select(Invitation).where(Invitation.id==c.invite_id).with_for_update())
   if c:c=db.scalar(select(Contribution).where(Contribution.id==c.id).with_for_update().execution_options(populate_existing=True))
   if kind in ("questions","story"):item=db.scalar(select(Exhibit).where(Exhibit.id==db.get(ProcessingJob,job_id).exhibit_id).with_for_update())
   j=db.scalar(select(ProcessingJob).where(ProcessingJob.id==job_id).with_for_update().execution_options(populate_existing=True))
   if j.status!="running" or j.payload.get("_claim")!=claim_id:return True
   if c and kind!="deletion":
    if c.deleted_at or not invitation_active(inv):j.status="cancelled";db.commit();return True
   if kind=="questions":
    # An older in-flight generation must not replace questions generated later.
    newer=db.scalar(select(ProcessingJob).where(ProcessingJob.exhibit_id==j.exhibit_id,ProcessingJob.kind=="questions",ProcessingJob.status=="succeeded",ProcessingJob.created_at>j.created_at))
    if not newer:
     for q in db.scalars(select(InterviewQuestion).where(InterviewQuestion.museum_id==j.museum_id,InterviewQuestion.exhibit_id==j.exhibit_id,InterviewQuestion.active.is_(True))).all():q.active=False
     for q in output:db.add(InterviewQuestion(museum_id=j.museum_id,exhibit_id=j.exhibit_id,text_en=q.en,text_ta=q.ta,model=provider.question_model,generation_key=j.id))
   elif kind=="story":
    # Evidence that changed during the call makes this draft obsolete; the change queued its own job.
    if item.evidence_revision!=evidence_revision:j.status="cancelled";db.commit();return True
    save_story(db,item,sources,output,verdict,provider.question_model)
   elif kind=="tts":
    if not c.prompt_asset_id:
     asset_id=new_id();key=f"{c.museum_id}/{c.exhibit_id}/{asset_id}/question.wav";app.state.get_storage().put(key,output,"audio/wav")
     db.add(Asset(id=asset_id,museum_id=c.museum_id,exhibit_id=c.exhibit_id,kind="question_audio",blob_key=key,mime="audio/wav",source_label="AI-generated question audio",byte_size=len(output)));db.flush();c.prompt_asset_id=asset_id
   elif kind=="transcription":
    if not output or len(output)>20000:raise ProviderError("provider_empty_transcript")
    prior=db.scalar(select(TranscriptVersion).where(TranscriptVersion.contribution_id==c.id,TranscriptVersion.kind=="machine_original"))
    if not prior:db.add(TranscriptVersion(museum_id=c.museum_id,exhibit_id=c.exhibit_id,contribution_id=c.id,kind="machine_original",text=output,model=provider.stt_model))
    c.state="review_ready"
   elif kind=="deletion":c.state="deleted"
   j.status="succeeded";j.error_code=None;j.lease_until=None;db.commit()
 except Exception as exc:
  code=exc.code if isinstance(exc,ProviderError) else "storage_unavailable" if isinstance(exc,MediaUnavailable) else "processing_failed"
  with sessions() as db:
   c=db.scalar(select(Contribution).where(Contribution.id==contribution_id).with_for_update()) if contribution_id else None
   j=db.scalar(select(ProcessingJob).where(ProcessingJob.id==job_id).with_for_update())
   if j and j.status=="running" and j.payload.get("_claim")==claim_id:
    j.status="failed";j.error_code=code;j.lease_until=None
    if j.kind=="deletion":
     if j.attempts<=len(DELETE_DELAYS):
      j.status="queued"
      j.lease_until=now()+timedelta(minutes=DELETE_DELAYS[j.attempts-1])
      c.state="cleanup_retrying"
     else:
      c.state="cleanup_failed"
      logger.error("cleanup_intervention_required job_id=%s",job_id)
    if j.kind=="graph_cleanup":
     if j.attempts<=len(DELETE_DELAYS):
      j.status="queued";j.lease_until=now()+timedelta(minutes=DELETE_DELAYS[j.attempts-1])
     else:logger.error("cleanup_intervention_required job_id=%s",job_id)
    if j.contribution_id and j.kind=="transcription":
     c=db.get(Contribution,j.contribution_id)
     if c and not c.deleted_at:c.state="transcription_failed"
    db.commit()
  logger.warning("processing_job_failed job_id=%s kind=%s code=%s error=%s",job_id,kind,code,failure(exc))
 return True

async def worker(app):
 while True:
  try:did_work=await asyncio.to_thread(process_one,app)
  except asyncio.CancelledError:raise
  except Exception as exc:did_work=False;logger.warning("processing_worker_unavailable error=%s",failure(exc))
  await asyncio.sleep(.2 if did_work else 1)
