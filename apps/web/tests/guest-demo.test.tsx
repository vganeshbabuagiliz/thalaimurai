import React from "react";
import { render, screen, fireEvent, waitFor, cleanup, within, act } from "@testing-library/react";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import Demo from "../app/demo/page";
import MuseumApp from "../app/components/museum-app";
import StoryPanel from "../app/components/story-panel";
const api = vi.hoisted(() => ({ request: vi.fn(), ApiError: class extends Error { constructor(public status: number, message: string) { super(message); } } }));
vi.mock("../app/lib/api", () => api);
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }), useSearchParams: () => new URLSearchParams() }));
const fixture = { title: "A fictional family museum", notice: "Fictional", exhibits: [{ id: "demo-lamp", title: "The story of a brass lamp", context: "Scripted example.", image_url: "/api/v1/demo/assets/cover/content" }] };
const story = { id: "s", status: "approved", revision: 1, stale: false, quest: null,
  blocks: [{ id: "b", text: "A fictional lamp was remembered differently.", claim_ids: ["c"], locked: false }],
  claims: [{ id: "c", subject: "Fictional lamp", predicate: "year", value: "1978", status: "reported", conflict_group: null,
    sources: [{ label: "Fictional aunt · synthetic voice", excerpt: "Fictional account in 1978.", audio_url: "/api/v1/demo/sources/a/audio" }] }] };
function normal(path: string) {
  if (path === "/auth/options") return { csrf_token: "csrf", demo_enabled: true };
  if (path === "/demo/start") return { url: "/demo" };
  if (path === "/demo/museum") return fixture;
  if (path.endsWith("/story")) return { story };
  if (path.endsWith("/graph")) return { engine: "apache-age", story_id: "s", relations: story.claims };
  throw new Error(`Unexpected request ${path}`);
}
beforeEach(() => { api.request.mockReset(); api.request.mockImplementation(async (p: string) => normal(p)); });
afterEach(() => { cleanup(); vi.useRealTimers(); });

it("offers Try the demo alongside private sign-in without logging in", async () => {
  api.request.mockImplementation(async (p: string) => {
    if (p === "/me") throw new api.ApiError(401, "Sign in");
    return { csrf_token: "csrf", demo_enabled: true, oidc_login: true };
  });
  render(<MuseumApp />);
  expect((await screen.findByRole("link", { name: "Try the demo" })).getAttribute("href")).toBe("/demo");
  expect(screen.getByRole("link", { name: "Continue to sign in" })).toBeTruthy();
  expect(api.request).not.toHaveBeenCalledWith("/demo/start", expect.anything());
});

it("opens the fictional gallery and story using only demo read endpoints", async () => {
  render(<Demo />);
  await screen.findByRole("heading", { name: "A fictional family museum" });
  fireEvent.click(screen.getByRole("button", { name: /Explore the lamp/ }));
  await screen.findByText("A fictional lamp was remembered differently.");
  expect(screen.getByText("Scripted demonstration · fictional")).toBeTruthy();
  fireEvent.click(screen.getByText("Sources"));
  expect(screen.getByText("Fictional account in 1978.")).toBeTruthy();
  expect(document.querySelector("audio")?.getAttribute("src")).toBe("/api/v1/demo/sources/a/audio");
  expect(screen.queryByText("Create story draft")).toBeNull();
  expect(screen.queryByText("Create viewer invitation")).toBeNull();
  expect(screen.queryByText("Remove answer")).toBeNull();
  expect(api.request.mock.calls.map(c => c[0]).every(p => p === "/auth/options" || p.startsWith("/demo/"))).toBe(true);
  fireEvent.click(screen.getByText("Back to demo museum"));
  await screen.findByRole("heading", { name: "A fictional family museum" });
});

it("fails cleanly on demo start then allows reopening", async () => {
  let failed = false;
  api.request.mockImplementation(async (p: string) => {
    if (p === "/demo/start" && !failed) { failed = true; throw new api.ApiError(503, "Demo unavailable."); }
    return normal(p);
  });
  render(<Demo />);
  await screen.findByText("Demo unavailable.");
  expect(screen.queryByRole("heading", { name: "A fictional family museum" })).toBeNull();
  fireEvent.click(screen.getByText("Reopen fictional demo"));
  await screen.findByRole("heading", { name: "A fictional family museum" });
});

it("removes displayed sources when the guest session expires", async () => {
  render(<Demo />);
  await screen.findByRole("heading", { name: "A fictional family museum" });
  fireEvent.click(screen.getByRole("button", { name: /Explore the lamp/ }));
  await screen.findByText("A fictional lamp was remembered differently.");
  api.request.mockImplementation(async (p: string) => {
    if (p === "/demo/museum") throw new api.ApiError(401, "Demo session ended.");
    return normal(p);
  });
  await act(async () => { document.dispatchEvent(new Event("visibilitychange")); });
  await screen.findByText("Demo session ended.");
  expect(screen.queryByText("A fictional lamp was remembered differently.")).toBeNull();
  expect(document.querySelector("audio")).toBeNull();
});

it("keeps all curator actions hidden even if demo props are accidentally combined with curator", async () => {
  render(<StoryPanel exhibitId="demo-lamp" csrf="" curator demo />);
  await screen.findByText("Scripted demonstration · fictional");
  expect(screen.queryByText("Create updated draft")).toBeNull();
  expect(screen.queryByText("Approve and publish to family")).toBeNull();
  expect(api.request).toHaveBeenCalledWith("/demo/exhibits/demo-lamp/story");
});
