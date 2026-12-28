"use client";
import { translator } from "../lib/interview-copy";
import { useEffect, useState } from "react";
import { request } from "../lib/api";
type State = {
  language: string;
  state: string;
  access_removed: boolean;
  cleanup_complete: boolean;
  graph_complete?: boolean;
  graph_failed?: boolean;
  storage_complete?: boolean;
};
export default function Remove() {
  const [state, setState] = useState<State | null>(null),
    [csrf, setCsrf] = useState(""),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [agree, setAgree] = useState(false);
  const ta = state?.language === "ta-IN",
    t = translator(ta);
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
        setError("இந்த இணைப்பைத் திறக்க முடியவில்லை. / This link is unavailable.");
      }
    }
    void boot();
  }, []);
  useEffect(() => {
    if (
      !state?.access_removed ||
      state.cleanup_complete ||
      state.state === "cleanup_failed" || state.graph_failed
    )
      return;
    const timer = setInterval(
      () =>
        void load().catch(() =>
          setError(t("Could not check cleanup. Refresh to try again.")),
        ),
      2500,
    );
    return () => clearInterval(timer);
  }, [state?.access_removed, state?.cleanup_complete, state?.state, ta]);
  return (
    <main lang={ta ? "ta" : "en"} id="main" className="interview-main">
      <p className="eyebrow">{t("THALAIMURAI · PRIVATE REMOVAL")}</p>
      <h1>{t("Your contribution")}</h1>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {state &&
        (state.access_removed ? (
          <section className="panel">
            <h2>{t("Your answer has been withdrawn")}</h2>
            <p>
              {t(
                "The curator can no longer open your transcript or recording.",
              )}
            </p>
            <p>
              {state.state === "cleanup_failed" || state.graph_failed
                ? ta
                  ? "தரவை நீக்க உதவி தேவை. பொறுப்பாளரைத் தொடர்பு கொள்ளுங்கள்."
                  : "Storage cleanup needs intervention. Contact the curator."
                : state.state === "cleanup_retrying"
                  ? ta
                    ? "நீக்க முடியவில்லை. தானாக மீண்டும் முயற்சி செய்யப்படும்."
                    : "Storage cleanup will retry automatically."
                  : state.cleanup_complete
                    ? t("Application storage cleanup is complete.")
                    : t(
                        "Private storage cleanup is pending. This page checks for updates.",
                      )}
            </p>
            {state.graph_complete === false && <p>Evidence graph cleanup is pending. Removed sources are blocked from all evidence views.</p>}
            <p className="muted">
              {t(
                "Provider and backup retention are separate from application storage cleanup.",
              )}
            </p>
          </section>
        ) : (
          <section className="panel">
            <p>
              {t(
                "This removes your submitted transcript and recording from this museum. Save anything you need before continuing.",
              )}
            </p>
            <label className="check-row">
              <input
                type="checkbox"
                checked={agree}
                onChange={(e) => setAgree(e.target.checked)}
              />
              {t("I want to remove my contribution.")}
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
                    ta
                      ? "நீக்க முடியவில்லை. மீண்டும் முயலுங்கள்."
                      : e instanceof Error
                        ? e.message
                        : "Removal failed. Please retry.",
                  );
                } finally {
                  setBusy(false);
                }
              }}
            >
              {t("Remove my contribution")}
            </button>
          </section>
        ))}
    </main>
  );
}
