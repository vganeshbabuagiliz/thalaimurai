"""A bounded PostgreSQL-backed worker. Provider calls run outside database transactions."""
import asyncio
import logging
from uuid import uuid4
from datetime import timedelta
from sqlalchemy import or_,select
from .models import Exhibit, Asset, Contribution, InterviewQuestion, Invitation, ProcessingJob, TranscriptVersion, new_id
from .interviews import aware,invitation_active,now
from .sarvam import ProviderError,QuestionSet
from .media import MediaUnavailable

logger=logging.getLogger(__name__)

def process_one(app):
 sessions=app.state.sessions
 with sessions() as db:
  job=db.scalar(select(ProcessingJob).where(or_((ProcessingJob.status=="queued") & or_(ProcessingJob.lease_until.is_(None),ProcessingJob.lease_until<now()),(ProcessingJob.status=="running") & (ProcessingJob.lease_until<now()))).order_by(ProcessingJob.created_at).with_for_update(skip_locked=True).limit(1))
  if not job:return False
  job.status="running";job.lease_until=now()+timedelta(minutes=3)
  claim_id=uuid4().hex;job.payload={**job.payload,"_claim":claim_id}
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
  elif kind=="deletion":
   for key in payload.get("keys",[]):app.state.get_storage().delete(key)
   output=True
  elif kind=="transcription":
   if not normalized:raise ProviderError("source_unavailable")
   if duration<=30000:output=provider.transcribe(app.state.get_storage().get(normalized),language)
   else:
    if not provider_job_id:
     provider_job_id=provider.create_batch(language)
     with sessions() as db:
      j=db.get(ProcessingJob,job_id)
      if j.status!="running" or j.payload.get("_claim")!=claim_id:return True
      j.provider_job_id=provider_job_id;j.payload={**j.payload,"batch_stage":"created"};db.commit()
     payload={**payload,"batch_stage":"created"}
    if payload.get("batch_stage")=="created":
     provider.start_batch(provider_job_id,app.state.get_storage().get(normalized))
     with sessions() as db:
      j=db.get(ProcessingJob,job_id)
      if j.status!="running" or j.payload.get("_claim")!=claim_id:return True
      j.payload={**j.payload,"batch_stage":"started"};db.commit()
    output=provider.poll_batch(provider_job_id)
    if output is None:
     with sessions() as db:
      j=db.get(ProcessingJob,job_id)
      if j.status!="running" or j.payload.get("_claim")!=claim_id:return True
      j.status="queued";j.lease_until=now()+timedelta(seconds=5)
      if aware(j.created_at)<now()-timedelta(minutes=30):j.status="failed";j.error_code="provider_timeout"
      db.commit()
     return True
  else:raise ProviderError("unknown_job")
  with sessions() as db:
   c=db.get(Contribution,contribution_id) if contribution_id else None
   inv=None
   if c and kind!="deletion":
    inv=db.scalar(select(Invitation).where(Invitation.id==c.invite_id).with_for_update())
   if c:c=db.scalar(select(Contribution).where(Contribution.id==c.id).with_for_update().execution_options(populate_existing=True))
   if kind=="questions":db.scalar(select(Exhibit).where(Exhibit.id==db.get(ProcessingJob,job_id).exhibit_id).with_for_update())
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
    if j.contribution_id and j.kind=="transcription":
     c=db.get(Contribution,j.contribution_id)
     if c and not c.deleted_at:c.state="transcription_failed"
    db.commit()
  logger.warning("processing_job_failed job_id=%s kind=%s code=%s",job_id,kind,code)
 return True

async def worker(app):
 while True:
  try:did_work=await asyncio.to_thread(process_one,app)
  except asyncio.CancelledError:raise
  except Exception:did_work=False;logger.warning("processing_worker_unavailable")
  await asyncio.sleep(.2 if did_work else 1)
