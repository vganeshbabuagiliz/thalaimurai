"use client";
import { FormEvent, useEffect, useState } from "react";
import EvidencePanel from "./components/evidence-panel";
import CaptureForm, { type CapturedExhibit } from "./components/capture-form";

type Museum = { id: string; title: string; role: string };
type Exhibit = CapturedExhibit;
type AuthOptions = {
  development_login: boolean;
  oidc_login: boolean;
  csrf_token: string;
};
type Person = {
  display_name: string;
  csrf_token: string;
  development: boolean;
};

async function api<T>(path: string, csrf?: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    cache: "no-store",
    credentials: "same-origin",
    method: body ? "POST" : "GET",
    headers: body
      ? { "Content-Type": "application/json", "X-CSRF-Token": csrf || "" }
      : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(
      response.status === 401
        ? "signed-out"
        : error.message ||
            "We couldn't complete this request. Please try again.",
    );
  }
  return response.json();
}

export default function Home() {
  const [person, setPerson] = useState<Person | null>(null);
  const [authOptions, setAuthOptions] = useState<AuthOptions | null>(null);
  const [installHelp, setInstallHelp] = useState(false);
  const [museums, setMuseums] = useState<Museum[]>([]);
  const [selected, setSelected] = useState("");
  const [exhibits, setExhibits] = useState<Exhibit[]>([]);
  const [active, setActive] = useState<Exhibit | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [adding, setAdding] = useState(false);
  const curator = museums.find((m) => m.id === selected)?.role === "curator";
  async function load() {
    setLoading(true);
    setError("");
    try {
      setAuthOptions(await api<AuthOptions>("/auth/options"));
      const me = await api<Person>("/me");
      setPerson(me);
      const list = await api<Museum[]>("/museums");
      setMuseums(list);
      setSelected(list[0]?.id || "");
    } catch (e) {
      if (e instanceof Error && e.message === "signed-out") {
        setPerson(null);
        setMuseums([]);
        setExhibits([]);
        setSelected("");
        setActive(null);
      } else if (e instanceof Error) setError(e.message);
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    void load();
  }, []);
  useEffect(() => {
    let ignore = false;
    setExhibits([]);
    setActive(null);
    setAdding(false);
    if (selected) {
      setLoading(true);
      api<Exhibit[]>(`/museums/${selected}/exhibits`)
        .then((list) => {
          if (!ignore) setExhibits(list);
        })
        .catch((e) => {
          if (!ignore) setError(e.message);
        })
        .finally(() => {
          if (!ignore) setLoading(false);
        });
    }
    return () => {
      ignore = true;
    };
  }, [selected]);
  async function createMuseum(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const museum = await api<Museum>("/museums", person?.csrf_token, {
        title: data.get("title"),
      });
      setMuseums([...museums, museum]);
      setSelected(museum.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please try again.");
    } finally {
      setBusy(false);
    }
  }
  async function developmentSignin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await api("/auth/dev", authOptions?.csrf_token, {
        username: data.get("username"),
        password: data.get("password"),
      });
      await load();
    } catch {
      setError(
        "Development sign-in failed. Check the displayed development credentials and try again.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <header>
        <a className="brand" href="/">
          தலைமுறை<span>THALAIMURAI</span>
        </a>
        <span className="private">Private family museum</span>
        <button
          className="quiet install-button"
          onClick={() => setInstallHelp(!installHelp)}
        >
          Install help
        </button>
        {person && (
          <button
            className="quiet"
            onClick={async () => {
              try {
                await api("/auth/signout", person.csrf_token, {});
                setPerson(null);
                setMuseums([]);
                setExhibits([]);
                setActive(null);
                setSelected("");
                setAuthOptions(await api<AuthOptions>("/auth/options"));
              } catch {
                setError("Sign-out failed. Please try again.");
              }
            }}
          >
            Sign out
          </button>
        )}
      </header>
      <main id="main">
        {person?.development && (
          <p className="dev-banner" role="status">
            Development access · fixed test account · use synthetic objects only
          </p>
        )}
        {installHelp && (
          <aside
            className="panel install-help"
            aria-label="Install Thalaimurai"
          >
            <h2>Keep your museum close</h2>
            <p>
              Installation is optional. The same address works in your browser.
            </p>
            <ul>
              <li>
                Android / desktop Chrome or Edge: open the browser menu and
                choose “Install app” or “Add to Home screen” when available.
              </li>
              <li>
                iPhone / iPad Safari: use Share, then “Add to Home Screen” and
                “Add”.
              </li>
            </ul>
            <p className="muted">
              A connection is needed for private photographs and stories. This
              app does not keep an offline copy of your family media.
            </p>
            <button className="quiet" onClick={() => setInstallHelp(false)}>
              Close install help
            </button>
          </aside>
        )}
        <div aria-live="polite">
          {loading && <p className="notice">Opening your museum…</p>}
        </div>
        {error && (
          <div className="error" role="alert">
            {error}
            <button className="quiet" onClick={() => void load()}>
              Try again
            </button>
          </div>
        )}
        {!loading && !person ? (
          <section className="welcome">
            <p className="eyebrow">MEMORIES, HELD TOGETHER</p>
            <h1>
              Every object
              <br />
              has a story.
            </h1>
            <p className="intro">
              The lamp that lit a celebration. A letter kept for decades.
              Discover what your family remembers, in their own words.
            </p>
            {authOptions?.development_login ? (
              <form className="panel dev-login" onSubmit={developmentSignin}>
                <h2>Development sign-in</h2>
                <p className="muted">
                  Fixed local test account. Use synthetic objects only.
                </p>
                <label>
                  Username
                  <input
                    name="username"
                    type="email"
                    required
                    defaultValue="curator@thalaimurai.local"
                    autoComplete="username"
                  />
                </label>
                <label>
                  Password
                  <input
                    name="password"
                    type="password"
                    required
                    defaultValue="thalaimurai-dev"
                    autoComplete="current-password"
                  />
                </label>
                <p className="muted">
                  Dev credentials: curator@thalaimurai.local / thalaimurai-dev
                </p>
                <button disabled={busy}>
                  {busy ? "Signing in…" : "Sign in for development"}
                </button>
              </form>
            ) : authOptions?.oidc_login ? (
              <a className="button" href="/api/v1/auth/login">
                Open your family museum <span aria-hidden="true">↗</span>
              </a>
            ) : (
              <p className="notice">
                Sign-in is not configured. See the local setup in the project
                README.
              </p>
            )}
            <p className="muted">
              A private space for your family. Sign in to begin.
            </p>
            <div className="principles">
              <span>Original voices</span>
              <span>Connected memories</span>
              <span>Stories with sources</span>
            </div>
          </section>
        ) : (
          person && (
            <>
              <div className="section-heading">
                <div>
                  <p className="eyebrow">YOUR FAMILY COLLECTION</p>
                  <h1>
                    {active
                      ? active.title
                      : museums.find((m) => m.id === selected)?.title ||
                        "A home for your memories"}
                  </h1>
                </div>
                {selected && curator && !adding && !active && (
                  <button onClick={() => setAdding(true)}>
                    Add object <span aria-hidden="true">＋</span>
                  </button>
                )}
              </div>
              {museums.length > 1 && !active && (
                <label className="museum-select">
                  Museum
                  <select
                    value={selected}
                    onChange={(e) => setSelected(e.target.value)}
                  >
                    {museums.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.title}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {!selected ? (
                <form
                  className="panel form"
                  onSubmit={(e) => void createMuseum(e)}
                >
                  <h2>Create your private museum</h2>
                  <p>
                    Give your family's collection a name. Only authorized family
                    members will have access.
                  </p>
                  <label>
                    Museum name
                    <input
                      name="title"
                      required
                      maxLength={120}
                      placeholder="Our family museum"
                      autoComplete="off"
                    />
                  </label>
                  <button disabled={busy}>
                    {busy ? "Creating…" : "Create museum"}
                  </button>
                </form>
              ) : adding ? (
                <CaptureForm
                  museumId={selected}
                  csrf={person.csrf_token}
                  onCancel={() => setAdding(false)}
                  onSaved={(item) => {
                    setExhibits([item, ...exhibits]);
                    setAdding(false);
                    setActive(item);
                  }}
                />
              ) : active ? (
                <article className="panel story">
                  <button className="quiet" onClick={() => setActive(null)}>
                    ← Back to collection
                  </button>
                  <p className="badge">
                    {active.status === "published"
                      ? "Published"
                      : "Draft · private"}
                  </p>
                  {active.cover_asset_id && (
                    <img
                      className="detail-photo"
                      src={`/api/v1/assets/${active.cover_asset_id}/content`}
                      alt={active.title}
                    />
                  )}
                  <h2>What we know so far</h2>
                  <p className="preserve">
                    {active.context ||
                      "No context added yet. The story begins with a question."}
                  </p>
                  <hr />
                  {curator && (
                    <EvidencePanel
                      key={active.id}
                      exhibitId={active.id}
                      csrf={person.csrf_token}
                    />
                  )}
                  <hr />
                  <h2>The next chapter</h2>
                  <p>
                    Invitations, voice interviews, source-linked stories and
                    evidence exploration are planned P0 features. Your object
                    photograph and confirmed context are saved privately.
                  </p>
                </article>
              ) : !loading && exhibits.length === 0 ? (
                <section className="empty panel">
                  <div className="object-mark" aria-hidden="true">
                    ✧
                  </div>
                  <h2>
                    {curator
                      ? "Begin with something worth remembering."
                      : "Your family's stories will appear here."}
                  </h2>
                  <p>
                    {curator
                      ? "Add the first object your family remembers. A small detail can open a whole conversation."
                      : "Your curator will publish exhibits after reviewing the family's contributions."}
                  </p>
                  {curator && (
                    <button onClick={() => setAdding(true)}>
                      Add the first object
                    </button>
                  )}
                </section>
              ) : (
                <div className="gallery">
                  {exhibits.map((item) => (
                    <button
                      className="exhibit"
                      key={item.id}
                      onClick={() => setActive(item)}
                    >
                      {item.cover_asset_id ? (
                        <img
                          className="exhibit-photo"
                          src={`/api/v1/assets/${item.cover_asset_id}/content`}
                          alt={item.title}
                          loading="lazy"
                        />
                      ) : (
                        <div className="exhibit-art" aria-hidden="true">
                          ✧
                        </div>
                      )}
                      <div className="exhibit-copy">
                        <span className="badge">
                          {item.status === "published" ? "Published" : "Draft"}
                        </span>
                        <h2>{item.title}</h2>
                        <p>
                          {item.context || "A story waiting to be discovered."}
                        </p>
                        <span className="text-link">Explore object →</span>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </>
          )
        )}
      </main>
      <footer>
        Every object has a story.
        <span>Private by design. Preserved with care.</span>
      </footer>
    </>
  );
}
