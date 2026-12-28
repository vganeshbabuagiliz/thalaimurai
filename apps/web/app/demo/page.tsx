"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowLeft, ArrowUpRight, BookOpen, Headphones, Landmark, LogOut } from "lucide-react";
import StoryPanel from "../components/story-panel";
import { ApiError, request } from "../lib/api";

type Exhibit = { id: string; title: string; context: string; image_url: string };
type Museum = { title: string; notice: string; exhibits: Exhibit[] };
export default function Demo() {
  const [museum, setMuseum] = useState<Museum | null>(null);
  const [active, setActive] = useState<Exhibit | null>(null);
  const [csrf, setCsrf] = useState("");
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);

  async function load() {
    setMuseum(await request<Museum>("/demo/museum"));
    setReady(true);
  }
  async function start() {
    setBusy(true); setError("");
    try {
      const options = await request<{ csrf_token: string }>("/auth/options"); setCsrf(options.csrf_token);
      await request("/demo/start", { csrf: options.csrf_token, body: {} });
      await load(); setVersion(v => v + 1);
    } catch (e) {
      setMuseum(null); setActive(null); setReady(false);
      setError(e instanceof Error ? e.message : "The demo could not be opened. Please try again.");
    } finally { setBusy(false); }
  }
  useEffect(() => { void start(); }, []);
  useEffect(() => { heading.current?.focus(); }, [active?.id]);
  useEffect(() => {
    if (!ready) return;
    // Clear displayed sources when a session expires, demo is disabled or the fixture
    // is withdrawn. Recheck on return to the tab as well as during active viewing.
    const check = async () => {
      try { await load(); }
      catch (e) {
        setMuseum(null); setActive(null); setReady(false);
        setError(e instanceof ApiError ? e.message : "Connection interrupted. Reopen the demo to continue.");
      }
    };
    const visible = () => { if (!document.hidden) void check(); };
    const timer = setInterval(() => void check(), 30000);
    document.addEventListener("visibilitychange", visible);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", visible); };
  }, [ready]);
  async function leave() {
    setBusy(true); setError("");
    try {
      await request("/demo/end", { csrf, body: {} });
      location.assign("/");
    } catch (e) { setError(e instanceof Error ? e.message : "Please try leaving again."); }
    finally { setBusy(false); }
  }
  return <div className="demo-shell">
    <header className="demo-header">
      <Link className="brand" href="/" prefetch={false}><span lang="ta">தலைமுறை</span><small>THALAIMURAI</small></Link>
      <Link className="back-link" href="/" prefetch={false}>Private museum sign-in <ArrowUpRight size={18} /></Link>
    </header>
    <main id="main" className="demo-main">
      <div className="demo-banner"><span className="badge">Demo museum · fictional objects and memories</span>
        <p>Explore freely without an account. This read-only showcase contains scripted stories and synthetic voice samples. Your family’s museums remain private.</p>
      </div>
      {error && <div className="notice" role="alert"><p>{error}</p><button disabled={busy} onClick={() => void start()}>Reopen fictional demo</button></div>}
      {busy && !museum && <p role="status">Opening the fictional museum…</p>}
      {museum && <>
        <div className="section-heading">
          {active ? <button className="quiet" onClick={() => setActive(null)}><ArrowLeft size={18} /> Back to demo museum</button>
            : <p className="eyebrow">EVERY OBJECT HAS A STORY</p>}
          <button className="quiet" disabled={busy} onClick={() => void leave()}><LogOut size={18} /> Leave demo</button>
        </div>
        <h1 ref={heading} tabIndex={-1}>{active?.title || museum.title}</h1>
        {!active ? <>
          <p className="intro">An heirloom can be the beginning of a conversation. Follow the stories around this imagined family object.</p>
          <div className="demo-guide">
            <article><Landmark size={24} /><h2>Start with an object</h2><p>A brass lamp, a family occasion and a few missing details.</p></article>
            <article><Headphones size={24} /><h2>Hear both accounts</h2><p>Listen to synthetic readings of the fictional source scripts.</p></article>
            <article><BookOpen size={24} /><h2>Follow the evidence</h2><p>Compare the two years. Explore the connections without choosing a winner.</p></article>
          </div>
          <div className="gallery">{museum.exhibits.map(exhibit => <button className="exhibit demo-exhibit" key={exhibit.id} onClick={() => setActive(exhibit)}>
            <img className="exhibit-photo" src={exhibit.image_url} alt="Generated illustration of a fictional brass lamp" />
            <span className="exhibit-copy"><span className="badge">Fictional showcase</span><h2>{exhibit.title}</h2><p>{exhibit.context}</p><span className="text-link">Explore the lamp <ArrowUpRight size={18} /></span></span>
          </button>)}</div>
        </> : <>
          <article className="object-overview"><div className="object-image-frame"><img className="detail-photo" src={active.image_url} alt="Generated illustration of a fictional brass lamp" /></div>
            <section className="panel object-context"><h2>An imagined heirloom</h2><p>{active.context}</p><p className="muted">The narrative and quotations are prewritten fictional examples. Voice samples are synthetic readings, not recordings of real relatives. Browsing makes no live AI calls.</p></section>
          </article>
          <StoryPanel key={`${active.id}:${version}`} exhibitId={active.id} csrf="" curator={false} demo />
          <section className="panel"><h2>Who else remembers?</h2><p>The shop and purchase year remain unresolved. In your own museum, you could invite a relative to answer the next question, review their words and approve an updated story.</p>
            <Link className="button quiet" href="/" prefetch={false}>Open your private museum <ArrowUpRight size={18} /></Link>
          </section>
        </>}
      </>}
    </main>
    <footer className="welcome-footer">A fictional demonstration. Real family memories are shared only with authorized people.</footer>
  </div>;
}
