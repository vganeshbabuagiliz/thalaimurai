"use client";
import { useEffect, useState } from "react";
import { request } from "../lib/api";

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
          <svg viewBox={`0 0 640 ${graph.relations.length * 100 + 20}`} role="group" aria-label="Interactive evidence connections">
            {graph.relations.map((r, i) => <g key={r.id} transform={`translate(0,${i * 100 + 10})`}
              role="button" tabIndex={0} aria-label={`${r.subject}, ${r.predicate}, ${r.value}${r.status === "conflicted" ? ", unresolved" : r.status === "unknown" ? ", not known" : ""}`}
              aria-pressed={selected === r.id} onClick={() => setSelected(r.id)}
              onKeyDown={e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setSelected(r.id); } }}>
              <title>{r.subject} → {r.predicate} → {r.value}</title>
              <line x1="180" y1="35" x2="450" y2="35" stroke="currentColor" strokeWidth="2" strokeDasharray={r.status !== "reported" ? "7 5" : undefined} />
              <rect x="5" y="5" width="180" height="60" rx="12" />
              <rect x="450" y="5" width="180" height="60" rx="12" />
              <text x="95" y="40" textAnchor="middle">{r.subject.length > 21 ? r.subject.slice(0, 20) + "…" : r.subject}</text>
              <text x="540" y="40" textAnchor="middle">{r.value.length > 21 ? r.value.slice(0, 20) + "…" : r.value}</text>
              <text x="320" y="22" textAnchor="middle">{r.predicate.length > 25 ? r.predicate.slice(0, 24) + "…" : r.predicate}</text>
              <text x="320" y="65" textAnchor="middle">{r.status === "conflicted" ? "Unresolved" : r.status === "unknown" ? "Not known" : "Reported account"}</text>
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
