"use client";
import { FormEvent, useEffect, useState } from "react";
import { request } from "../lib/api";
import RemovalPanel from "./removal-panel";
type Question = { id: string; en: string; ta: string; revision: number };
type Job = {
  id: string;
  status: string;
  error_code?: string;
  retryable: boolean;
};
type Invite = {
  id: string;
  question_id: string;
  recipient_label: string;
  status: string;
  expires_at: string;
};
type Answer = {
  id: string;
  contributor_label: string;
  language: string;
  transcript: string;
  audio_url: string | null;
};
function QuestionCard({
  q,
  csrf,
  onSaved,
  onInvite,
}: {
  q: Question;
  csrf: string;
  onSaved: () => void;
  onInvite: (url: string) => void;
}) {
  const [en, setEn] = useState(q.en),
    [ta, setTa] = useState(q.ta),
    [label, setLabel] = useState("");
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function act(kind: string) {
    setBusy(true);
    setError("");
    try {
      if (kind === "save") {
        await request(`/questions/${q.id}`, {
          method: "PATCH",
          csrf,
          body: { en, ta, revision: q.revision },
        });
        onSaved();
      } else {
        const result = await request<{ url: string }>(
          `/questions/${q.id}/invitations`,
          { csrf, body: { recipient_label: label } },
        );
        onInvite(result.url);
        onSaved();
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please try again.");
    } finally {
      setBusy(false);
    }
  }
  const changed = en !== q.en || ta !== q.ta;
  return (
    <article className="question-card">
      <label>
        English question
        <textarea
          value={en}
          maxLength={600}
          onChange={(e) => setEn(e.target.value)}
        />
      </label>
      <label>
        Tamil question
        <textarea
          lang="ta"
          value={ta}
          maxLength={600}
          onChange={(e) => setTa(e.target.value)}
        />
      </label>
      <button
        className="quiet"
        disabled={busy || !changed}
        onClick={() => void act("save")}
      >
        Save question
      </button>
      <label>
        Relative’s label (optional)
        <input
          value={label}
          maxLength={120}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="e.g. Auntie"
        />
      </label>
      <button disabled={busy || changed} onClick={() => void act("invite")}>
        {busy ? "Please wait…" : "Create private invitation"}
      </button>
      {changed && (
        <p className="muted">Save your edits before creating the invitation.</p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </article>
  );
}
export default function InvestigationPanel({
  exhibitId,
  csrf,
  onEvidenceRemoved,
}: {
  exhibitId: string;
  csrf: string;
  onEvidenceRemoved?: () => void;
}) {
  const [questions, setQuestions] = useState<Question[]>([]),
    [invites, setInvites] = useState<Invite[]>([]),
    [answers, setAnswers] = useState<Answer[]>([]),
    [job, setJob] = useState<Job | null>(null),
    [url, setUrl] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [copied, setCopied] = useState(false);
  async function load() {
    try {
      const [q, i, a] = await Promise.all([
        request<Question[]>(`/exhibits/${exhibitId}/questions`),
        request<Invite[]>(`/exhibits/${exhibitId}/invitations`),
        request<Answer[]>(`/exhibits/${exhibitId}/contributions`),
      ]);
      setQuestions(q);
      setInvites(i);
      setAnswers(a);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not open questions.");
    }
  }
  useEffect(() => {
    void load();
  }, [exhibitId]);
  useEffect(() => {
    if (!job || !["queued", "running"].includes(job.status)) return;
    let cancelled = false;
    const timer = setInterval(() => {
      request<Job>(`/jobs/${job.id}`)
        .then((j) => {
          if (cancelled) return;
          setJob(j);
          if (j.status === "succeeded") void load();
        })
        .catch(() => {
          if (!cancelled)
            setError(
              "Connection interrupted. Your question request is saved; retry checking its status.",
            );
        });
    }, 1800);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [job?.id, job?.status]);
  async function generate(retry = false) {
    setBusy(true);
    setError("");
    try {
      setJob(
        await request<Job>(
          retry
            ? `/jobs/${job!.id}/retry`
            : `/exhibits/${exhibitId}/questions/generate`,
          {
            csrf,
            body: {},
            headers: { "Idempotency-Key": crypto.randomUUID() },
          },
        ),
      );
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Could not generate questions.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function revoke(id: string) {
    setError("");
    try {
      await request(`/invitations/${id}/revoke`, { csrf, body: {} });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not revoke invitation.");
    }
  }
  return (
    <section className="panel investigation">
      <p className="eyebrow">ASK YOUR FAMILY</p>
      <h2>Discover the missing details</h2>
      <p>
        Generate three to five questions, review both languages, then invite a
        relative to answer one. AI questions may need correction.
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <button
        disabled={busy || (!!job && ["queued", "running"].includes(job.status))}
        onClick={() => void generate()}
      >
        {job && ["queued", "running"].includes(job.status)
          ? "Preparing questions…"
          : questions.length
            ? "Generate a new set"
            : "Generate questions"}
      </button>
      {job?.status === "failed" && (
        <div className="notice" role="status">
          <p>
            Questions could not be prepared ({job.error_code}). Your object
            details are safe.
          </p>
          {job.retryable && (
            <button className="quiet" onClick={() => void generate(true)}>
              Retry question generation
            </button>
          )}
        </div>
      )}
      {questions.length > 0 && (
        <p className="muted">
          New invitations use the saved wording. Existing invitations keep the
          question originally shared.
        </p>
      )}
      <div className="question-grid">
        {questions.map((q) => (
          <QuestionCard
            key={`${q.id}-${q.revision}`}
            q={q}
            csrf={csrf}
            onSaved={() => void load()}
            onInvite={(value) => {
              setUrl(value);
              setCopied(false);
            }}
          />
        ))}
      </div>
      {url && (
        <section className="share-card" aria-label="New private invitation">
          <h3>Your private invitation</h3>
          <p>
            Copy this link now. It expires in seven days and is shown only here.
            Anyone holding it can start this interview; send it privately to
            your relative.
          </p>
          <label>
            Invitation link
            <input readOnly value={url} onFocus={(e) => e.target.select()} />
          </label>
          <button
            className="quiet"
            onClick={() => {
              navigator.clipboard
                .writeText(url)
                .then(() => setCopied(true))
                .catch(() => setError("Select and copy the link above."));
            }}
          >
            {copied ? "Link copied" : "Copy invitation"}
          </button>
        </section>
      )}
      {invites.length > 0 && (
        <section>
          <h3>Invitations</h3>
          <ul className="invitation-list">
            {invites.map((i) => (
              <li key={i.id}>
                <span>
                  <strong>{i.recipient_label || "Relative"}</strong>
                  <br />
                  {i.status} · expires{" "}
                  {new Date(i.expires_at).toLocaleDateString()}
                </span>
                {i.status === "active" && (
                  <button className="quiet" onClick={() => void revoke(i.id)}>
                    Revoke link
                  </button>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      <section>
        <div className="section-heading">
          <h3>Reviewed family answers</h3>
          <button className="quiet" onClick={() => void load()}>
            Refresh answers
          </button>
        </div>
        {answers.length === 0 ? (
          <p className="muted">
            Answers appear after your relative reviews and submits them.
          </p>
        ) : (
          answers.map((a) => (
            <article className="question-card" key={a.id}>
              <h4>{a.contributor_label}</h4>
              <p className="muted">
                Reported label · contributor-reviewed transcript
              </p>
              <p
                className="preserve"
                lang={a.language === "ta-IN" ? "ta" : "en"}
              >
                {a.transcript}
              </p>
              {a.audio_url && (
                <>
                  <p>Original contributor recording</p>
                  <audio controls preload="none" src={a.audio_url} />
                </>
              )}
              <RemovalPanel answerId={a.id} csrf={csrf} onRemoved={() => { void load(); onEvidenceRemoved?.(); }} />
            </article>
          ))
        )}
      </section>
      <RemovalPanel exhibitId={exhibitId} />
    </section>
  );
}
