"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { Mic, Square, Volume2, LockKeyhole } from "lucide-react";
import { request } from "../lib/api";
type Version = { id: string; kind: string; text: string; accepted: boolean };
type Interview = {
  object_title: string;
  context: string;
  object_photo_url: string;
  question: { en: string; ta: string };
  consent_text: string;
  consent_version: string;
  language: string;
  state: string;
  contribution: null | {
    audio_url: string | null;
    question_audio_url: string | null;
    transcripts: Version[];
    jobs: { kind: string; status: string; error_code?: string }[];
  };
};
export default function Contribute() {
  const [data, setData] = useState<Interview | null>(null),
    [csrf, setCsrf] = useState(""),
    [lang, setLang] = useState("ta-IN"),
    [agreed, setAgreed] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [boot, setBoot] = useState(true),
    [recording, setRecording] = useState(false),
    [micPending, setMicPending] = useState(false),
    [seconds, setSeconds] = useState(0),
    [preview, setPreview] = useState(""),
    [blob, setBlob] = useState<Blob | null>(null),
    [typed, setTyped] = useState(""),
    [correction, setCorrection] = useState(""),
    [confirmed, setConfirmed] = useState(false),
    [receipt, setReceipt] = useState("");
  const recorder = useRef<MediaRecorder | null>(null),
    stream = useRef<MediaStream | null>(null),
    alive = useRef(true),
    previewRef = useRef(""),
    recordingRequest = useRef(0),
    uploadKey = useRef("");
  const load = useCallback(async () => {
    const result = await request<Interview>("/interview");
    if (alive.current) {
      setData(result);
      setLang(result.language);
    }
  }, []);
  useEffect(() => {
    alive.current = true;
    async function bootup() {
      try {
        const options = await request<{ csrf_token: string }>("/auth/options");
        if (!alive.current) return;
        setCsrf(options.csrf_token);
        const token = new URLSearchParams(location.hash.slice(1)).get("token");
        if (token) {
          await request("/invitations/exchange", {
            csrf: options.csrf_token,
            body: { token },
          });
          history.replaceState(null, "", location.pathname);
        }
        await load();
      } catch (e) {
        if (alive.current)
          setError(
            e instanceof Error
              ? e.message
              : "This invitation could not be opened.",
          );
      } finally {
        if (alive.current) setBoot(false);
      }
    }
    void bootup();
    return () => {
      alive.current = false;
      recordingRequest.current++;
      if (recorder.current?.state === "recording") recorder.current.stop();
      stream.current?.getTracks().forEach((t) => t.stop());
      if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    };
  }, [load]);
  const versions = data?.contribution?.transcripts || [],
    latest = versions.at(-1),
    pending = data?.contribution?.jobs.some((j) =>
      ["queued", "running"].includes(j.status),
    );
  useEffect(() => {
    if (latest) {
      setCorrection(latest.text);
      setConfirmed(false);
    }
  }, [latest?.id]);
  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(() => {
      void load().catch(() =>
        setError(
          "Connection interrupted. Your saved answer is safe. Try checking again.",
        ),
      );
    }, 2000);
    return () => clearInterval(timer);
  }, [pending, load]);
  useEffect(() => {
    if (!recording) return;
    const timer = setInterval(
      () =>
        setSeconds((s) => {
          if (s >= 299) {
            recorder.current?.stop();
            return 300;
          }
          return s + 1;
        }),
      1000,
    );
    return () => clearInterval(timer);
  }, [recording]);
  async function action(work: () => Promise<void>) {
    setError("");
    setBusy(true);
    try {
      await work();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please try again.");
    } finally {
      setBusy(false);
    }
  }
  function clearPreview() {
    if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    previewRef.current = "";
    setPreview("");
    setBlob(null);
    uploadKey.current = "";
  }
  async function start() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError(
        "Recording is unavailable in this browser. Use an HTTPS connection or type your answer below.",
      );
      return;
    }
    const ticket = ++recordingRequest.current;
    setBusy(true);
    setMicPending(true);
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!alive.current || ticket !== recordingRequest.current) {
        media.getTracks().forEach((t) => t.stop());
        return;
      }
      stream.current = media;
      const mime = [
        "audio/webm;codecs=opus",
        "audio/mp4",
        "audio/ogg;codecs=opus",
      ].find((t) => MediaRecorder.isTypeSupported(t));
      const rec = new MediaRecorder(
        media,
        mime ? { mimeType: mime } : undefined,
      );
      recorder.current = rec;
      const chunks: Blob[] = [];
      let size = 0;
      rec.ondataavailable = (e) => {
        if (e.data.size) {
          chunks.push(e.data);
          size += e.data.size;
          if (size > 25 * 1024 * 1024 && rec.state === "recording") rec.stop();
        }
      };
      rec.onstop = () => {
        media.getTracks().forEach((t) => t.stop());
        if (!alive.current) return;
        setRecording(false);
        if (size > 25 * 1024 * 1024) {
          setError(
            "This recording exceeds 25 MB. Please record a shorter answer.",
          );
          return;
        }
        const audio = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
        clearPreview();
        setBlob(audio);
        const url = URL.createObjectURL(audio);
        previewRef.current = url;
        setPreview(url);
      };
      rec.onerror = () => {
        media.getTracks().forEach((t) => t.stop());
        setRecording(false);
        setError(
          "Recording stopped unexpectedly. Try again or type your answer.",
        );
      };
      clearPreview();
      setSeconds(0);
      setRecording(true);
      rec.start(1000);
    } catch {
      setError(
        "Microphone access was not granted. Allow access in your browser and try again, or type your answer below.",
      );
    } finally {
      if (alive.current && ticket === recordingRequest.current) {setBusy(false);setMicPending(false);}
    }
  }
  async function save() {
    await action(async () => {
      const form = new FormData();
      if (blob) form.append("audio", blob, "answer");
      else form.append("text", typed);
      uploadKey.current ||= crypto.randomUUID();
      await request("/interview/contribution", {
        csrf,
        body: form,
        headers: { "Idempotency-Key": uploadKey.current },
      });
      clearPreview();
      await load();
    });
  }
  async function submit() {
    await action(async () => {
      let id = latest!.id;
      if (correction !== latest!.text) {
        const version = await request<{ id: string }>("/interview/transcript", {
          method: "PATCH",
          csrf,
          body: { text: correction },
        });
        id = version.id;
      }
      const result = await request<{ removal_url: string }>(
        "/interview/submit",
        { csrf, body: { confirmed: true, transcript_id: id } },
      );
      setReceipt(result.removal_url);
      await load();
    });
  }
  const ta = lang === "ta-IN";
  return (
    <div className="contributor-shell">
      <header className="contributor-header">
        <div className="brand">
          <span lang="ta">தலைமுறை</span>
          <small>THALAIMURAI</small>
        </div>
        <span className="privacy-note">
          <LockKeyhole size={16} />
          Private invitation
        </span>
      </header>
      <main id="main" className="interview-main">
        {boot ? (
          <p role="status">Opening your invitation…</p>
        ) : (
          <>
            {error && (
              <div className="error" role="alert">
                <p>{error}</p>
                {data && (
                  <button className="quiet" onClick={() => void action(load)}>
                    Check saved answer
                  </button>
                )}
              </div>
            )}
            {data && (
              <>
                <p className="eyebrow">ONE OBJECT. YOUR MEMORIES.</p>
                <h1>{data.object_title}</h1>
                <div className="interview-object">
                  <img src={data.object_photo_url} alt={data.object_title} />
                  <p className="preserve">{data.context}</p>
                </div>
                <section className="panel">
                  <fieldset
                    disabled={data.state !== "consent_required" || busy}
                  >
                    <legend>
                      Choose your language /{" "}
                      <span lang="ta">மொழியைத் தேர்ந்தெடுக்கவும்</span>
                    </legend>
                    <div className="language-options">
                      <label>
                        <input
                          type="radio"
                          name="language"
                          checked={ta}
                          onChange={() => setLang("ta-IN")}
                        />
                        <span lang="ta">தமிழ்</span>
                      </label>
                      <label>
                        <input
                          type="radio"
                          name="language"
                          checked={!ta}
                          onChange={() => setLang("en-IN")}
                        />
                        English
                      </label>
                    </div>
                  </fieldset>
                  <h2 lang={ta ? "ta" : "en"}>
                    {ta ? data.question.ta : data.question.en}
                  </h2>
                  {data.state === "consent_required" ? (
                    <>
                      <h3>
                        Before you begin /{" "}
                        <span lang="ta">தொடங்குவதற்கு முன்</span>
                      </h3>
                      <p>{data.consent_text}</p>
                      <p lang="ta">
                        உங்கள் பதிலும் அசல் குரல் பதிவும் தனிப்பட்ட குடும்ப
                        அருங்காட்சியகத்தில் சேமிக்கப்படும். Sarvam பதிவை எழுத்தாக
                        மாற்றும். அனுப்பும் முன் உரையைச் சரிபார்த்து திருத்தலாம். பிறகு
                        உங்கள் பதிலை நீக்குவதற்கான தனிப்பட்ட இணைப்பைச் சேமிக்கவும்.
                      </p>
                      <label className="check-row">
                        <input
                          type="checkbox"
                          checked={agreed}
                          onChange={(e) => setAgreed(e.target.checked)}
                        />
                        <span>
                          I agree to recording, storage and processing /{" "}
                          <span lang="ta">நான் ஒப்புக்கொள்கிறேன்</span>
                        </span>
                      </label>
                      <p className="muted">
                        You can decline by closing this page. Nothing is
                        recorded before you agree.
                      </p>
                      <button
                        disabled={!agreed || busy}
                        onClick={() =>
                          void action(async () => {
                            await request("/interview/consent", {
                              csrf,
                              body: {
                                accepted: true,
                                language: lang,
                                policy_version: data.consent_version,
                              },
                            });
                            await load();
                          })
                        }
                      >
                        {ta ? "தொடங்கலாம்" : "Begin interview"}
                      </button>
                    </>
                  ) : (
                    <>
                      {data.contribution?.question_audio_url ? (
                        <>
                          <p>
                            Listen to the question /{" "}
                            <span lang="ta">கேள்வியைக் கேளுங்கள்</span>
                          </p>
                          <audio
                            controls
                            preload="none"
                            src={data.contribution.question_audio_url}
                          />
                        </>
                      ) : (
                        data.state !== "submitted" && (
                          <button
                            className="quiet"
                            disabled={busy || pending}
                            onClick={() =>
                              void action(async () => {
                                await request("/interview/question-audio", {
                                  csrf,
                                  body: {},
                                });
                                await load();
                              })
                            }
                          >
                            <Volume2 size={20} />
                            {pending
                              ? "Preparing audio…"
                              : ta
                                ? "கேள்வியைக் கேளுங்கள்"
                                : "Hear the question"}
                          </button>
                        )
                      )}
                      {data.contribution?.jobs
                        .filter(
                          (j) => j.kind === "tts" && j.status === "failed",
                        )
                        .map((j, i) => (
                          <p className="notice" key={i}>
                            Question audio is unavailable ({j.error_code}). You
                            can read the question or try audio again.
                          </p>
                        ))}
                    </>
                  )}
                </section>
                {data.state === "draft" && (
                  <section className="panel recording-panel">
                    <h2>
                      {ta
                        ? "உங்கள் நினைவுகளைச் சொல்லுங்கள்"
                        : "Tell us what you remember"}
                    </h2>
                    <p>
                      Take your time. You can preview and replace your recording
                      before saving. Maximum five minutes or 25 MB.
                    </p>
                    <div className="recording-controls">
                      {recording ? (
                        <button
                          className="record-button recording"
                          onClick={() => recorder.current?.stop()}
                        >
                          <Square size={24} />
                          {ta ? "நிறுத்து" : "Stop recording"}
                        </button>
                      ) : (
                        <button
                          className="record-button"
                          disabled={busy || !!typed}
                          onClick={() => void start()}
                        >
                          <Mic size={26} />
                          {preview
                            ? "Record again"
                            : ta
                              ? "பதிவு செய்"
                              : "Start recording"}
                        </button>
                      )}
                      {micPending && <button
                        className="quiet"
                        onClick={() => {
                          recordingRequest.current++;
                          setMicPending(false);
                          if (recorder.current?.state === "recording")
                            recorder.current.stop();
                          stream.current?.getTracks().forEach((t) => t.stop());
                          setBusy(false);
                          setError(
                            "Recording request cancelled. You can try again or type your answer.",
                          );
                        }}
                      >
                        Cancel microphone request
                      </button>}
                      <span role="timer" aria-label="Recording duration">
                        {Math.floor(seconds / 60)}:
                        {String(seconds % 60).padStart(2, "0")}
                      </span>
                    </div>
                    {preview && (
                      <div>
                        <h3>Preview your recording</h3>
                        <audio controls src={preview} />
                        <button className="quiet" onClick={clearPreview}>
                          Discard recording
                        </button>
                      </div>
                    )}
                    <label>
                      Or type your answer /{" "}
                      <span lang="ta">அல்லது உங்கள் பதிலை எழுதுங்கள்</span>
                      <textarea
                        lang={ta ? "ta" : "en"}
                        disabled={recording || micPending || !!blob}
                        maxLength={10000}
                        value={typed}
                        onChange={(e) => setTyped(e.target.value)}
                      />
                    </label>
                    <button
                      disabled={busy || recording || (!blob && !typed.trim())}
                      onClick={() => void save()}
                    >
                      {busy ? "Saving…" : "Save answer for review"}
                    </button>
                  </section>
                )}
                {["uploaded", "transcription_failed"].includes(data.state) && (
                  <section className="panel">
                    <h2>
                      {data.state === "uploaded"
                        ? "Preparing your transcript…"
                        : "Your recording is safe"}
                    </h2>
                    <p>
                      {data.state === "uploaded"
                        ? "You can keep this page open or return in this browser. Longer recordings may take a few minutes."
                        : "Transcription could not be completed. Retry using the saved original; you do not need to record again."}
                    </p>
                    {data.contribution?.audio_url && (
                      <audio
                        controls
                        preload="none"
                        src={data.contribution.audio_url}
                      />
                    )}{" "}
                    {data.state === "transcription_failed" && (
                      <button
                        disabled={busy}
                        onClick={() =>
                          void action(async () => {
                            await request("/interview/transcribe/retry", {
                              csrf,
                              body: {},
                            });
                            await load();
                          })
                        }
                      >
                        Retry transcription
                      </button>
                    )}
                  </section>
                )}
                {data.state === "review_ready" && latest && (
                  <section className="panel">
                    <h2>
                      {ta ? "உங்கள் பதிலைச் சரிபார்க்கவும்" : "Review your answer"}
                    </h2>
                    {data.contribution?.audio_url && (
                      <>
                        <h3>Original recording</h3>
                        <audio
                          controls
                          preload="none"
                          src={data.contribution.audio_url}
                        />
                      </>
                    )}
                    {versions
                      .filter((v) => v.kind === "machine_original")
                      .map((v) => (
                        <details key={v.id}>
                          <summary>
                            Original machine transcript · may contain errors
                          </summary>
                          <p className="preserve" lang={ta ? "ta" : "en"}>
                            {v.text}
                          </p>
                        </details>
                      ))}
                    <label>
                      Your reviewed transcript
                      <textarea
                        lang={ta ? "ta" : "en"}
                        maxLength={20000}
                        value={correction}
                        onChange={(e) => {
                          setCorrection(e.target.value);
                          setConfirmed(false);
                        }}
                      />
                    </label>
                    <label className="check-row">
                      <input
                        type="checkbox"
                        checked={confirmed}
                        onChange={(e) => setConfirmed(e.target.checked)}
                      />
                      I have reviewed this answer and want to share it with the
                      museum curator.
                    </label>
                    <button
                      disabled={busy || !confirmed || !correction.trim()}
                      onClick={() => void submit()}
                    >
                      {busy
                        ? "Submitting…"
                        : ta
                          ? "பதிலை அனுப்பு"
                          : "Submit reviewed answer"}
                    </button>
                  </section>
                )}
                {data.state === "submitted" && (
                  <section className="panel">
                    <h2>{ta ? "நன்றி!" : "Thank you for sharing."}</h2>
                    <p>
                      Your reviewed answer is now available to the family
                      curator.
                    </p>
                    {receipt ? (
                      <div className="share-card">
                        <h3>Keep your private removal link</h3>
                        <p>
                          This separate link allows you to withdraw your answer.
                          Save it somewhere private. The curator cannot retrieve
                          it for you.
                        </p>
                        <label>
                          Removal link
                          <input
                            readOnly
                            value={receipt}
                            onFocus={(e) => e.target.select()}
                          />
                        </label>
                        <button
                          className="quiet"
                          onClick={() => {
                            navigator.clipboard
                              .writeText(receipt)
                              .catch(() =>
                                setError(
                                  "Select and copy your removal link above.",
                                ),
                              );
                          }}
                        >
                          Copy removal link
                        </button>
                      </div>
                    ) : (
                      <button
                        className="quiet"
                        disabled={busy}
                        onClick={() =>
                          void action(async () => {
                            const r = await request<{ removal_url: string }>(
                              "/interview/submit",
                              {
                                csrf,
                                body: {
                                  confirmed: true,
                                  transcript_id: latest?.id || "submitted",
                                },
                              },
                            );
                            setReceipt(r.removal_url);
                          })
                        }
                      >
                        Show my private removal link
                      </button>
                    )}
                  </section>
                )}
              </>
            )}
          </>
        )}
      </main>
      <footer className="app-footer">
        Your voice. Your memories. Preserved with care.
      </footer>
    </div>
  );
}
