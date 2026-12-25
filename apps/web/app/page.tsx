"use client";
import { FormEvent, useEffect, useState } from "react";

type Museum = { id: string; title: string; role: string };
type Exhibit = { id: string; title: string; context: string; status: string };
type Person = { display_name: string; csrf_token: string };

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
      const me = await api<Person>("/me");
      setPerson(me);
      const list = await api<Museum[]>("/museums");
      setMuseums(list);
      setSelected(list[0]?.id || "");
    } catch (e) {
      if (e instanceof Error && e.message !== "signed-out") setError(e.message);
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
  async function submit(
    event: FormEvent<HTMLFormElement>,
    kind: "museum" | "exhibit",
  ) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    setError("");
    try {
      if (kind === "museum") {
        const museum = await api<Museum>("/museums", person?.csrf_token, {
          title: data.get("title"),
        });
        setMuseums([...museums, museum]);
        setSelected(museum.id);
      } else {
        const exhibit = await api<Exhibit>(
          `/museums/${selected}/exhibits`,
          person?.csrf_token,
          {
            title: data.get("title"),
            context: data.get("context"),
            identity_confirmed: data.get("confirmed") === "on",
          },
        );
        setExhibits([exhibit, ...exhibits]);
        setAdding(false);
        setActive(exhibit);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please try again.");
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
            <a className="button" href="/api/v1/auth/login">
              Open your family museum <span aria-hidden="true">↗</span>
            </a>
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
                    Add object context <span aria-hidden="true">＋</span>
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
                  onSubmit={(e) => void submit(e, "museum")}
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
                <form
                  className="panel form"
                  onSubmit={(e) => void submit(e, "exhibit")}
                >
                  <p className="eyebrow">NEW EXHIBIT · CONTEXT FIRST</p>
                  <h2>What does your family remember?</h2>
                  <p className="notice">
                    Image capture and private media upload are coming in the
                    next build. You can save the object's context now.
                  </p>
                  <label>
                    Object name
                    <input
                      name="title"
                      required
                      maxLength={160}
                      autoFocus
                      placeholder="A brass lamp, an old photograph…"
                    />
                  </label>
                  <label>
                    What you already know{" "}
                    <span className="muted">(optional)</span>
                    <textarea
                      name="context"
                      maxLength={5000}
                      rows={5}
                      placeholder="Include only details you can confirm. It's okay to leave questions unanswered."
                    />
                  </label>
                  <label className="check">
                    <input type="checkbox" name="confirmed" required />I confirm
                    this object description. Uncertain details are marked as
                    uncertain.
                  </label>
                  <div className="actions">
                    <button disabled={busy}>
                      {busy ? "Saving…" : "Save object context"}
                    </button>
                    <button
                      type="button"
                      className="quiet"
                      disabled={busy}
                      onClick={() => setAdding(false)}
                    >
                      Cancel
                    </button>
                  </div>
                </form>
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
                  <h2>What we know so far</h2>
                  <p className="preserve">
                    {active.context ||
                      "No context added yet. The story begins with a question."}
                  </p>
                  <hr />
                  <h2>The next chapter</h2>
                  <p>
                    Invitations, voice interviews, source-linked stories and
                    evidence exploration are planned P0 features. This build
                    saves your object context.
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
                      Add the first object context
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
                      <div className="exhibit-art" aria-hidden="true">
                        ✧
                      </div>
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
