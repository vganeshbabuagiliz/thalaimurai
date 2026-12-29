"use client";
import { FormEvent, useEffect, useRef, useState } from "react";
import { ApiError, request } from "../lib/api";
import EmailLogin from "../components/email-login";

type Auth = { csrf_token: string; development_login: boolean; oidc_login: boolean; email_login?: boolean };
export default function Join() {
  const [auth, setAuth] = useState<Auth | null>(null);
  const [person, setPerson] = useState<{ display_name: string; csrf_token: string } | null>(null);
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pendingToken = useRef<string | null>(null);
  async function boot() {
    pendingToken.current = pendingToken.current || new URLSearchParams(location.hash.slice(1)).get("token");
    if (location.hash) history.replaceState(null, "", location.pathname);
    const a = await request<Auth>("/auth/options"); setAuth(a);
    const token = pendingToken.current;
    if (token) {
      // Keep only in memory until exchange succeeds so a network error can retry.
      await request("/viewer-invitations/exchange", { csrf: a.csrf_token, body: { token } });
      pendingToken.current = null;
    }
    await request("/viewer-enrollment"); setReady(true);
    try { setPerson(await request("/me")); }
    catch (e) { if (!(e instanceof ApiError && e.status === 401)) throw e; }
  }
  async function act(work: () => Promise<void>) {
    setBusy(true); setError("");
    try { await work(); } catch (e) { setReady(false); setError(e instanceof Error ? e.message : "This invitation could not be opened."); }
    finally { setBusy(false); }
  }
  useEffect(() => { void act(boot); }, []);
  async function signIn(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); const f = new FormData(e.currentTarget);
    await act(async () => {
      await request("/auth/dev", { csrf: auth!.csrf_token, body: { username: f.get("username"), password: f.get("password") } });
      await boot();
    });
  }
  return <main id="main" className="interview-main">
    <p className="brand">தலைமுறை</p><h1>Your private viewer invitation</h1>
    <p>Sign in and accept to join the family museum. Your access will cover its approved exhibits and their permitted sources.</p>
    {error && <div className="error" role="alert"><p>{error}</p><button className="quiet" onClick={() => void act(boot)}>Try again</button></div>}
    {!auth && !error && <p role="status">Opening invitation…</p>}
    {ready && (person ? <section className="panel">
      <p>Signed in as {person.display_name}.</p>
      <button disabled={busy} onClick={() => void act(async () => {
        const result = await request<{ url: string }>("/viewer-enrollment", { csrf: person.csrf_token, body: {} });
        location.assign(result.url);
      })}>Accept and open museum</button>
    </section> : auth?.development_login ? <form className="panel form" onSubmit={signIn}>
      <span className="badge">Local development sign-in · synthetic data only</span>
      <label>Username<input type="email" name="username" defaultValue="viewer@thalaimurai.local" required /></label>
      <label>Password<input type="password" name="password" defaultValue="thalaimurai-dev" required /></label>
      <button disabled={busy}>Sign in for development</button>
    </form> : auth?.email_login ? <EmailLogin csrf={auth.csrf_token} /> : auth?.oidc_login ? <a className="button" href="/api/v1/auth/login">Sign in to accept invitation</a>
      : <p className="notice">Sign-in is unavailable. Please contact the curator.</p>)}
  </main>;
}
