"""Real Sarvam + isolated local PostgreSQL/Blob check of the story flow, fictional typed answers only."""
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
from app.models import Asset,Claim,ClaimSource,Story,Contribution,TranscriptVersion,ProcessingJob,RemovalReceipt,Invitation,InterviewQuestion,Exhibit,Museum,Membership,CaptureRequest
from app.graph import connection,graph_name
app=create_app(run_worker=False);origin=os.environ["PUBLIC_ORIGIN"];mid=None;report={"synthetic_only":True,"verified_at":datetime.now(timezone.utc).isoformat(),"checks":{}}
def check(response,code=200):
 if response.status_code!=code:raise RuntimeError(f"{response.request.method} {response.request.url.path} -> {response.status_code}")
 return response.json()
def drain():
 while app.state.process_jobs_once():pass
try:
 with TestClient(app,base_url=origin) as owner:
  h={"Origin":origin,"X-CSRF-Token":owner.get("/api/v1/auth/options").json()["csrf_token"]}
  check(owner.post("/api/v1/auth/dev",json={"username":"curator@thalaimurai.local","password":"thalaimurai-dev"},headers=h));h["X-CSRF-Token"]=owner.get("/api/v1/me").json()["csrf_token"]
  def idem():return {**h,"Idempotency-Key":str(uuid4())}
  mid=check(owner.post("/api/v1/museums",json={"title":"Synthetic story verification"},headers=h),201)["id"]
  image=BytesIO();Image.new("RGB",(60,80),"#805538").save(image,"PNG")
  eid=check(owner.post(f"/api/v1/museums/{mid}/exhibits/capture",headers=idem(),data={"title":"Synthetic brass lamp","context":"A fictional brass lamp.","identity_confirmed":"true"},files={"image":("s.png",image.getvalue(),"image/png")}),201)["id"]
  check(owner.post(f"/api/v1/exhibits/{eid}/questions/generate",headers=idem()),202);drain()
  question=check(owner.get(f"/api/v1/exhibits/{eid}/questions"))[0]
  def answer(url,text):
   with TestClient(app,base_url=origin) as relative:
    rh={"Origin":origin,"X-CSRF-Token":relative.get("/api/v1/auth/options").json()["csrf_token"],"Idempotency-Key":str(uuid4())}
    check(relative.post("/api/v1/invitations/exchange",json={"token":url.split("#token=")[1]},headers=rh))
    info=check(relative.get("/api/v1/interview"))
    check(relative.post("/api/v1/interview/consent",json={"accepted":True,"language":"en-IN","policy_version":info["consent_version"]},headers=rh))
    check(relative.post("/api/v1/interview/contribution",data={"text":text},headers=rh))
    version=check(relative.get("/api/v1/interview"))["contribution"]["transcripts"][-1]["id"]
    return check(relative.post("/api/v1/interview/submit",json={"confirmed":True,"transcript_id":version},headers=rh))["removal_url"]
  def invite(label):return check(owner.post(f"/api/v1/questions/{question['id']}/invitations",json={"recipient_label":label},headers=h),201)["url"]
  def story():return check(owner.get(f"/api/v1/exhibits/{eid}/story"))["story"]
  answer(invite("Synthetic aunt"),"My grandmother bought this lamp in 1978. We lit it during Karthigai Deepam.")
  check(owner.post(f"/api/v1/exhibits/{eid}/story/generate",headers=idem()),202);drain()
  first=story();assert first and first["blocks"] and any(c["status"]=="reported" for c in first["claims"]);report["checks"]["source_backed_draft"]=len(first["claims"])
  assert first["quest"];report["checks"]["quest"]=True
  url=check(owner.post(f"/api/v1/stories/{first['id']}/quest/invitations",json={"recipient_label":"Synthetic uncle"},headers=h),201)["url"]
  removal=answer(url,"This lamp was bought in 1982, not earlier.");drain()
  second=story();assert second["id"]!=first["id"] and not second["stale"];report["checks"]["refreshed_after_new_answer"]=True
  conflicts=[c for c in second["claims"] if c["status"]=="conflicted"]
  assert {"1978","1982"}<= {y for y in ("1978","1982") if any(y in c["value"] for c in conflicts)};report["checks"]["conflict_unresolved"]=len(conflicts)
  graph=check(owner.get(f"/api/v1/exhibits/{eid}/graph"));assert graph["engine"]=="apache-age" and {c["id"] for c in graph["relations"]}=={c["id"] for c in second["claims"]};report["checks"]["native_age_with_real_sarvam"]=True
  check(owner.post(f"/api/v1/stories/{second['id']}/approve",json={"revision":second["revision"]},headers=h));report["checks"]["approved"]=True
  with TestClient(app,base_url=origin) as remover:
   rh={"Origin":origin,"X-CSRF-Token":remover.get("/api/v1/auth/options").json()["csrf_token"]}
   check(remover.post("/api/v1/deletion/exchange",json={"token":removal.split("#token=")[1]},headers=rh))
   check(remover.delete("/api/v1/interview/contribution",headers=rh))
  drain();after=story();assert after["status"]=="withdrawn" and not after["claims"];report["checks"]["withdrawn_on_removal"]=True
  report["result"]="passed"
except Exception as exc:
 report["result"]="failed";report["error"]=f"{type(exc).__name__}: {exc}"[:400]
finally:
 if mid:
  with app.state.sessions() as db:
   conn=connection(db);g=graph_name(mid)
   if conn.execute("SELECT 1 FROM ag_catalog.ag_graph WHERE name=%s",(g,)).fetchone():conn.execute("SELECT ag_catalog.drop_graph(%s,true)",(g,))
   keys=[k for a in db.scalars(select(Asset).where(Asset.museum_id==mid)) for k in (a.blob_key,a.preview_blob_key) if k]
   keys+=[c.normalized_blob_key for c in db.scalars(select(Contribution).where(Contribution.museum_id==mid)) if c.normalized_blob_key]
   for model in [ClaimSource,Claim,Story,RemovalReceipt,TranscriptVersion,ProcessingJob,Contribution,Invitation,InterviewQuestion,CaptureRequest,Asset,Exhibit,Membership]:db.execute(delete(model).where(model.museum_id==mid))
   db.execute(delete(Museum).where(Museum.id==mid));db.commit()
  for key in keys:app.state.get_storage().delete(key)
 (R/".local/story-verification.json").write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
app.state.engine.dispose()
if report["result"]!="passed":sys.exit(1)
