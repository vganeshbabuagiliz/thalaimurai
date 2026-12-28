"use client";
import { useEffect, useState } from "react";
import { request } from "../lib/api";

// One column per connection, so it fits a phone without sideways scrolling.
const clip = (text: string, max: number) => text.length > max ? text.slice(0, max - 1) + "…" : text;

type Relation = {
  id: string; subject: string; predicate: string; value: string; status: string;
  sources: { label: string; excerpt: string; audio_url: string | null }[];
};
type Graph = { engine: string; story_id: string | null; relations: Relation[] };

export default function GraphPanel({ exhibitId, revision, demo = false }: { exhibitId: string; revision: string; demo?: boolean }) {
  const [graph, setGraph] = useState<Graph | null>(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState("");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let ignore = false;
    setGraph(null); setSelected(""); setError("");
    request<Graph>(`${demo ? "/demo" : ""}/exhibits/${exhibitId}/graph`).then(g => {
      if (!ignore) setGraph(g);
    }).catch(e => { if (!ignore) setError(e instanceof Error ? e.message : "The evidence graph could not be opened."); });
    return () => { ignore = true; };
  }, [exhibitId, revision, attempt, demo]);
  const relation = graph?.relations.find(r => r.id === selected);
  return <section className="evidence-graph" aria-label="Evidence graph">
    <h3>How these memories connect</h3>
    <p className="muted">Explore each reported connection and its sources. Dashed connections are unresolved or not known.</p>
    {error ? <div role="alert" className="notice"><p>{error}</p><button className="quiet" onClick={() => setAttempt(a => a + 1)}>Retry evidence graph</button></div>
      : !graph ? <p role="status">Opening evidence graph…</p>
      : !graph.relations.length ? <p>No active connections yet.</p>
      : <>
        <div className="graph-canvas">
          <svg viewBox={`0 0 320 ${graph.relations.length * 190}`} role="group" aria-label="Interactive evidence connections">
            {graph.relations.map((r, i) => <g key={r.id} transform={`translate(0,${i * 190 + 10})`}
              role="button" tabIndex={0} aria-label={`${r.subject}, ${r.predicate}, ${r.value}${r.status === "conflicted" ? ", unresolved" : r.status === "unknown" ? ", not known" : ""}`}
              aria-pressed={selected === r.id} onClick={() => setSelected(r.id)}
              onKeyDown={e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setSelected(r.id); } }}>
              <title>{r.subject} → {r.predicate} → {r.value}</title>
              <line x1="160" y1="44" x2="160" y2="112" stroke="currentColor" strokeWidth="2" strokeDasharray={r.status !== "reported" ? "7 5" : undefined} />
              <rect x="5" y="4" width="310" height="40" rx="12" />
              <rect x="5" y="112" width="310" height="40" rx="12" />
              <text x="160" y="29" textAnchor="middle">{clip(r.subject, 34)}</text>
              <text x="160" y="137" textAnchor="middle">{clip(r.value, 34)}</text>
              <text x="172" y="73">{clip(r.predicate, 17)}</text>
              <text x="172" y="96">{r.status === "conflicted" ? "Unresolved" : r.status === "unknown" ? "Not known" : "Reported account"}</text>
            </g>)}
          </svg>
        </div>
        <h4>Readable connections</h4>
        <ul className="relations">{graph.relations.map(r => <li key={r.id} className={r.status}>
          <button className="quiet" aria-pressed={selected === r.id} onClick={() => setSelected(r.id)}>
            {r.subject}: {r.predicate} → {r.value}{r.status === "conflicted" ? " (unresolved)" : r.status === "unknown" ? " (not known)" : ""}
          </button>
        </li>)}</ul>
        {relation && <section className="question-card" aria-live="polite" aria-label="Selected connection evidence">
          <h4>{relation.subject}: {relation.predicate} → {relation.value}</h4>
          <p>{relation.status === "conflicted" ? "Unresolved: neither account is marked as correct." : relation.status === "unknown" ? "Not known. No family source yet." : "Reported in a family source; not independently verified."}</p>
          {relation.sources.map((s, i) => <figure className="source" key={i}>
            <blockquote className="preserve">{s.excerpt}</blockquote><figcaption>{s.label}</figcaption>
            {s.audio_url && <audio controls preload="none" src={s.audio_url} />}
          </figure>)}
        </section>}
      </>}
  </section>;
}
