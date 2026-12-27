from uuid import uuid4
from sqlalchemy import select,func
from app.models import Claim,ClaimSource,Exhibit,Story
from app.sarvam import ProviderError
from test_interviews import flow,consent,typed,submit  # noqa: F401
from test_access import setup,signin  # noqa: F401

QUOTE="synthetic typed memory"

def proposal(sources):
 ref=sources[-1]["ref"]
 return {"claims":[
   {"id":"a","subject":"lamp","predicate":"remembered as","value":"a memory","status":"reported","conflict":"","sources":[{"ref":ref,"excerpt":QUOTE}]},
   {"id":"b","subject":"lamp","predicate":"made in","value":"1901","status":"reported","conflict":"","sources":[{"ref":ref,"excerpt":"made in 1901"}]},
   {"id":"c","subject":"lamp","predicate":"owner","value":"not known","status":"unknown","conflict":"","sources":[]}],
  "blocks":[{"text":"A relative shared a memory.","claim_ids":["a"]},{"text":"It was made in 1901.","claim_ids":["b"]},{"text":"Its owner is not known.","claim_ids":["c"]}],
  "quest":{"question_en":"Who owned the lamp?","question_ta":"விளக்கு யாருடையது?","rationale":"The owner is not known.","person":"Invented Person"}}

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
 assert [b["text"] for b in story["blocks"]]==["A relative shared a memory.","Not known yet: lamp, owner."]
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

def test_two_accounts_stay_separate_and_unresolved(flow):
 app,owner,c,h,ch,invite,qs,_=flow
 consent(c,ch);c.post("/api/v1/interview/contribution",data={"text":"Bought in 1978."},headers=ch);submit(c,ch)
 second=owner.post(f"/api/v1/questions/{qs[0]['id']}/invitations",json={"recipient_label":"Uncle"},headers=h).json()
 c.post("/api/v1/invitations/exchange",json={"token":second["url"].split("#token=")[1]},headers=ch)
 consent(c,ch);c.post("/api/v1/interview/contribution",data={"text":"Bought in 1982."},headers=ch);submit(c,ch)
 def two(sources):
  claim=lambda i,ref,year:{"id":i,"subject":"lamp","predicate":"bought in","value":year,"status":"reported","conflict":"year" if ref=="S1" else "","sources":[{"ref":ref,"excerpt":f"Bought in {year}."}]}
  return {"claims":[claim("a","S1","1978"),claim("b","S2","1982")],"blocks":[{"text":"It was bought in 1978.","claim_ids":["a"]}],"quest":{"question_en":"Who owned the lamp?","question_ta":"விளக்கு யாருடையது?","rationale":"The owner is not known.","person":"Invented Person"}}
 app.state.sarvam_provider.story_output=two
 owner.post("/api/v1/exhibits/draft/story/generate",headers={**h,"Idempotency-Key":str(uuid4())});app.state.process_jobs_once()
 story=owner.get("/api/v1/exhibits/draft/story").json()["story"]
 assert {x["status"] for x in story["claims"]}=={"conflicted"}
 [block]=story["blocks"]
 assert block["locked"] and "1978" in block["text"] and "1982" in block["text"] and "Uncle" in block["text"]
 assert owner.patch(f"/api/v1/stories/{story['id']}",json={"revision":1,"blocks":[]},headers=h).status_code==422

def test_quest_invites_next_relative_and_answer_refreshes_draft(flow):
 app,owner,c,h,ch,*_=flow
 story,_=draft(app,owner,c,h,ch)
 assert story["quest"]["rationale"]=="The owner is not known." and story["quest"]["person"]==""
 invite=owner.post(f"/api/v1/stories/{story['id']}/quest/invitations",json={"recipient_label":"Aunt"},headers=h)
 assert invite.status_code==201
 c.post("/api/v1/invitations/exchange",json={"token":invite.json()["url"].split("#token=")[1]},headers=ch)
 assert c.get("/api/v1/interview").json()["question"]["en"]=="Who owned the lamp?"
 consent(c,ch);typed(c,ch);submit(c,ch)
 assert owner.get("/api/v1/exhibits/draft/story").json()["story"]["stale"]
 assert owner.post(f"/api/v1/stories/{story['id']}/quest/invitations",json={},headers=h).status_code==409
 assert app.state.process_jobs_once()
 fresh=owner.get("/api/v1/exhibits/draft/story").json()["story"]
 assert fresh["id"]!=story["id"] and not fresh["stale"]

def test_real_quote_that_does_not_support_claim_is_dropped(flow):
 app,owner,c,h,ch,*_=flow
 app.state.sarvam_provider.rejects=("a memory",)
 story,_=draft(app,owner,c,h,ch)
 assert [x["status"] for x in story["claims"]]==["unknown"]
 assert [b["text"] for b in story["blocks"]]==["Not known yet: lamp, owner."]

def test_curator_edit_cannot_add_unsupported_statement(flow):
 app,owner,c,h,ch,*_=flow
 story,_=draft(app,owner,c,h,ch)
 app.state.sarvam_provider.rejects=("1850",)
 path=f"/api/v1/stories/{story['id']}"
 first,unknown=story["blocks"]
 keep={"id":unknown["id"],"text":unknown["text"]}
 bad=owner.patch(path,json={"revision":1,"blocks":[{"id":first["id"],"text":"Made in 1850."},keep]},headers=h)
 assert bad.status_code==422
 assert owner.patch(path,json={"revision":1,"blocks":[{"id":unknown["id"],"text":"The owner was a king."}]},headers=h).status_code==422
 def down(_):raise ProviderError("provider_network")
 app.state.sarvam_provider.verify=down
 assert owner.patch(path,json={"revision":1,"blocks":[{"id":first["id"],"text":"Reworded."},keep]},headers=h).status_code==503
 assert owner.get("/api/v1/exhibits/draft/story").json()["story"]["blocks"]==story["blocks"]

def test_worded_disagreement_and_repeated_claim_ids(flow):
 app,owner,c,h,ch,invite,qs,_=flow
 consent(c,ch);c.post("/api/v1/interview/contribution",data={"text":"My aunt bought it."},headers=ch);submit(c,ch)
 second=owner.post(f"/api/v1/questions/{qs[0]['id']}/invitations",json={},headers=h).json()
 c.post("/api/v1/invitations/exchange",json={"token":second["url"].split("#token=")[1]},headers=ch)
 consent(c,ch);c.post("/api/v1/interview/contribution",data={"text":"My uncle bought it."},headers=ch);submit(c,ch)
 def buyers(sources):
  claim=lambda i,ref,who,predicate:{"id":i,"subject":"lamp","predicate":predicate,"value":who,"status":"reported","conflict":"","sources":[{"ref":ref,"excerpt":f"My {who} bought it."}]}
  return {"claims":[claim("a","S1","aunt","buyer"),claim("a","S1","aunt","buyer"),claim("b","S2","uncle","bought by")],"blocks":[{"text":"An aunt bought it.","claim_ids":["a"]}],
  "quest":{"question_en":"","question_ta":"","rationale":"","person":""}}
 app.state.sarvam_provider.story_output=buyers;app.state.sarvam_provider.conflicts=[["c:a","c:b"]]
 owner.post("/api/v1/exhibits/draft/story/generate",headers={**h,"Idempotency-Key":str(uuid4())});app.state.process_jobs_once()
 story=owner.get("/api/v1/exhibits/draft/story").json()["story"]
 assert [x["status"] for x in story["claims"]]==["conflicted","conflicted"]
 [block]=story["blocks"]
 assert block["locked"] and "aunt" in block["text"] and "uncle" in block["text"]
