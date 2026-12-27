"""Real provider + isolated local PostgreSQL/Blob interview acceptance check, synthetic only."""
import sys,os,json
from pathlib import Path
from uuid import uuid4
from datetime import datetime,timezone
from io import BytesIO
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"apps/api"))
from dotenv import load_dotenv
load_dotenv(R/"apps/api/.env",override=True)
from fastapi.testclient import TestClient
from sqlalchemy import select,delete
from PIL import Image
from app.main import create_app
from app.models import Asset,Contribution,TranscriptVersion,ProcessingJob,RemovalReceipt,Invitation,InterviewQuestion,Exhibit,Museum,Membership,CaptureRequest,AuthSession
app=create_app(run_worker=False);origin=os.environ["PUBLIC_ORIGIN"];mid=None;keys=[];report={"synthetic_only":True,"verified_at":datetime.now(timezone.utc).isoformat(),"checks":{}}
def check(response,code=200):
 if response.status_code!=code:raise RuntimeError("unexpected_response")
 return response.json()
try:
 with TestClient(app,base_url=origin) as owner,TestClient(app,base_url=origin) as relative:
  h={"Origin":origin,"X-CSRF-Token":owner.get("/api/v1/auth/options").json()["csrf_token"]}
  check(owner.post("/api/v1/auth/dev",json={"username":"curator@thalaimurai.local","password":"thalaimurai-dev"},headers=h));h["X-CSRF-Token"]=owner.get("/api/v1/me").json()["csrf_token"];h["Idempotency-Key"]=str(uuid4())
  museum=check(owner.post("/api/v1/museums",json={"title":"Synthetic interview verification"},headers=h),201);mid=museum["id"]
  image=BytesIO();Image.new("RGB",(60,80),"#805538").save(image,"PNG")
  item=check(owner.post(f"/api/v1/museums/{mid}/exhibits/capture",headers=h,data={"title":"Synthetic brass lamp","context":"Fictional test object. Its owner, dates and occasions of use are unknown.","identity_confirmed":"true"},files={"image":("synthetic.png",image.getvalue(),"image/png")}),201);eid=item["id"]
  job=check(owner.post(f"/api/v1/exhibits/{eid}/questions/generate",headers=h),202);app.state.process_jobs_once()
  assert check(owner.get(f"/api/v1/jobs/{job['id']}"))["status"]=="succeeded"
  questions=check(owner.get(f"/api/v1/exhibits/{eid}/questions"));assert 3<=len(questions)<=5;report["checks"]["real_question_generation"]=len(questions)
  for language in ["en-IN","ta-IN"]:
   relative.cookies.clear();rh={"Origin":origin,"X-CSRF-Token":relative.get("/api/v1/auth/options").json()["csrf_token"],"Idempotency-Key":str(uuid4())}
   inv=check(owner.post(f"/api/v1/questions/{questions[0]['id']}/invitations",json={"recipient_label":"Synthetic test contributor"},headers=h),201)
   check(relative.post("/api/v1/invitations/exchange",json={"token":inv["url"].split("#token=")[1]},headers=rh))
   info=check(relative.get("/api/v1/interview"))
   check(relative.post("/api/v1/interview/consent",json={"accepted":True,"language":language,"policy_version":info["consent_version"]},headers=rh))
   check(relative.post("/api/v1/interview/question-audio",headers=rh),202);app.state.process_jobs_once()
   assert relative.get("/api/v1/interview/audio/question").content[:4]==b"RIFF"
   raw=(R/(".local/sarvam-ta.wav" if language=="ta-IN" else ".local/sarvam-en.wav")).read_bytes()
   check(relative.post("/api/v1/interview/contribution",files={"audio":("synthetic.wav",raw,"audio/wav")},headers=rh));app.state.process_jobs_once()
   info=check(relative.get("/api/v1/interview"));assert info["state"]=="review_ready"
   assert relative.get("/api/v1/interview/audio/original").content==raw
   original=info["contribution"]["transcripts"][0];assert original["kind"]=="machine_original" and original["text"]
   corrected="This is a corrected synthetic test answer." if language=="en-IN" else "இது திருத்தப்பட்ட சோதனைப் பதில்."
   version=check(relative.patch("/api/v1/interview/transcript",json={"text":corrected},headers=rh))
   result=check(relative.post("/api/v1/interview/submit",json={"confirmed":True,"transcript_id":version["id"]},headers=rh))
   answers=check(owner.get(f"/api/v1/exhibits/{eid}/contributions"));assert len(answers)==1 and answers[0]["transcript"]==corrected
   assert owner.get(answers[0]["audio_url"]).content==raw
   assert "removal" not in json.dumps(answers)
   check(relative.post("/api/v1/deletion/exchange",json={"token":result["removal_url"].split("#token=")[1]},headers=rh))
   check(relative.delete("/api/v1/interview/contribution",headers=rh));assert check(owner.get(f"/api/v1/exhibits/{eid}/contributions"))==[]
   app.state.process_jobs_once();assert check(relative.get("/api/v1/deletion"))["cleanup_complete"]
   report["checks"][language]={"question_audio":True,"original_audio_preserved":True,"real_transcript":True,"correction_and_submit":True,"private_receipt_and_cleanup":True}
  # Exercise the grace period on an unsubmitted synthetic recording.
  from app.jobs import collect_drafts
  from app.interviews import now
  from datetime import timedelta
  inv=check(owner.post(f"/api/v1/questions/{questions[0]['id']}/invitations",json={},headers=h),201)
  check(relative.post("/api/v1/invitations/exchange",json={"token":inv["url"].split("#token=")[1]},headers=rh))
  draft=check(relative.post("/api/v1/interview/consent",json={"accepted":True,"language":"en-IN","policy_version":info["consent_version"]},headers=rh))
  check(relative.post("/api/v1/interview/contribution",files={"audio":("synthetic.wav",raw,"audio/wav")},headers=rh))
  with app.state.sessions() as db:
   row=db.get(Contribution,draft["contribution_id"])
   blobs=[row.normalized_blob_key,db.get(Asset,row.original_asset_id).blob_key]
   keys.extend(blobs)
   invitation=db.get(Invitation,inv["id"])
   invitation.expires_at=now()-timedelta(hours=23);db.commit();collect_drafts(db)
   assert all(app.state.get_storage().container.get_blob_client(k).exists() for k in blobs)
   invitation.expires_at=now()-timedelta(hours=24);db.commit();collect_drafts(db)
  assert app.state.process_jobs_once()
  assert not any(app.state.get_storage().container.get_blob_client(k).exists() for k in blobs)
  report["checks"]["expiry_cleanup"]=True
  report["result"]="passed"
except Exception:
 report["result"]="failed";report["error_code"]="integration_check_failed"
finally:
 if mid:
  with app.state.sessions() as db:
   for asset in db.scalars(select(Asset).where(Asset.museum_id==mid)):
    keys.extend(k for k in (asset.blob_key,asset.preview_blob_key) if k)
   for c in db.scalars(select(Contribution).where(Contribution.museum_id==mid)):
    if c.normalized_blob_key:keys.append(c.normalized_blob_key)
   for model in [RemovalReceipt,TranscriptVersion,ProcessingJob,Contribution,Invitation,InterviewQuestion,CaptureRequest,Asset,Exhibit,Membership]:db.execute(delete(model).where(model.museum_id==mid))
   db.execute(delete(Museum).where(Museum.id==mid));db.commit()
  for key in keys:app.state.get_storage().delete(key)
 (R/".local/interview-verification.json").write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
app.state.engine.dispose()
if report["result"]!="passed":sys.exit(1)
