"use client";
import { FormEvent, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  ArrowUpRight,
  BookOpen,
  Check,
  ImagePlus,
  Landmark,
  LockKeyhole,
  Plus,
  UserRound,
} from "lucide-react";
import CaptureForm, { type CapturedExhibit } from "./capture-form";
import EvidencePanel from "./evidence-panel";
import InvestigationPanel from "./investigation-panel";
import StoryPanel from "./story-panel";
import AccessPanel from "./access-panel";
import EmailLogin from "./email-login";
import { ApiError, request } from "../lib/api";

type Museum = { id: string; title: string; role: string };
export type Person = {
  id: string;
  display_name: string;
  csrf_token: string;
  development: boolean;
};
type Auth = {
  development_login: boolean;
  oidc_login: boolean;
  email_login?: boolean;
  csrf_token: string;
  demo_enabled?: boolean;
};
type Exhibit = CapturedExhibit & { museum_id: string };

function Brand() {
  return (
    <Link href="/" prefetch={false} className="brand">
      <span lang="ta">தலைமுறை</span>
      <small>THALAIMURAI</small>
    </Link>
  );
}
function InstallHelp() {
  return (
    <details className="install-help">
      <summary>Install on your device</summary>
      <p>
        You can keep using your browser, or add Thalaimurai to your home screen.
      </p>
      <ul>
        <li>
          Chrome / Edge: open the browser menu and choose “Install app” or “Add
          to Home screen”, when available.
        </li>
        <li>iPhone / iPad Safari: Share → Add to Home Screen → Add.</li>
      </ul>
      <p className="muted">
        A connection is needed to open your private photographs and stories.
      </p>
    </details>
  );
}

export default function MuseumApp() {
  const router = useRouter();
  const params = useSearchParams();
  const [person, setPerson] = useState<Person | null>(null);
  const [auth, setAuth] = useState<Auth | null>(null);
  const [museums, setMuseums] = useState<Museum[]>([]);
  const [boot, setBoot] = useState(true);
  const [authError, setAuthError] = useState("");
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const [exhibits, setExhibits] = useState<Exhibit[]>([]);
  const [active, setActive] = useState<Exhibit | null>(null);
  const [resourceError, setResourceError] = useState("");
  const [loading, setLoading] = useState(false);
  const [version, setVersion] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);
  const museumId = params.get("museum") || museums[0]?.id || "";
  const exhibitId = params.get("exhibit") || "";
  const screen = params.get("screen") || "museum";
  const museum = museums.find((item) => item.id === museumId);
  const curator = museum?.role === "curator";
  const museumHref = museumId
    ? `/?museum=${encodeURIComponent(museumId)}`
    : "/";
  const accountHref = museumId
    ? `${museumHref}&screen=account`
    : "/?screen=account";
  const captureHref = `${museumHref}&screen=capture`;
  function openExhibit(item: CapturedExhibit) {
    router.push(
      `/?museum=${encodeURIComponent(museumId)}&exhibit=${encodeURIComponent(item.id)}`,
    );
  }

  async function bootstrap() {
    setBoot(true);
    setAuthError("");
    try {
      setAuth(await request<Auth>("/auth/options"));
      let current: Person;
      try {
        current = await request<Person>("/me");
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) {
          setPerson(null);
          setMuseums([]);
          setActive(null);
          setExhibits([]);
          return;
        }
        throw e;
      }
      setPerson(current);
      setMuseums(await request<Museum[]>("/museums"));
    } catch (e) {
      setAuthError(
        e instanceof Error ? e.message : "Your museum could not be opened.",
      );
    } finally {
      setBoot(false);
    }
  }
  useEffect(() => {
    void bootstrap();
  }, []);
  useEffect(() => {
    let ignore = false;
    setResourceError("");
    setLoading(false);
    setActive(null);
    setExhibits([]);
    if (!person || screen === "account" || screen === "capture" || !museumId)
      return;
    setLoading(true);
    const work = exhibitId
      ? request<Exhibit>(`/exhibits/${exhibitId}`)
      : request<Exhibit[]>(`/museums/${museumId}/exhibits`);
    work
      .then((data) => {
        if (ignore) return;
        if (exhibitId) {
          const item = data as Exhibit;
          if (item.museum_id !== museumId) {
            setResourceError(
              "This exhibit is unavailable in the selected museum.",
            );
            return;
          }
          setActive(item);
        } else setExhibits(data as Exhibit[]);
      })
      .catch((e) => {
        if (!ignore)
          setResourceError(
            e instanceof Error
              ? e.message
              : "This collection could not be loaded.",
          );
      })
      .finally(() => {
        if (!ignore) setLoading(false);
      });
    return () => {
      ignore = true;
    };
  }, [person?.id, museumId, exhibitId, screen, version]);
  useEffect(() => {
    setFormError("");
    heading.current?.focus({ preventScroll: true });
  }, [screen, exhibitId]);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setFormError("");
    try {
      await request("/auth/dev", {
        csrf: auth?.csrf_token,
        body: {
          username: form.get("username"),
          password: form.get("password"),
        },
      });
      await bootstrap();
    } catch (e) {
      setFormError(
        e instanceof Error ? e.message : "Sign-in failed. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function createMuseum(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setFormError("");
    try {
      const item = await request<Museum>("/museums", {
        csrf: person?.csrf_token,
        body: { title: form.get("title") },
      });
      setMuseums((current) => [...current, item]);
      router.push(`/?museum=${item.id}`);
    } catch (e) {
      setFormError(
        e instanceof Error ? e.message : "Your museum could not be created.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function signOut() {
    setBusy(true);
    setFormError("");
    try {
      await request("/auth/signout", { csrf: person?.csrf_token, body: {} });
      setPerson(null);
      setMuseums([]);
      setActive(null);
      setExhibits([]);
      router.replace("/");
      await bootstrap();
    } catch (e) {
      setFormError(
        e instanceof Error ? e.message : "Please try signing out again.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (boot)
    return (
      <main className="loading-app">
        <Brand />
        <div className="loading-card" role="status">
          <span className="loading-dot" />
          Opening your museum…
        </div>
      </main>
    );
  if (!person)
    return (
      <div className="welcome-shell">
        <header className="welcome-header">
          <Brand />
          <span className="privacy-note">
            <LockKeyhole size={16} />
            Private by design
          </span>
        </header>
        <main id="main" className="welcome-grid">
          <section className="welcome-story">
            <p className="eyebrow">YOUR FAMILY, IN THEIR OWN WORDS</p>
            <h1>
              Every object
              <br />
              has a story.
            </h1>
            <p className="intro">
              A photograph. A well-loved heirloom. A letter kept for years.
              Begin with something familiar and discover what your family
              remembers.
            </p>
            <div className="heritage-frame" aria-hidden="true">
              <div className="heritage-object">
                <BookOpen size={80} strokeWidth={1} />
              </div>
              <span>
                A place for the things
                <br />
                and people you remember.
              </span>
            </div>
            <ol className="welcome-steps">
              <li>
                <span>01</span>Add an object
              </li>
              <li>
                <span>02</span>Ask your family
              </li>
              <li>
                <span>03</span>Keep the story
              </li>
            </ol>
          </section>
          <section className="signin-panel panel">
            <p className="eyebrow">WELCOME TO THALAIMURAI</p>
            <h2>Open your family museum</h2>
            {exhibitId && <p className="notice">This exhibit is private. Sign in with an authorized account. If you need access, ask your curator for a viewer invitation.</p>}
            <p>One private place for your objects, voices and memories.</p>
            {auth?.demo_enabled && <div className="demo-entry">
              <Link className="button" href="/demo" prefetch={false}>Try the demo <ArrowUpRight size={18} /></Link>
              <p className="muted">No account needed. Explore a fictional museum, its sources and differing memories.</p>
              <p className="eyebrow">OR SIGN IN TO YOUR PRIVATE MUSEUM</p>
            </div>}
            {(authError || formError) && (
              <p className="error" role="alert">
                {authError || formError}
              </p>
            )}
            {auth?.development_login ? (
              <form onSubmit={signIn} className="signin-form">
                <span className="badge">Development access</span>
                <label>
                  Username
                  <input
                    name="username"
                    type="email"
                    autoComplete="username"
                    defaultValue="curator@thalaimurai.local"
                    required
                  />
                </label>
                <label>
                  Password
                  <input
                    name="password"
                    type="password"
                    autoComplete="current-password"
                    defaultValue="thalaimurai-dev"
                    required
                  />
                </label>
                <button disabled={busy}>
                  {busy ? "Signing in…" : "Sign in for development"}
                  <ArrowUpRight size={18} />
                </button>
                <details className="dev-details">
                  <summary>Local test credentials</summary>
                  <p>
                    curator@thalaimurai.local
                    <br />
                    thalaimurai-dev
                  </p>
                  <p>Use synthetic objects in this development workspace.</p>
                </details>
              </form>
            ) : auth?.email_login ? (
              <EmailLogin csrf={auth.csrf_token} next={exhibitId ? `${museumHref}&exhibit=${encodeURIComponent(exhibitId)}` : museumHref} />
            ) : auth?.oidc_login ? (
              <a className="button" href={`/api/v1/auth/login?next=${encodeURIComponent(exhibitId ? `${museumHref}&exhibit=${encodeURIComponent(exhibitId)}` : museumHref)}`}>
                Continue to sign in
                <ArrowUpRight size={18} />
              </a>
            ) : (
              <p className="notice">
                Sign-in is unavailable. Please contact your museum curator.
              </p>
            )}
            {authError && (
              <button className="quiet" onClick={() => void bootstrap()}>
                Try opening again
              </button>
            )}
            <p className="signin-privacy">
              <LockKeyhole size={18} />
              Your family collection is visible only to people with access.
            </p>
            <InstallHelp />
          </section>
        </main>
        <footer className="welcome-footer">
          Every object has a story. Every voice matters.
        </footer>
      </div>
    );

  return (
    <div className="app-shell">
      <aside className="app-sidebar">
        <Brand />
        <nav className="primary-nav" aria-label="Main navigation">
          <Link
            href={museumHref}
            prefetch={false}
            aria-current={screen !== "account" ? "page" : undefined}
          >
            <Landmark size={20} />
            Museum
          </Link>
          <Link
            href={accountHref}
            prefetch={false}
            aria-current={screen === "account" ? "page" : undefined}
          >
            <UserRound size={20} />
            Account
          </Link>
        </nav>
        <div className="sidebar-note">
          <LockKeyhole size={18} />
          <p>
            A private collection.
            <br />A shared family story.
          </p>
          {person.development && <span className="badge">Development</span>}
        </div>
      </aside>
      <div className="app-content">
        <header className="workspace-header">
          <span className="privacy-note">
            <LockKeyhole size={15} />
            Private family museum
          </span>
          <span className="member-name">{person.display_name}</span>
        </header>
        <main id="main" className="workspace-main">
          {authError && (
            <div className="error" role="alert">
              {authError}
              <button className="quiet" onClick={() => void bootstrap()}>
                Try again
              </button>
            </div>
          )}
          {screen === "account" ? (
            <>
              <div className="page-heading">
                <p className="eyebrow">YOUR PRIVATE SPACE</p>
                <h1 tabIndex={-1} ref={heading}>
                  Account & privacy
                </h1>
              </div>
              <div className="account-grid">
                <section className="panel">
                  <UserRound size={28} />
                  <h2>{person.display_name}</h2>
                  <p>
                    {person.development
                      ? "You’re using the fixed local development account. Add synthetic objects only."
                      : "Your sign-in gives access only to museums where you are a member."}
                  </p>
                  {formError && (
                    <p className="error" role="alert">
                      {formError}
                    </p>
                  )}
                  <button
                    className="quiet"
                    disabled={busy}
                    onClick={() => void signOut()}
                  >
                    Sign out
                  </button>
                </section>
                <section className="panel">
                  <h2>Your family’s privacy</h2>
                  <p>
                    Original photographs and supporting documents are stored
                    privately. Supporting sources remain in the curator
                    workspace while they are being reviewed.
                  </p>
                  <p>
                    Your private collection needs a connection. Photographs and
                    stories are not saved for offline access.
                  </p>
                  <InstallHelp />
                </section>
              </div>
              {curator && <AccessPanel museumId={museumId} csrf={person.csrf_token} />}
            </>
          ) : !museumId ? (
            <section className="setup-layout">
              <div className="page-heading">
                <p className="eyebrow">THE FIRST CHAPTER</p>
                <h1 tabIndex={-1} ref={heading}>
                  A home for your family’s memories
                </h1>
                <p>
                  Start a private collection. The first object is all you need.
                </p>
              </div>
              <form className="panel form" onSubmit={createMuseum}>
                <Landmark size={28} />
                <h2>Create your private museum</h2>
                <p>Choose a name that feels like home.</p>
                {formError && (
                  <p className="error" role="alert">
                    {formError}
                  </p>
                )}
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
                  <ArrowUpRight size={18} />
                </button>
                <p className="muted">
                  Only authorized family members can open this collection.
                </p>
              </form>
            </section>
          ) : (
            <>
              {(exhibitId || screen === "capture") && (
                <Link href={museumHref} prefetch={false} className="back-link">
                  <ArrowLeft size={18} />
                  Back to museum
                </Link>
              )}
              <div className="page-heading">
                <div>
                  <p className="eyebrow">
                    {screen === "capture"
                      ? "ADD TO THE COLLECTION"
                      : exhibitId
                        ? "AN OBJECT, A BEGINNING"
                        : "YOUR FAMILY COLLECTION"}
                  </p>
                  <h1 tabIndex={-1} ref={heading}>
                    {screen === "capture"
                      ? "Add an object"
                      : active?.title || museum?.title || "Your museum"}
                  </h1>
                  {!exhibitId && screen !== "capture" && (
                    <p>Small objects. Memories worth keeping.</p>
                  )}
                </div>
                {curator && !exhibitId && screen !== "capture" && (
                  <Link className="button" href={captureHref} prefetch={false}>
                    <Plus size={20} />
                    Add object
                  </Link>
                )}
              </div>
              {museums.length > 1 && !exhibitId && screen !== "capture" && (
                <label className="museum-select">
                  Collection
                  <select
                    value={museumId}
                    onChange={(e) => router.push(`/?museum=${e.target.value}`)}
                  >
                    {museums.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.title}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {resourceError ? (
                <section className="panel error" role="alert">
                  <h2>This collection could not be opened</h2>
                  <p>{resourceError}</p>
                  <button
                    className="quiet"
                    onClick={() => setVersion((v) => v + 1)}
                  >
                    Try again
                  </button>
                </section>
              ) : loading ? (
                <div className="loading-card" role="status">
                  Opening your collection…
                </div>
              ) : screen === "capture" ? (
                curator ? (
                  <div className="capture-layout">
                    <CaptureForm
                      museumId={museumId}
                      csrf={person.csrf_token}
                      onCancel={() => router.push(museumHref)}
                      onSaved={openExhibit}
                    />
                    <aside className="capture-note">
                      <ImagePlus size={28} />
                      <h2>Begin with what you know</h2>
                      <p>
                        A clear photograph and a familiar name are enough. You
                        can add supporting documents and ask relatives about the
                        missing details next.
                      </p>
                      <p className="muted">
                        Your original photograph stays private.
                      </p>
                    </aside>
                  </div>
                ) : (
                  <p className="notice">
                    Only a curator can add objects to this collection.
                  </p>
                )
              ) : active ? (
                <>
                  <article className="object-overview">
                    <div className="object-image-frame">
                      {active.cover_asset_id ? (
                        <img
                          className="detail-photo"
                          src={`/api/v1/assets/${active.cover_asset_id}/content`}
                          alt={active.title}
                        />
                      ) : (
                        <ImagePlus size={64} aria-label="No photograph added" />
                      )}
                    </div>
                    <section className="panel object-context">
                      <span className="badge">
                        {active.status === "published"
                          ? "Published"
                          : "Draft · private"}
                      </span>
                      <h2>What we know so far</h2>
                      <p className="preserve">
                        {active.context ||
                          "A story waiting to be discovered. The details you add here will help your family begin."}
                      </p>
                      <div className="context-footnote">
                        <Check size={18} />
                        <span>Object details confirmed by the curator</span>
                      </div>
                    </section>
                  </article>
                  <StoryPanel
                    key={`story-${active.id}`}
                    exhibitId={active.id}
                    csrf={person.csrf_token}
                    curator={curator}
                  />
                  {curator && (
                    <AccessPanel museumId={museumId} exhibitId={active.id} csrf={person.csrf_token} />
                  )}
                  {curator && (
                    <div className="exhibit-workspace">
                      <InvestigationPanel
                        key={`interview-${active.id}`}
                        exhibitId={active.id}
                        csrf={person.csrf_token}
                        onEvidenceRemoved={() => setVersion(v => v + 1)}
                      />
                      <section className="panel">
                        <EvidencePanel
                          key={active.id}
                          exhibitId={active.id}
                          csrf={person.csrf_token}
                        />
                      </section>
                    </div>
                  )}
                </>
              ) : (
                <>
                  {exhibits.length === 0 ? (
                    <section className="empty panel">
                      <div className="empty-icon">
                        <ImagePlus size={36} />
                      </div>
                      <h2>
                        {curator
                          ? "Begin with something worth remembering."
                          : "Your family’s stories will appear here."}
                      </h2>
                      <p>
                        {curator
                          ? "An old photograph, a keepsake, a letter. Add the first object your family remembers."
                          : "Your curator will publish exhibits after reviewing the family’s contributions."}
                      </p>
                      {curator && (
                        <Link
                          className="button"
                          href={captureHref}
                          prefetch={false}
                        >
                          <Plus size={20} />
                          Add the first object
                        </Link>
                      )}
                    </section>
                  ) : (
                    <>
                      <p className="collection-caption">
                        {exhibits.length}{" "}
                        {exhibits.length === 1 ? "object" : "objects"} in this
                        collection
                      </p>
                      <div className="gallery">
                        {exhibits.map((item) => (
                          <Link
                            className="exhibit"
                            key={item.id}
                            href={`/?museum=${museumId}&exhibit=${item.id}`}
                            prefetch={false}
                          >
                            {item.cover_asset_id ? (
                              <img
                                className="exhibit-photo"
                                src={`/api/v1/assets/${item.cover_asset_id}/content`}
                                alt={item.title}
                                loading="lazy"
                              />
                            ) : (
                              <div className="exhibit-art">
                                <ImagePlus size={42} />
                              </div>
                            )}
                            <div className="exhibit-copy">
                              <span className="badge">
                                {item.status === "published"
                                  ? "Published"
                                  : "Draft"}
                              </span>
                              <h2>{item.title}</h2>
                              <p>
                                {item.context ||
                                  "A story waiting to be discovered."}
                              </p>
                              <span className="text-link">
                                Explore object
                                <ArrowUpRight size={17} />
                              </span>
                            </div>
                          </Link>
                        ))}
                      </div>
                    </>
                  )}
                </>
              )}
            </>
          )}
        </main>
        <footer className="app-footer">
          Preserved with care. Shared with family.
        </footer>
      </div>
    </div>
  );
}
