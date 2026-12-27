from uuid import uuid4
from sqlalchemy import select,func
from app.models import Claim,ClaimSource,Exhibit,Story
from test_interviews import flow,consent,typed,submit  # noqa: F401
from test_access import setup,signin  # noqa: F401

QUOTE="synthetic typed memory"

def proposal(sources):
 ref=sources[-1]["ref"]
 return {"claims":[
   {"id":"a","subject":"lamp","predicate":"remembered as","value":"a memory","status":"reported","sources":[{"ref":ref,"excerpt":QUOTE}]},
   {"id":"b","subject":"lamp","predicate":"made in","value":"1901","status":"reported","sources":[{"ref":ref,"excerpt":"made in 1901"}]},
   {"id":"c","subject":"lamp","predicate":"owner","value":"not known","status":"unknown","sources":[]}],
  "blocks":[{"text":"A relative shared a memory.","claim_ids":["a"]},{"text":"It was made in 1901.","claim_ids":["b"]},{"text":"Its owner is not known.","claim_ids":["c"]}]}

def draft(app,owner,c,h,ch):
 app.state.sarvam_provider.story_output=proposal
 consent(c,ch);typed(c,ch);removal=submit(c,ch).json()["removal_url"]
 assert owner.post("/api/v1/exhibits/draft/story/generate",headers={**h,"Idempotency-Key":str(uuid4())}).status_code==202
 assert app.state.process_jobs_once()
 return owner.get("/api/v1/exhibits/draft/story").json()["story"],removal.split("#token=")[1]

def test_unsupported_claims_removed_and_curator_approval_required(flow):
 app,owner,c,h,ch,*_=flow
 story,_=draft(app,owner,c,h,ch)
 assert story["status"]=="draft"
 assert [b["text"] for b in story["blocks"]]==["A relative shared a memory.","Its owner is not known."]
 assert {x["status"] for x in story["claims"]}=={"reported","unknown"}
 assert "1901" not in str(story)
 assert [s["excerpt"] for x in story["claims"] for s in x["sources"]]==[QUOTE]
 signin(owner,"viewer");assert owner.get("/api/v1/exhibits/draft/story").status_code==404
 signin(owner,"outsider");assert owner.get("/api/v1/exhibits/draft/story").status_code==404
 signin(owner,"owner")
 path=f"/api/v1/stories/{story['id']}"
 assert owner.patch(path,json={"revision":1,"blocks":[{"id":"new","text":"Invented."}]},headers=h).status_code==422
 edited=owner.patch(path,json={"revision":1,"blocks":[{"id":story["blocks"][0]["id"],"text":"One relative remembers it."}]},headers=h).json()
 assert owner.post(path+"/approve",json={"revision":1},headers=h).status_code==409
 assert owner.post(path+"/approve",json={"revision":edited["revision"]},headers=h).json()["status"]=="approved"
 signin(owner,"viewer")
 assert owner.get("/api/v1/exhibits/draft/story").json()["story"]["blocks"][0]["text"]=="One relative remembers it."

def test_removal_withdraws_published_story_and_quotes(flow):
 app,owner,c,h,ch,*_=flow
 story,token=draft(app,owner,c,h,ch)
 owner.post(f"/api/v1/stories/{story['id']}/approve",json={"revision":1},headers=h)
 c.post("/api/v1/deletion/exchange",json={"token":token},headers=ch)
 assert c.delete("/api/v1/interview/contribution",headers=ch).status_code==200
 after=owner.get("/api/v1/exhibits/draft/story").json()
 assert after["published"] is False and after["story"]["status"]=="withdrawn"
 assert after["story"]["blocks"]==[] and after["story"]["claims"]==[]
 signin(owner,"viewer");assert owner.get("/api/v1/exhibits/draft/story").status_code==404
 with app.state.sessions() as db:
  assert db.get(Exhibit,"draft").status=="draft"
  assert db.scalar(select(func.count()).select_from(ClaimSource))==0

def test_evidence_change_during_generation_discards_draft(flow):
 app,owner,c,h,ch,*_=flow
 consent(c,ch);typed(c,ch);submit(c,ch)
 def late(sources):
  with app.state.sessions() as db:db.get(Exhibit,"draft").evidence_revision+=1;db.commit()
  return proposal(sources)
 app.state.sarvam_provider.story_output=late
 owner.post("/api/v1/exhibits/draft/story/generate",headers={**h,"Idempotency-Key":str(uuid4())})
 app.state.process_jobs_once()
 with app.state.sessions() as db:assert db.scalar(select(func.count()).select_from(Story))==0
