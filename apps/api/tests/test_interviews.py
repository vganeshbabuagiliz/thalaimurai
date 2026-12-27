from datetime import timedelta
from io import BytesIO
from uuid import uuid4
import wave
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select,func
from app.models import Contribution,Exhibit,Invitation,InterviewQuestion,ProcessingJob,TranscriptVersion,Asset
from app.interviews import CONSENT_VERSION,now
from app.audio import normalize_audio
from app.sarvam import ProviderError,SarvamProvider,StoryOut,Verdict
from test_access import setup,signin,ORIGIN
from test_capture import MemoryStore

def wav(seconds=1):
 b=BytesIO()
 with wave.open(b,"wb") as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b"\0\0"*int(seconds*16000))
 return b.getvalue()

class Provider:
 question_model="test-questions";stt_model="test-stt"
 fail=False;batch_polls=0;created=0
 def questions(self,*_):return [{"en":f"What do you remember about this object, question {i}?","ta":f"இந்தப் பொருளைப் பற்றி உங்களுக்கு என்ன நினைவிருக்கிறது {i}?"} for i in range(3)]
 def speak(self,*_):return wav()
 story_output=None
 rejects=();conflicts=()
 def verify(self,items):
  return Verdict(supported=[i["id"] for i in items if not any(word in i["statement"] for word in self.rejects)],conflicts=list(self.conflicts))
 def story(self,title,sources):
  self.sources=sources
  return StoryOut.model_validate(self.story_output(sources))
 def transcribe(self,*_):
  if self.fail:raise ProviderError("provider_network")
  return "A synthetic original memory."
 def create_batch(self,*_):self.created+=1;return "synthetic-batch"
 def start_batch(self,*_):pass
 def poll_batch(self,*_):
  self.batch_polls+=1
  return None if self.batch_polls==1 else "A synthetic longer memory."

@pytest.fixture
def flow(setup):
 app,curator=setup;app.state.image_store=MemoryStore();app.state.sarvam_provider=Provider();signin(curator,"owner")
 h={"Origin":ORIGIN,"X-CSRF-Token":"test-csrf","Idempotency-Key":str(uuid4())}
 j=curator.post("/api/v1/exhibits/draft/questions/generate",headers=h).json()
 assert app.state.process_jobs_once()
 qs=curator.get("/api/v1/exhibits/draft/questions").json();assert len(qs)==3
 invite=curator.post(f"/api/v1/questions/{qs[0]['id']}/invitations",json={"recipient_label":"Synthetic relative"},headers=h).json()
 with TestClient(app) as c:
  csrf=c.get("/api/v1/auth/options").json()["csrf_token"];ch={"Origin":ORIGIN,"X-CSRF-Token":csrf,"Idempotency-Key":str(uuid4())}
  token=invite["url"].split("#token=")[1]
  assert c.post("/api/v1/invitations/exchange",json={"token":token},headers=ch).status_code==200
  yield app,curator,c,h,ch,invite,qs,j

def consent(c,h):return c.post("/api/v1/interview/consent",json={"accepted":True,"language":"en-IN","policy_version":CONSENT_VERSION},headers=h)
def typed(c,h):return c.post("/api/v1/interview/contribution",data={"text":"A synthetic typed memory."},headers=h)
def audio(c,h,seconds=1):return c.post("/api/v1/interview/contribution",files={"audio":("answer.wav",wav(seconds),"audio/wav")},headers=h)
def version(c):return c.get("/api/v1/interview").json()["contribution"]["transcripts"][-1]["id"]
def submit(c,h,id=None):return c.post("/api/v1/interview/submit",json={"confirmed":True,"transcript_id":id or version(c)},headers=h)

def test_consent_binding_review_submit_and_removal(flow):
 app,owner,c,h,ch,invite,qs,j=flow
 assert audio(c,ch).status_code==403
 assert consent(c,ch).status_code==200
 assert typed(c,ch).status_code==200
 with TestClient(app) as other:
  oh={"Origin":ORIGIN,"X-CSRF-Token":other.get("/api/v1/auth/options").json()["csrf_token"]}
  assert other.post("/api/v1/invitations/exchange",json={"token":invite["url"].split("#token=")[1]},headers=oh).status_code==404
  assert other.get("/api/v1/interview").status_code==404
 before=version(c)
 corrected=c.patch("/api/v1/interview/transcript",json={"text":"A corrected synthetic memory."},headers=ch).json()["id"]
 assert submit(c,ch,before).status_code==409
 result=submit(c,ch,corrected);assert result.status_code==200
 assert submit(c,ch,corrected).json()==result.json()
 assert c.patch("/api/v1/interview/transcript",json={"text":"Cannot change after submit."},headers=ch).status_code==409
 answers=owner.get("/api/v1/exhibits/draft/contributions").json()
 assert answers[0]["transcript"]=="A corrected synthetic memory."
 assert "removal" not in str(answers)
 with app.state.sessions() as db:
  assert db.get(Exhibit,"draft").evidence_revision==1
  assert db.scalar(select(func.count()).select_from(TranscriptVersion))==2
 token=result.json()["removal_url"].split("#token=")[1]
 assert c.delete("/api/v1/interview/contribution",headers=ch).status_code==404
 assert c.post("/api/v1/deletion/exchange",json={"token":token},headers=ch).status_code==200
 assert c.delete("/api/v1/interview/contribution",headers=ch).json()["access_removed"]
 assert owner.get("/api/v1/exhibits/draft/contributions").json()==[]
 app.state.process_jobs_once()
 assert c.get("/api/v1/deletion").json()["cleanup_complete"]
 assert c.get("/api/v1/interview").status_code==404

def test_stt_failure_retains_source_and_correction_keeps_original(flow):
 app,owner,c,h,ch,*_=flow;consent(c,ch);raw=wav()
 assert audio(c,ch).status_code==200
 assert audio(c,ch).status_code==200
 app.state.sarvam_provider.fail=True;app.state.process_jobs_once()
 result=c.get("/api/v1/interview").json();assert result["state"]=="transcription_failed"
 assert c.get(result["contribution"]["audio_url"]).content==raw
 assert c.get(result["contribution"]["audio_url"],headers={"Range":"bytes=0-9"}).status_code==206
 app.state.sarvam_provider.fail=False
 assert c.post("/api/v1/interview/transcribe/retry",headers=ch).status_code==202
 app.state.process_jobs_once();assert c.get("/api/v1/interview").json()["state"]=="review_ready"
 c.patch("/api/v1/interview/transcript",json={"text":"My correction."},headers=ch)
 versions=c.get("/api/v1/interview").json()["contribution"]["transcripts"]
 assert [v["kind"] for v in versions]==["machine_original","contributor_corrected"]
 assert versions[0]["text"]=="A synthetic original memory."
 assert c.get("/api/v1/interview/audio/original").content==raw
 assert owner.get("/api/v1/exhibits/draft/contributions").json()==[]

@pytest.mark.parametrize("role",["viewer","outsider"])
def test_curator_boundaries(flow,role):
 app,owner,c,h,ch,invite,qs,j=flow;signin(owner,role)
 for path in ["/exhibits/draft/questions","/exhibits/draft/invitations","/exhibits/draft/contributions",f"/jobs/{j['id']}"]:
  assert owner.get("/api/v1"+path).status_code==404
 assert owner.post(f"/api/v1/questions/{qs[0]['id']}/invitations",json={},headers=h).status_code==404
 assert owner.post(f"/api/v1/invitations/{invite['id']}/revoke",headers=h).status_code==404

@pytest.mark.parametrize("mode",["expired","revoked"])
def test_invitation_expiry_and_revocation_stop_session(flow,mode):
 app,owner,c,h,ch,invite,*_=flow;consent(c,ch)
 if mode=="revoked":assert owner.post(f"/api/v1/invitations/{invite['id']}/revoke",headers=h).status_code==200
 else:
  with app.state.sessions() as db:db.get(Invitation,invite["id"]).expires_at=now()-timedelta(seconds=1);db.commit()
 assert c.get("/api/v1/interview").status_code==404
 assert typed(c,ch).status_code==404

def test_snapshot_revision_generation_idempotency(flow):
 app,owner,c,h,ch,invite,qs,j=flow
 assert owner.post("/api/v1/exhibits/draft/questions/generate",headers=h).json()["id"]==j["id"]
 q=qs[0];data={"en":"What is a different question?","ta":"இது வேறு ஒரு கேள்வியாக இருக்கிறதா?","revision":q["revision"]}
 assert owner.patch(f"/api/v1/questions/{q['id']}",json=data,headers=h).status_code==200
 assert owner.patch(f"/api/v1/questions/{q['id']}",json=data,headers=h).status_code==409
 assert c.get("/api/v1/interview").json()["question"]["en"]==q["en"]

def test_batch_job_resumes_without_creating_again(flow):
 app,owner,c,h,ch,*_=flow;consent(c,ch);assert audio(c,ch,31).status_code==200
 app.state.process_jobs_once()
 with app.state.sessions() as db:
  j=db.scalar(select(ProcessingJob).where(ProcessingJob.kind=="transcription"));assert j.provider_job_id=="synthetic-batch";assert j.status=="queued";j.lease_until=now()-timedelta(seconds=1);db.commit()
 app.state.process_jobs_once()
 assert app.state.sarvam_provider.created==1
 assert c.get("/api/v1/interview").json()["state"]=="review_ready"

def test_late_result_after_revoke_not_saved(flow):
 app,owner,c,h,ch,invite,*_=flow;consent(c,ch);audio(c,ch)
 def transcribe(*_):
  owner.post(f"/api/v1/invitations/{invite['id']}/revoke",headers=h)
  return "This late response must be discarded."
 app.state.sarvam_provider.transcribe=transcribe;app.state.process_jobs_once()
 with app.state.sessions() as db:assert db.scalar(select(func.count()).select_from(TranscriptVersion))==0

def test_tts_source_scoped_and_private(flow):
 app,owner,c,h,ch,*_=flow;consent(c,ch)
 assert c.post("/api/v1/interview/question-audio",headers=ch).status_code==202
 app.state.process_jobs_once()
 assert c.get("/api/v1/interview/audio/question").content==wav()
 assert c.get("/api/v1/interview/audio/question").headers["cache-control"]=="no-store"
 assert owner.get("/api/v1/interview/audio/question").status_code==404

def test_audio_validation():
 normalized,duration=normalize_audio(wav(),"audio/wav");assert normalized[:4]==b"RIFF" and duration==1000
 for raw,mime in [(b"not audio","audio/wav"),(wav(),"image/jpeg"),(wav(.1),"audio/wav"),(wav(301),"audio/wav")]:
  with pytest.raises(ValueError):normalize_audio(raw,mime)

def test_provider_errors_do_not_reveal_response_or_key(monkeypatch):
 import httpx
 monkeypatch.setenv("SARVAM_API_KEY","synthetic-secret")
 monkeypatch.setattr(httpx,"post",lambda *a,**k:httpx.Response(403,text="private upstream diagnostic"))
 with pytest.raises(ProviderError) as exc:SarvamProvider().questions("Synthetic","Synthetic")
 assert str(exc.value)=="provider_auth"

def test_stale_worker_cannot_overwrite_newer_lease(flow):
 app,owner,c,h,ch,*_=flow;consent(c,ch);audio(c,ch)
 def superseded(*_):
  with app.state.sessions() as db:
   j=db.scalar(select(ProcessingJob).where(ProcessingJob.kind=="transcription"));j.payload={**j.payload,"_claim":"newer-worker"};db.commit()
  return "A stale response."
 app.state.sarvam_provider.transcribe=superseded;app.state.process_jobs_once()
 with app.state.sessions() as db:assert db.scalar(select(func.count()).select_from(TranscriptVersion))==0

def test_expiry_grace_and_revoke(flow):
 from app.jobs import collect_drafts
 app,owner,c,h,ch,inv,*_=flow
 consent(c,ch);audio(c,ch)
 app.state.sarvam_provider.fail=True
 app.state.process_jobs_once()
 with app.state.sessions() as db:
  i=db.get(Invitation,inv["id"])
  i.expires_at=now()-timedelta(hours=23,minutes=59);db.commit()
  collect_drafts(db)
  assert db.scalar(select(Contribution)).original_asset_id
  i.expires_at=now()-timedelta(hours=24);db.commit()
  collect_drafts(db)
 assert app.state.process_jobs_once()
 assert not app.state.image_store.objects

def test_revoke_cleans_prompt_and_original(flow):
 app,owner,c,h,ch,i,*_=flow
 consent(c,ch);c.post("/api/v1/interview/question-audio",headers=ch);app.state.process_jobs_once()
 audio(c,ch);assert len(app.state.image_store.objects)==3
 owner.post("/api/v1/invitations/"+i["id"]+"/revoke",headers=h)
 app.state.process_jobs_once()
 assert not app.state.image_store.objects

@pytest.mark.parametrize("recover",[True,False])
def test_cleanup_backoff(flow,recover):
 from app.jobs import collect_drafts
 app,owner,c,h,ch,i,*_=flow
 consent(c,ch);audio(c,ch);app.state.process_jobs_once()
 token=submit(c,ch).json()["removal_url"].split("#token=")[1]
 with app.state.sessions() as db:
  db.get(Invitation,i["id"]).expires_at=now()-timedelta(days=2);db.commit();collect_drafts(db)
  assert db.scalar(select(Contribution)).state=="submitted"
 c.post("/api/v1/deletion/exchange",json={"token":token},headers=ch)
 c.delete("/api/v1/interview/contribution",headers=ch)
 store=app.state.image_store
 delete=store.delete
 def fail(key):raise RuntimeError()
 store.delete=fail
 for minutes in [1,5,30,120]:
  assert app.state.process_jobs_once()
  assert not app.state.process_jobs_once()
  assert c.get("/api/v1/deletion").json()["state"]=="cleanup_retrying"
  with app.state.sessions() as db:
   j=db.scalar(select(ProcessingJob).where(ProcessingJob.kind=="deletion"))
   assert abs((j.lease_until-now().replace(tzinfo=None)).total_seconds()-minutes*60)<5
   j.lease_until=now()-timedelta(seconds=1);db.commit()
 if recover:store.delete=delete
 app.state.process_jobs_once()
 assert c.get("/api/v1/deletion").json()["state"]==("deleted" if recover else "cleanup_failed")
 assert not app.state.process_jobs_once()

def test_batch_deadline(flow):
 app,owner,c,h,ch,*_=flow
 consent(c,ch);audio(c,ch,31);app.state.process_jobs_once()
 with app.state.sessions() as db:
  j=db.scalar(select(ProcessingJob).where(ProcessingJob.kind=="transcription"))
  j.created_at=now()-timedelta(hours=2);j.payload={**j.payload,"deadline":0};j.lease_until=None;db.commit()
 app.state.process_jobs_once()
 assert c.get("/api/v1/interview").json()["state"]=="transcription_failed"
 c.post("/api/v1/interview/transcribe/retry",headers=ch)
 app.state.process_jobs_once()
 assert c.get("/api/v1/interview").json()["state"]=="review_ready"

def test_relative_returns_after_session_expiry(flow):
 app,owner,c,h,ch,invite,*_=flow;consent(c,ch)
 c.cookies.delete("thalaimurai_session")
 ch["X-CSRF-Token"]=c.get("/api/v1/auth/options").json()["csrf_token"]
 assert c.post("/api/v1/invitations/exchange",json={"token":invite["url"].split("#token=")[1]},headers=ch).status_code==200
 assert typed(c,ch).status_code==200

def test_typed_answer_after_failed_transcription(flow):
 app,owner,c,h,ch,*_=flow;consent(c,ch);audio(c,ch)
 assert typed(c,ch).status_code==409
 app.state.sarvam_provider.fail=True;app.state.process_jobs_once()
 assert typed(c,ch).status_code==200
 assert typed(c,ch).status_code==200
 assert c.post("/api/v1/interview/transcribe/retry",headers=ch).status_code==409
 assert c.get("/api/v1/interview/audio/original").content==wav()
 assert submit(c,ch).status_code==200

def test_missing_final_brace_is_repaired_but_truncation_is_not(monkeypatch):
 provider=SarvamProvider()
 def reply(content):monkeypatch.setattr(provider,"call",lambda *a,**k:{"choices":[{"message":{"content":content}}]})
 reply('{"claims":[],"blocks":[],"quest":{"question_en":"","question_ta":"","rationale":"","person":""}  \n  \n')
 assert provider.story("Synthetic",[]).claims==[]
 reply('{"claims":[],"blocks":[')
 with pytest.raises(ProviderError):provider.story("Synthetic",[])
