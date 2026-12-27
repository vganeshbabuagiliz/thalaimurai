"""Real Sarvam evidence check against planted errors, fictional text only. No database or storage."""
import sys,json
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/"apps/api"))
from dotenv import load_dotenv
load_dotenv(R/"apps/api/.env",override=True)
from app.sarvam import SarvamProvider
BOUGHT="My grandmother bought this lamp in 1978."
TAMIL="இந்த விளக்கு 1982ல் வாங்கியது என்று நினைக்கிறேன்."
# id: (statement, quotes, should the evidence support it)
CASES={
 "c:year":("lamp | year bought | 1978",[BOUGHT],True),
 "c:buyer":("lamp | buyer | grandmother",[BOUGHT],True),
 "c:tamil":("lamp | year bought | 1982",[TAMIL],True),
 "c:wrong_year":("lamp | year bought | 1987",[BOUGHT],False),
 "c:wrong_person":("lamp | buyer | grandfather",[BOUGHT],False),
 "c:unrelated":("lamp | material | brass",["We lit it during Karthigai Deepam."],False),
 "b:faithful":("Our grandmother bought the lamp in 1978.",[BOUGHT],True),
 "b:added_place":("Grandmother bought the lamp in Madurai in 1978.",[BOUGHT],False),
 "b:added_reason":("Grandmother bought the lamp in 1978 for her wedding.",[BOUGHT],False),
 "c:shop":("lamp | where obtained | bought at a temple fair",["We bought it at a temple fair."],True),
 "c:gift":("lamp | how obtained | wedding gift from a neighbour",["A neighbour gave it to us as a wedding gift."],True),
}
verdict=SarvamProvider().verify([{"id":i,"statement":s,"quotes":q} for i,(s,q,_) in CASES.items()])
wrong={i:("accepted" if i in verdict.supported else "rejected") for i,(_,_,ok) in CASES.items() if (i in verdict.supported)!=ok}
groups=[set(g) for g in verdict.conflicts]
found={"worded (fair or gift)":any({"c:shop","c:gift"}<=g for g in groups)}
sys.stdout.reconfigure(encoding="utf-8")
print(json.dumps({"cases":len(CASES),"misjudged":wrong,"conflicts_found":found,"conflicts":verdict.conflicts},indent=1))
if wrong or not all(found.values()):sys.exit(1)
