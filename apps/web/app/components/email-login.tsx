"use client";
import { FormEvent, useState } from "react";
import { request } from "../lib/api";

export default function EmailLogin({ csrf, next = "/" }: { csrf: string; next?: string }) {
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [retryAt, setRetryAt] = useState(0);
  async function send() {
    setBusy(true); setError("");
    try {
      await request("/auth/email/start", { csrf, body: { email, next } });
      setSent(true); setCode(""); setRetryAt(Date.now() + 60000);
    } catch (e) { setError(e instanceof Error ? e.message : "Email could not be sent."); }
    finally { setBusy(false); }
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!sent) return send();
    setBusy(true); setError("");
    try {
      const result = await request<{ url: string }>("/auth/email/verify", { csrf, body: { code } });
      location.assign(result.url);
    } catch (e) { setError(e instanceof Error ? e.message : "Sign-in failed."); }
    finally { setBusy(false); }
  }
  return <form className="signin-form" onSubmit={submit}>
    <label>Email address<input type="email" autoComplete="email" required value={email} disabled={busy || sent} onChange={e => setEmail(e.target.value)} /></label>
    {sent && <><p role="status">Check your email for a six-digit code. It expires in five minutes.</p>
      <label>Sign-in code<input inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required value={code} disabled={busy} onChange={e => setCode(e.target.value)} /></label></>}
    {error && <p className="error" role="alert">{error}</p>}
    <button disabled={busy}>{busy ? "Please wait…" : sent ? "Verify and sign in" : "Email me a code"}</button>
    {sent && <><button type="button" className="quiet" disabled={busy} onClick={() => {
      if (Date.now() < retryAt) { setError("Wait a minute before requesting another code."); return; }
      void send();
    }}>Send another code</button>
    <button type="button" className="quiet" disabled={busy} onClick={() => { setSent(false); setCode(""); setError(""); }}>Use another email</button></>}
  </form>;
}
