import React from "react";
import { render, screen, fireEvent, cleanup, waitFor } from "@testing-library/react";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import GraphPanel from "../app/components/graph-panel";
import AccessPanel from "../app/components/access-panel";
import RemovalPanel from "../app/components/removal-panel";
import Join from "../app/join/page";
const api = vi.hoisted(() => ({ request: vi.fn(), ApiError: class extends Error { constructor(public status: number, message: string) { super(message); } } }));
vi.mock("../app/lib/api", () => api);
beforeEach(() => { api.request.mockReset(); history.replaceState(null, "", "/"); });
afterEach(cleanup);
const graph = { engine: "apache-age", story_id: "s", relations: [{ id: "c", subject: "Lamp", predicate: "bought in", value: "1978", status: "conflicted", sources: [{ label: "Fictional aunt", excerpt: "I remember 1978.", audio_url: "/private-audio" }] }] };

it("selects a native relation by keyboard and shows unresolved source evidence", async () => {
  api.request.mockResolvedValue(graph);
  render(<GraphPanel exhibitId="e" revision="1" />);
  const node = await screen.findByRole("button", { name: "Lamp, bought in, 1978, unresolved" });
  fireEvent.keyDown(node, { key: "Enter" });
  expect(await screen.findByText("I remember 1978.")).toBeTruthy();
  expect(screen.getByText(/neither account/)).toBeTruthy();
  expect(screen.getByRole("button", { name: /Lamp: bought in/ }).getAttribute("aria-pressed")).toBe("true");
  expect(screen.getByLabelText("Selected connection evidence").querySelector("audio")?.getAttribute("src")).toBe("/private-audio");
});

it("clears the old graph on a new revision and offers retry on failure", async () => {
  api.request.mockResolvedValueOnce(graph).mockRejectedValueOnce(new Error("Evidence changed.")).mockResolvedValue(graph);
  const view = render(<GraphPanel exhibitId="e" revision="1" />);
  await screen.findByRole("button", { name: /Lamp, bought/ });
  view.rerender(<GraphPanel exhibitId="e" revision="2" />);
  await screen.findByText("Evidence changed.");
  expect(screen.queryByRole("button", { name: /Lamp, bought/ })).toBeNull();
  fireEvent.click(screen.getByText("Retry evidence graph"));
  await screen.findByRole("button", { name: /Lamp, bought/ });
});

it("creates a viewer capability separately from the stable QR and revokes a membership", async () => {
  api.request.mockImplementation(async (p: string, o?: { method?: string; body?: unknown }) => {
    if (p.endsWith("/qr")) return { url: "http://localhost/?museum=m&exhibit=e", image_url: "/qr.png" };
    if (p.endsWith("/viewer-invitations")) return o?.body ? { url: "http://localhost/join#token=synthetic" } : [];
    if (p.endsWith("/viewers")) return [{ id: "v", display_name: "Fictional viewer", status: "active" }];
    return { revoked: true };
  });
  render(<AccessPanel museumId="m" exhibitId="e" csrf="t" />);
  await screen.findByText(/Fictional viewer/);
  fireEvent.click(screen.getByText("Create viewer invitation"));
  await screen.findByDisplayValue(/join#token/);
  await waitFor(() => expect((screen.getByText("Show exhibit QR") as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByText("Show exhibit QR"));
  expect(await screen.findByDisplayValue("http://localhost/?museum=m&exhibit=e")).toBeTruthy();
  expect(screen.getByAltText("QR code opening this private exhibit").getAttribute("src")).toBe("/qr.png");
  await waitFor(() => expect((screen.getByText("Revoke viewer access") as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByText("Revoke viewer access"));
  await waitFor(() => expect(api.request).toHaveBeenCalledWith("/museums/m/viewers/v", { method: "DELETE", csrf: "t" }));
});

it("requires removal confirmation and retains the action for retry", async () => {
  api.request.mockRejectedValueOnce(new Error("Try again.")).mockResolvedValue({ access_removed: true });
  const done = vi.fn(); render(<RemovalPanel answerId="c" csrf="t" onRemoved={done} />);
  fireEvent.click(screen.getByText("Remove answer")); expect(api.request).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Confirm remove answer"));
  await screen.findByText("Try again."); expect(done).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Confirm remove answer"));
  await waitFor(() => expect(done).toHaveBeenCalledOnce());
});

it("removes viewer token from address bar before exchange and shows no museum metadata", async () => {
  history.replaceState(null, "", "/join#token=synthetic-viewer-token");
  api.request.mockImplementation(async (p: string) => {
    if (p === "/auth/options") return { csrf_token: "t", development_login: true, oidc_login: false };
    if (p === "/me") throw new api.ApiError(401, "Sign in");
    if (p.endsWith("/exchange")) expect(location.hash).toBe("");
    return { ready: true };
  });
  render(<Join />);
  await screen.findByText("Sign in for development");
  expect(api.request).toHaveBeenCalledWith("/viewer-invitations/exchange", { csrf: "t", body: { token: "synthetic-viewer-token" } });
  expect(screen.queryByText("Fictional museum")).toBeNull();
  expect(screen.queryByText("Accept and open museum")).toBeNull();
});

it("shows expired enrollment without a sign-in or accept action", async () => {
  api.request.mockImplementation(async (p: string) => {
    if (p === "/auth/options") return { csrf_token: "t", development_login: true };
    throw new Error("Viewer invitation expired.");
  });
  render(<Join />);
  await screen.findByText("Viewer invitation expired.");
  expect(screen.queryByText("Accept and open museum")).toBeNull();
  expect(screen.queryByText("Sign in for development")).toBeNull();
});

it("retries viewer exchange after a network failure with the fragment already cleared", async () => {
  history.replaceState(null, "", "/join#token=synthetic-viewer-token");
  let exchanges = 0;
  api.request.mockImplementation(async (p: string) => {
    if (p === "/auth/options") return { csrf_token: "t", development_login: true };
    if (p === "/me") throw new api.ApiError(401, "Sign in");
    if (p.endsWith("/exchange") && exchanges++ === 0) throw new Error("Connection interrupted.");
    return { ready: true };
  });
  render(<Join />);
  await screen.findByText("Connection interrupted.");
  expect(location.hash).toBe("");
  fireEvent.click(screen.getByText("Try again"));
  await screen.findByText("Sign in for development");
  expect(exchanges).toBe(2);
});
