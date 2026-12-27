"""Validate and normalize browser recordings while preserving original bytes separately."""
from io import BytesIO
import wave
import av

MAX_AUDIO_BYTES=25*1024*1024
AUDIO_MIMES={"audio/webm","audio/ogg","audio/mp4","audio/mpeg","audio/wav","audio/x-wav","audio/flac"}

def normalize_audio(raw,mime):
 if not raw or len(raw)>MAX_AUDIO_BYTES or mime not in AUDIO_MIMES:raise ValueError("Choose a supported audio recording up to 25 MB.")
 try:
  source=av.open(BytesIO(raw))
  if len(source.streams.audio)!=1 or source.streams.video:raise ValueError("Choose a single audio recording, not a video.")
  resampler=av.AudioResampler(format="s16",layout="mono",rate=16000)
  pcm=bytearray();duration=0.0;frames=0
  for frame in source.decode(audio=0):
   frames+=1
   if frames>100000 or not frame.sample_rate or len(frame.layout.channels)>2:raise ValueError("This recording is not supported.")
   duration+=frame.samples/frame.sample_rate
   if duration>300.1:raise ValueError("Keep your recording to 5 minutes or less.")
   for converted in resampler.resample(frame):pcm.extend(bytes(converted.planes[0])[:converted.samples*2])
  for converted in resampler.resample(None):pcm.extend(bytes(converted.planes[0])[:converted.samples*2])
  source.close()
  if duration<.2 or not pcm:raise ValueError("This recording is empty or too short. Please try again.")
  output=BytesIO()
  with wave.open(output,"wb") as wav:wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(16000);wav.writeframes(bytes(pcm))
  return output.getvalue(),round(duration*1000)
 except ValueError:raise
 except Exception as exc:raise ValueError("This recording could not be opened. Please record again or type your answer.") from exc
