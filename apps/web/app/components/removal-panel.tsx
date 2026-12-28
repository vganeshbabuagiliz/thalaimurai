"use client";
import { useEffect, useState } from "react";
import { request } from "../lib/api";

type Removal = { id: string; state: string; graph_complete: boolean; graph_failed: boolean; storage_complete: boolean; cleanup_complete: boolean };
export default function RemovalPanel({ exhibitId, csrf, answerId, onRemoved }: { exhibitId?: string; csrf?: string; answerId?: string; onRemoved?: () => void }) {
  const [confirm, setConfirm] = useState(false), [busy, setBusy] = useState(false), [error, setError] = useState("");
  const [removals, setRemovals] = useState<Removal[]>([]);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!exhibitId) return;
    let ignore = false;
    request<Removal[]>(`/exhibits/${exhibitId}/removals`).then(r => { if (!ignore) { setRemovals(r); setError(""); } })
      .catch(e => { if (!ignore) setError(e instanceof Error ? e.message : "Could not check removal progress."); });
    return () => { ignore = true; };
  }, [exhibitId, attempt]);
  useEffect(() => {
    if (!exhibitId || !removals.some(r => !r.cleanup_complete && r.state !== "cleanup_failed" && !r.graph_failed)) return;
    const timer = setInterval(() => setAttempt(a => a + 1), 3000);
    return () => clearInterval(timer);
  }, [exhibitId, removals]);
  return <section aria-label={answerId ? "Remove this answer" : "Removal progress"}>
    {error && <p className="error" role="alert">{error}</p>}
    {answerId ? confirm ? <div className="notice">
      <p>Remove this answer, its recording and transcript? Stories using it will be withdrawn and evidence connections removed. Private storage cleanup may finish later.</p>
      <button disabled={busy} onClick={async () => {
        setBusy(true); setError("");
        try {
          await request(`/contributions/${answerId}`, { method: "DELETE", csrf });
          onRemoved?.();
        } catch (e) { setError(e instanceof Error ? e.message : "Removal failed. Please try again."); }
        finally { setBusy(false); }
      }}>Confirm remove answer</button>
      <button className="quiet" disabled={busy} onClick={() => setConfirm(false)}>Keep answer</button>
    </div> : <button className="quiet" onClick={() => setConfirm(true)}>Remove answer</button>
      : <><h3>Removal progress</h3><button className="quiet" onClick={() => setAttempt(a => a + 1)}>Refresh removal progress</button>
        {!removals.length && <p className="muted">No contributions have been removed from this object.</p>}
        {removals.map((r, i) => <div className="notice" key={r.id}>
          <strong>Removed answer {i + 1} · access withdrawn</strong>
          <p>{r.cleanup_complete ? "Application storage and evidence graph cleanup complete." : r.state === "cleanup_failed" || r.graph_failed ? "Cleanup needs operator intervention. Access remains withdrawn." : "Cleanup pending or retrying. Access remains withdrawn."}</p>
          <p>Storage: {r.storage_complete ? "complete" : "pending"}. Evidence graph: {r.graph_complete ? "complete" : "pending"}.</p>
        </div>)}
        {!!removals.length && <p className="muted">Provider and backup retention are separate from application cleanup.</p>}
      </>}
  </section>;
}
