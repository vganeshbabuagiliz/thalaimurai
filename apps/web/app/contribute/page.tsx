"use client";
import { translator } from "../lib/interview-copy";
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
    jobs: { kind: string; status: string; error_code?: string; retryable?: boolean }[];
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
  const ta = lang === "ta-IN",
    t = translator(ta);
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
            ta
              ? "அழைப்பைத் திறக்க முடியவில்லை. புதிய இணைப்பைக் கேளுங்கள். / Unable to open invitation."
              : e instanceof Error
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
          t(
            "Connection interrupted. Your saved answer is safe. Try checking again.",
          ),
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
      setError(
        ta
          ? "செயலை முடிக்க முடியவில்லை. மீண்டும் முயலுங்கள்."
          : e instanceof Error
            ? e.message
            : "Please try again.",
      );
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
        t(
          "Recording is unavailable in this browser. Use an HTTPS connection or type your answer below.",
        ),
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
        stream.current = null;
        if (!alive.current || recorder.current !== rec) return;
        setRecording(false);
        if (size > 25 * 1024 * 1024) {
          setError(
            t("This recording exceeds 25 MB. Please record a shorter answer."),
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
        stream.current = null;
        recorder.current = null;
        setSeconds(0);
        media.getTracks().forEach((t) => t.stop());
        setRecording(false);
        setError(
          t("Recording stopped unexpectedly. Try again or type your answer."),
        );
      };
      rec.start(1000);
      clearPreview();
      setSeconds(0);
      setRecording(true);
    } catch {
      if (!alive.current || ticket !== recordingRequest.current) return;
      const acquired = stream.current;
      acquired?.getTracks().forEach((track) => track.stop());
      stream.current = null;
      recorder.current = null;
      setRecording(false);
      setSeconds(0);
      setError(
        acquired
          ? ta
            ? "பதிவைத் தொடங்க முடியவில்லை. மீண்டும் முயலுங்கள் அல்லது பதிலை எழுதுங்கள்."
            : "Could not start the recorder. Try again or type your answer."
          : t(
              "Microphone access was not granted. Allow access in your browser and try again, or type your answer below.",
            ),
      );
    } finally {
      if (alive.current && ticket === recordingRequest.current) {
        setBusy(false);
        setMicPending(false);
      }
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

  return (
    <div lang={ta ? "ta" : "en"} className="contributor-shell">
      <header className="contributor-header">
        <div className="brand">
          <span lang="ta">தலைமுறை</span>
          <small>THALAIMURAI</small>
        </div>
        <span className="privacy-note">
          <LockKeyhole size={16} />
          {t("Private invitation")}
        </span>
      </header>
      <main id="main" className="interview-main">
        {boot ? (
          <p role="status">{t("Opening your invitation…")}</p>
        ) : (
          <>
            {error && (
              <div className="error" role="alert">
                <p>{error}</p>
                {data && (
                  <button className="quiet" onClick={() => void action(load)}>
                    {t("Check saved answer")}
                  </button>
                )}
              </div>
            )}
            {data && (
              <>
                <p className="eyebrow">{t("ONE OBJECT. YOUR MEMORIES.")}</p>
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
                          onChange={() => (setAgreed(false), setLang("ta-IN"))}
                        />
                        <span lang="ta">தமிழ்</span>
                      </label>
                      <label>
                        <input
                          type="radio"
                          name="language"
                          checked={!ta}
                          onChange={() => (setAgreed(false), setLang("en-IN"))}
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
                      <p>
                        {ta
                          ? "உங்கள் பதிலும் அசல் குரல் பதிவும் தனிப்பட்ட குடும்ப அருங்காட்சியகத்தில் சேமிக்கப்படும். நீங்கள் அனுப்பிய பின் பொறுப்பாளர் பதிவைக் கேட்கலாம். உங்கள் பதிலைப் பயன்படுத்திய கதையைப் பொறுப்பாளர் ஒப்புதல் அளித்தால், அழைக்கப்பட்ட அருங்காட்சியக உறுப்பினர்கள் உங்கள் சொற்களைப் படிக்கவும் பதிவைக் கேட்கவும் முடியும். Sarvam கேள்வியை ஒலியாகவும் உங்கள் குரல் பதிவை எழுத்தாகவும் மாற்றி, நீங்கள் சரிபார்த்த உரையிலிருந்து கதை வரைவை உருவாக்கும். அனுப்புவதற்கு முன் உரையைச் சரிபார்த்துத் திருத்தலாம். அனுப்பிய பின் நீக்குவதற்கான தனிப்பட்ட இணைப்பைச் சேமிக்கவும். நீக்கக் கோரியதும் அணுகல் நிறுத்தப்படும். சேமிப்பிலிருந்து நீக்கும் நிலை தனியாகக் காட்டப்படும். சேவை வழங்குநருக்கும் காப்புப் பிரதிகளுக்கும் தனி விதிகள் பொருந்தும்."
                          : data.consent_text}
                      </p>
                      <p>
                        {ta
                          ? "அனுப்பாத பதில்கள் அழைப்புக் காலம் முடிந்து 24 மணி நேரத்திற்குப் பிறகு நீக்கப்படும். அழைப்பு ரத்தானால் உடனே நீக்கும் பணி தொடங்கும்."
                          : "Unsubmitted answers are scheduled for deletion 24 hours after expiry or immediately on revocation."}
                      </p>
                      <label className="check-row">
                        <input
                          type="checkbox"
                          checked={agreed}
                          onChange={(e) => setAgreed(e.target.checked)}
                        />
                        <span>
                          {" "}
                          {ta
                            ? "பதிவு செய்யவும் சேமிக்கவும் செயலாக்கவும் ஒப்புக்கொள்கிறேன்"
                            : "I agree to recording, storage and processing"}
                        </span>
                      </label>
                      <p className="muted">
                        {t(
                          "You can decline by closing this page. Nothing is recorded before you agree.",
                        )}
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
                              ? t("Preparing audio…")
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
                            {t(
                              "Question audio is unavailable. You can read the question or try audio again.",
                            )}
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
                      {t(
                        "Take your time. You can preview and replace your recording before saving. Maximum five minutes or 25 MB.",
                      )}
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
                            ? t("Record again")
                            : ta
                              ? "பதிவு செய்"
                              : "Start recording"}
                        </button>
                      )}
                      {micPending && (
                        <button
                          className="quiet"
                          onClick={() => {
                            recordingRequest.current++;
                            setMicPending(false);
                            if (recorder.current?.state === "recording")
                              recorder.current.stop();
                            stream.current
                              ?.getTracks()
                              .forEach((t) => t.stop());
                            setBusy(false);
                            setError(
                              t(
                                "Recording request cancelled. You can try again or type your answer.",
                              ),
                            );
                          }}
                        >
                          {t("Cancel microphone request")}
                        </button>
                      )}
                      <span role="timer" aria-label={t("Recording duration")}>
                        {Math.floor(seconds / 60)}:
                        {String(seconds % 60).padStart(2, "0")}
                      </span>
                    </div>
                    {preview && (
                      <div>
                        <h3>{t("Preview your recording")}</h3>
                        <audio controls src={preview} />
                        <button className="quiet" onClick={clearPreview}>
                          {t("Discard recording")}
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
                      {busy ? t("Saving…") : t("Save answer for review")}
                    </button>
                  </section>
                )}
                {["uploaded", "transcription_failed"].includes(data.state) && (
                  <section className="panel">
                    <h2>
                      {data.state === "uploaded"
                        ? t("Preparing your transcript…")
                        : t("Your recording is safe")}
                    </h2>
                    <p>
                      {data.state === "uploaded"
                        ? t(
                            "You can keep this page open or return in this browser. Longer recordings may take a few minutes.",
                          )
                        : t(
                            "Transcription could not be completed. Your original recording is saved, so you do not need to record again. You can type your answer below.",
                          )}
                    </p>
                    {data.contribution?.audio_url && (
                      <audio
                        controls
                        preload="none"
                        src={data.contribution.audio_url}
                      />
                    )}{" "}
                    {data.state === "transcription_failed" && (
                      <label>
                        Or type your answer /{" "}
                        <span lang="ta">அல்லது உங்கள் பதிலை எழுதுங்கள்</span>
                        <textarea
                          lang={ta ? "ta" : "en"}
                          maxLength={10000}
                          value={typed}
                          onChange={(e) => setTyped(e.target.value)}
                        />
                      </label>
                    )}
                    {data.state === "transcription_failed" && (
                      <button
                        disabled={busy || !typed.trim()}
                        onClick={() => void save()}
                      >
                        {busy ? t("Saving…") : t("Save answer for review")}
                      </button>
                    )}{" "}
                    {data.state === "transcription_failed" &&
                      !data.contribution?.jobs.some(
                        (j) =>
                          j.kind === "transcription" && j.retryable === false,
                      ) && (
                      <button
                        className="quiet"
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
                        {t("Retry transcription")}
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
                        <h3>{t("Original recording")}</h3>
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
                            {t(
                              "Original machine transcript · may contain errors",
                            )}
                          </summary>
                          <p className="preserve" lang={ta ? "ta" : "en"}>
                            {v.text}
                          </p>
                        </details>
                      ))}
                    <label>
                      {t("Your reviewed transcript")}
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
                      {t(
                        "I have reviewed this answer and want to share it with the museum curator.",
                      )}
                    </label>
                    <button
                      disabled={busy || !confirmed || !correction.trim()}
                      onClick={() => void submit()}
                    >
                      {busy
                        ? t("Submitting…")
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
                      {t(
                        "Your reviewed answer is now available to the family curator.",
                      )}
                    </p>
                    {receipt ? (
                      <div className="share-card">
                        <h3>{t("Keep your private removal link")}</h3>
                        <p>
                          {t(
                            "This separate link allows you to withdraw your answer. Save it somewhere private. The curator cannot retrieve it for you.",
                          )}
                        </p>
                        <label>
                          {t("Removal link")}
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
                                  t("Select and copy your removal link above."),
                                ),
                              );
                          }}
                        >
                          {t("Copy removal link")}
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
                        {t("Show my private removal link")}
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
        {t("Your voice. Your memories. Preserved with care.")}
      </footer>
    </div>
  );
}
