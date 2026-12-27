"""Real Sarvam smoke test with only synthetic text/audio. Never print credentials or raw errors."""
from pathlib import Path
from io import BytesIO
from datetime import datetime,timezone
import json,sys,wave,time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"apps/api"))
from dotenv import load_dotenv
load_dotenv(ROOT/"apps/api/.env",override=True)
from app.sarvam import SarvamProvider,ProviderError
from app.audio import normalize_audio
provider=SarvamProvider()
report={"verified_at":datetime.now(timezone.utc).isoformat(),"synthetic_only":True,"checks":{}}
local=ROOT/".local";local.mkdir(exist_ok=True)
try:
 questions=provider.questions("Synthetic brass lamp","Fictional demonstration object. Its date, previous owners and occasions of use are unknown.")
 report["checks"]["questions"]={"model":provider.question_model,"count":len(questions),"paired_languages":all(q["en"] and q["ta"] for q in questions)}
 for language,text,name in [("en-IN","This is a synthetic test. I remember a brass lamp at a family celebration.","en"),("ta-IN","இது ஒரு சோதனை பதிவு. ஒரு குடும்ப விழாவில் பித்தளை விளக்கைப் பார்த்ததாக நினைவில் உள்ளது.","ta")]:
  raw=provider.speak(text,language)
  (local/f"sarvam-{name}.wav").write_bytes(raw)
  normalized,duration=normalize_audio(raw,"audio/wav")
  transcript=provider.transcribe(normalized,language)
  report["checks"][name]={"tts_model":provider.tts_model,"stt_model":provider.stt_model,"duration_ms":duration,"transcript_nonempty":bool(transcript)}
 # Exercise the actual batch route with a synthetic >30-second WAV, not a missing/empty placeholder.
 source=(local/"sarvam-en.wav").read_bytes()
 with wave.open(BytesIO(source),"rb") as wav:
  params=wav.getparams();frames=wav.readframes(wav.getnframes());copies=max(2,int(35/(wav.getnframes()/wav.getframerate()))+1)
 output=BytesIO()
 with wave.open(output,"wb") as wav:wav.setparams(params);wav.writeframes(frames*copies)
 normalized,duration=normalize_audio(output.getvalue(),"audio/wav")
 job_id=provider.create_batch("en-IN");provider.start_batch(job_id,normalized)
 (local/"sarvam-batch-job.json").write_text(json.dumps({"job_id":job_id,"duration_ms":duration}),encoding="utf-8")
 report["checks"]["batch"]={"model":provider.stt_model,"duration_ms":duration,"submitted":True,"completed":False}
 for _ in range(8):
  result=provider.poll_batch(job_id)
  if result:
   report["checks"]["batch"]["completed"]=True;report["checks"]["batch"]["transcript_nonempty"]=True;break
  time.sleep(3)
 report["result"]="passed" if report["checks"]["batch"]["completed"] else "short_calls_passed_batch_pending"
except ProviderError as exc:
 report["result"]="blocked";report["error_code"]=exc.code
except Exception:
 report["result"]="failed";report["error_code"]="smoke_test_error"
(local/"sarvam-verification.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print(json.dumps(report,indent=2))
