"use client";
import { useEffect, useState } from "react";
import { request } from "../lib/api";

type Invite = { id: string; expires_at: string; status: string };
type Viewer = { id: string; display_name: string; status: string };

export default function AccessPanel({ museumId, exhibitId, csrf }: { museumId: string; exhibitId?: string; csrf: string }) {
  const [invites, setInvites] = useState<Invite[]>([]);
  const [viewers, setViewers] = useState<Viewer[]>([]);
  const [link, setLink] = useState("");
  const [qr, setQr] = useState<{ url: string; image_url: string } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function load() {
    const [i, v] = await Promise.all([
      request<Invite[]>(`/museums/${museumId}/viewer-invitations`),
      request<Viewer[]>(`/museums/${museumId}/viewers`),
    ]);
    setInvites(i); setViewers(v);
  }
  async function act(work: () => Promise<void>) {
    setBusy(true); setError("");
    try { await work(); } catch (e) { setError(e instanceof Error ? e.message : "Please try again."); }
    finally { setBusy(false); }
  }
  useEffect(() => { setLink(""); setQr(null); void act(load); }, [museumId, exhibitId]);
  return <section className="panel access-panel" aria-label="Family viewer access">
    <p className="eyebrow">SHARE WITH FAMILY</p><h2>Viewer access & exhibit QR</h2>
    <p>A viewer invitation lets one signed-in relative join this museum and open approved exhibits. It is separate from an interview invitation.</p>
    {error && <p className="error" role="alert">{error}</p>}
    <div className="section-heading">
      <button disabled={busy} onClick={() => void act(async () => {
        const result = await request<{ url: string }>(`/museums/${museumId}/viewer-invitations`, { csrf, body: {} });
        setLink(result.url); await load();
      })}>Create viewer invitation</button>
      <button disabled={busy} className="quiet" onClick={() => void act(load)}>Refresh viewer access</button>
    </div>
    {link && <div className="share-card">
      <label>Copy this viewer link and send it privately<input readOnly value={link} onFocus={e => e.target.select()} /></label>
      <p>One use, expires in seven days. The recipient must sign in and accept. Create a separate link for each person.</p>
      <button className="quiet" onClick={() => void act(async () => { await navigator.clipboard.writeText(link); })}>Copy viewer link</button>
    </div>}
    {!!invites.length && <><h3>Viewer invitations</h3><ul className="invitation-list">{invites.map(i => <li key={i.id}>
      <span>{i.status} · expires {new Date(i.expires_at).toLocaleDateString()}</span>
      {i.status === "active" && <button disabled={busy} className="quiet" onClick={() => void act(async () => {
        await request(`/viewer-invitations/${i.id}`, { method: "DELETE", csrf }); setLink(""); await load();
      })}>Revoke viewer link</button>}
    </li>)}</ul></>}
    {!!viewers.length && <><h3>Family viewers</h3><p className="muted">Revoking a link does not remove a viewer who already joined. Revoke their membership here.</p>
      <ul className="invitation-list">{viewers.map(v => <li key={v.id}><span>{v.display_name} · {v.status}</span>
        {v.status === "active" && <button disabled={busy} className="quiet" onClick={() => void act(async () => {
          await request(`/museums/${museumId}/viewers/${v.id}`, { method: "DELETE", csrf }); await load();
        })}>Revoke viewer access</button>}
      </li>)}</ul></>}
    {exhibitId && <div className="share-card">
      <h3>QR for this object</h3><p>The QR opens this exhibit after access is checked. Share a viewer invitation separately when your relative needs access.</p>
      <button className="quiet" disabled={busy} onClick={() => void act(async () => setQr(await request(`/exhibits/${exhibitId}/qr`)))}>Show exhibit QR</button>
      {qr && <><img className="exhibit-qr" src={qr.image_url} alt="QR code opening this private exhibit" />
        <label>Stable exhibit URL<input readOnly value={qr.url} onFocus={e => e.target.select()} /></label>
        <a className="button quiet" href={qr.image_url} download="exhibit-qr.png">Download QR</a>
      </>}
    </div>}
  </section>;
}
