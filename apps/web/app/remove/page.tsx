"use client";
import { useEffect, useState } from "react";
import { request } from "../lib/api";
type State = {
  state: string;
  access_removed: boolean;
  cleanup_complete: boolean;
};
export default function Remove() {
  const [state, setState] = useState<State | null>(null),
    [csrf, setCsrf] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [agree, setAgree] = useState(false);
  async function load() {
    setState(await request<State>("/deletion"));
  }
  useEffect(() => {
    async function boot() {
      try {
        const a = await request<{ csrf_token: string }>("/auth/options");
        setCsrf(a.csrf_token);
        const token = new URLSearchParams(location.hash.slice(1)).get("token");
        if (token) {
          await request("/deletion/exchange", {
            csrf: a.csrf_token,
            body: { token },
          });
          history.replaceState(null, "", location.pathname);
        }
        await load();
      } catch (e) {
        setError(e instanceof Error ? e.message : "This link is unavailable.");
      }
    }
    void boot();
  }, []);
  useEffect(() => {
    if (!state?.access_removed || state.cleanup_complete) return;
    const t = setInterval(
      () =>
        void load().catch(() =>
          setError("Could not check cleanup. Refresh to try again."),
        ),
      2500,
    );
    return () => clearInterval(t);
  }, [state?.access_removed, state?.cleanup_complete]);
  return (
    <main id="main" className="interview-main">
      <p className="eyebrow">THALAIMURAI · PRIVATE REMOVAL</p>
      <h1>Your contribution</h1>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {state &&
        (state.access_removed ? (
          <section className="panel">
            <h2>Your answer has been withdrawn</h2>
            <p>The curator can no longer open your transcript or recording.</p>
            <p>
              {state.cleanup_complete
                ? "Application storage cleanup is complete."
                : "Private storage cleanup is pending. This page checks for updates."}
            </p>
            <p className="muted">
              Provider and backup retention are separate from application
              storage cleanup.
            </p>
          </section>
        ) : (
          <section className="panel">
            <p>
              This removes your submitted transcript and recording from this
              museum. Save anything you need before continuing.
            </p>
            <label className="check-row">
              <input
                type="checkbox"
                checked={agree}
                onChange={(e) => setAgree(e.target.checked)}
              />
              I want to remove my contribution.
            </label>
            <button
              disabled={busy || !agree}
              onClick={async () => {
                setBusy(true);
                setError("");
                try {
                  await request("/interview/contribution", {
                    method: "DELETE",
                    csrf,
                  });
                  await load();
                } catch (e) {
                  setError(
                    e instanceof Error
                      ? e.message
                      : "Removal failed. Please retry.",
                  );
                } finally {
                  setBusy(false);
                }
              }}
            >
              Remove my contribution
            </button>
          </section>
        ))}
    </main>
  );
}
