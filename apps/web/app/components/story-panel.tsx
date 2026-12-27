"use client";
import { useEffect, useState } from "react";
import { request } from "../lib/api";

type Source = { label: string; excerpt: string; audio_url: string | null };
type Claim = {
  id: string;
  subject: string;
  predicate: string;
  value: string;
  status: string;
  conflict_group: string | null;
  sources: Source[];
};
type Block = {
  id: string;
  text: string;
  claim_ids: string[];
  locked: boolean;
};
type Story = {
  id: string;
  status: string;
  revision: number;
  stale: boolean;
  blocks: Block[];
  claims: Claim[];
  quest: { en: string; ta: string; rationale: string; person: string } | null;
};
type Job = { id: string; status: string; error_code?: string };

function Sources({ claim }: { claim: Claim }) {
  if (!claim.sources.length)
    return <p className="muted">No family source yet.</p>;
  return (
    <>
      {claim.sources.map((s, n) => (
        <figure key={n} className="source">
          <blockquote className="preserve">{s.excerpt}</blockquote>
          <figcaption>{s.label}</figcaption>
          {s.audio_url && (
            <audio controls preload="none" src={s.audio_url} />
          )}
        </figure>
      ))}
    </>
  );
}

export default function StoryPanel({
  exhibitId,
  csrf,
  curator,
}: {
  exhibitId: string;
  csrf: string;
  curator: boolean;
}) {
  const [story, setStory] = useState<Story | null>(null),
    [published, setPublished] = useState(false),
    [text, setText] = useState<Record<string, string>>({}),
    [job, setJob] = useState<Job | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [relative, setRelative] = useState(""),
    [link, setLink] = useState("");
  function show(next: Story | null) {
    setStory(next);
    setRelative(next?.quest?.person || "");
    setLink("");
    setText(Object.fromEntries((next?.blocks || []).map((b) => [b.id, b.text])));
  }
  async function load() {
    const result = await request<{ story: Story | null; published?: boolean }>(
      `/exhibits/${exhibitId}/story`,
    );
    show(result.story);
    setPublished(!!result.published);
  }
  async function act(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please try again.");
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    void act(load);
  }, [exhibitId]);
  const pending = !!job && ["queued", "running"].includes(job.status);
  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(() => {
      request<Job>(`/jobs/${job!.id}`)
        .then(async (next) => {
          setJob(next);
          if (next.status === "succeeded" || next.status === "cancelled")
            await load();
        })
        .catch(() =>
          setError("Connection interrupted. Refresh the story to check again."),
        );
    }, 1800);
    return () => clearInterval(timer);
  }, [job?.id, pending]);
  const draft = curator && story?.status === "draft" && !story.stale;
  const changed = !!story?.blocks.some((b) => text[b.id] !== b.text);
  async function save(blocks: Block[]) {
    show(
      await request<Story>(`/stories/${story!.id}`, {
        method: "PATCH",
        csrf,
        body: {
          revision: story!.revision,
          blocks: blocks.map((b) => ({ id: b.id, text: text[b.id] })),
        },
      }),
    );
  }
  return (
    <section className="panel story">
      <p className="eyebrow">THE STORY SO FAR</p>
      <h2>{curator ? "Source-backed story" : "Family story"}</h2>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {curator && (
        <>
          <p className="muted">
            Drafted by AI from reviewed answers. Nothing is shown to family
            members until you approve it.
          </p>
          <div className="section-heading">
            <button
              disabled={busy || pending}
              onClick={() =>
                void act(async () =>
                  setJob(
                    await request<Job>(
                      `/exhibits/${exhibitId}/story/generate`,
                      {
                        csrf,
                        body: {},
                        headers: { "Idempotency-Key": crypto.randomUUID() },
                      },
                    ),
                  ),
                )
              }
            >
              {pending
                ? "Writing the draft…"
                : story
                  ? "Create updated draft"
                  : "Create story draft"}
            </button>
            <button
              className="quiet"
              disabled={busy}
              onClick={() => void act(load)}
            >
              Refresh story
            </button>
          </div>
        </>
      )}
      {job?.status === "failed" && (
        <p className="notice" role="status">
          The story could not be drafted ({job.error_code}). Your answers are
          safe. Try again.
        </p>
      )}
      {!story && !curator && (
        <p className="muted">No story has been published yet.</p>
      )}
      {story?.status === "withdrawn" && (
        <p className="notice" role="status">
          A contributor withdrew an answer, so this story was removed. Create an
          updated draft.
        </p>
      )}
      {curator && story?.stale && story.status !== "withdrawn" && (
        <p className="notice" role="status">
          New evidence is available. Create an updated draft and review it.
          {published && " The approved story stays visible until you replace it."}
        </p>
      )}
      {story && story.status !== "withdrawn" && (
        <>
          <p className="badge">
            {story.status === "approved" ? "Approved" : "AI draft · not published"}
          </p>
          {story.blocks.length === 0 && (
            <p className="muted">
              No sentence could be matched to a source. Invite another relative
              or create the draft again.
            </p>
          )}
          {[...new Set(story.claims.map((c) => c.conflict_group))]
            .filter(Boolean)
            .map((group) => {
              const accounts = story.claims.filter(
                (c) => c.conflict_group === group,
              );
              return (
                <section className="conflict" key={group}>
                  <h3>
                    Unresolved: {accounts[0].subject}, {accounts[0].predicate}
                  </h3>
                  <p className="muted">
                    Two different memories. Neither is marked as correct.
                  </p>
                  <div className="question-grid">
                    {accounts.map((c) => (
                      <article className="question-card" key={c.id}>
                        <h4>{c.value}</h4>
                        <Sources claim={c} />
                      </article>
                    ))}
                  </div>
                </section>
              );
            })}
          {story.blocks.map((block, index) => (
            <article className="question-card" key={block.id}>
              {draft && !block.locked ? (
                <>
                  <label>
                    Sentence {index + 1}
                    <textarea
                      value={text[block.id] ?? ""}
                      maxLength={2000}
                      onChange={(e) =>
                        setText({ ...text, [block.id]: e.target.value })
                      }
                    />
                  </label>
                  <button
                    className="quiet"
                    disabled={busy}
                    onClick={() =>
                      void act(() =>
                        save(story.blocks.filter((b) => b.id !== block.id)),
                      )
                    }
                  >
                    Remove sentence
                  </button>
                </>
              ) : (
                <p className="preserve">{block.text}</p>
              )}
              <details>
                <summary>Sources</summary>
                {story.claims
                  .filter((c) => block.claim_ids.includes(c.id))
                  .map((c) => (
                    <Sources key={c.id} claim={c} />
                  ))}
              </details>
            </article>
          ))}
          {story.claims.length > 0 && (
            <section aria-label="Evidence connections">
              <h3>How these memories connect</h3>
              <p className="muted">
                Select a connection to see its evidence.
              </p>
              {[...new Set(story.claims.map((c) => c.subject))].map(
                (subject) => (
                  <div key={subject}>
                    <h4>{subject}</h4>
                    <ul className="relations">
                      {story.claims
                        .filter((c) => c.subject === subject)
                        .map((c) => (
                          <li key={c.id} className={c.status}>
                            <details>
                              <summary>
                                {c.predicate} → {c.value}
                                {c.status === "conflicted" && " (unresolved)"}
                                {c.status === "unknown" && " (not known)"}
                              </summary>
                              <Sources claim={c} />
                            </details>
                          </li>
                        ))}
                    </ul>
                  </div>
                ),
              )}
            </section>
          )}
          {draft && story.blocks.length > 0 && (
            <div className="section-heading">
              <button
                className="quiet"
                disabled={busy || !changed}
                onClick={() => void act(() => save(story.blocks))}
              >
                Save edits
              </button>
              <button
                disabled={busy || changed}
                onClick={() =>
                  void act(async () => {
                    show(
                      await request<Story>(`/stories/${story.id}/approve`, {
                        csrf,
                        body: { revision: story.revision },
                      }),
                    );
                    setPublished(true);
                  })
                }
              >
                Approve and publish to family
              </button>
            </div>
          )}
        </>
      )}
      {curator && story?.quest && !story.stale && (
        <section className="share-card" aria-label="Next memory quest">
          <h3>Next memory quest</h3>
          <p>{story.quest.en}</p>
          <p lang="ta">{story.quest.ta}</p>
          <p className="muted">Why: {story.quest.rationale}</p>
          <label>
            {story.quest.person
              ? "Who to ask (named in a family answer)"
              : "Who will you ask?"}
            <input
              value={relative}
              maxLength={120}
              onChange={(e) => setRelative(e.target.value)}
            />
          </label>
          <button
            disabled={busy || !relative.trim()}
            onClick={() =>
              void act(async () => {
                const result = await request<{ url: string }>(
                  `/stories/${story.id}/quest/invitations`,
                  { csrf, body: { recipient_label: relative } },
                );
                setLink(result.url);
              })
            }
          >
            Create private invitation
          </button>
          {link && (
            <label>
              Copy this link now and send it privately
              <input readOnly value={link} onFocus={(e) => e.target.select()} />
            </label>
          )}
        </section>
      )}
    </section>
  );
}
