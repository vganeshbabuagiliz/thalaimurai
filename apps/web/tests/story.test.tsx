import React from "react";
import {
  render,
  screen,
  waitFor,
  fireEvent,
  cleanup,
} from "@testing-library/react";
import { afterEach, beforeEach, it, expect, vi } from "vitest";
import StoryPanel from "../app/components/story-panel";
const api = vi.hoisted(() => ({ request: vi.fn() }));
vi.mock("../app/lib/api", () => api);
vi.mock("../app/components/graph-panel", () => ({ default: () => null }));
export const story = {
  id: "s1",
  status: "draft",
  revision: 1,
  stale: false,
  quest: null,
  blocks: [{ id: "b1", text: "A memory.", claim_ids: ["c1"], locked: false }],
  claims: [
    {
      id: "c1",
      subject: "lamp",
      predicate: "used for",
      value: "festivals",
      status: "reported",
      conflict_group: null,
      sources: [{ label: "Auntie", excerpt: "for festivals", audio_url: null }],
    },
  ],
};
beforeEach(() => {
  api.request.mockReset();
});
afterEach(cleanup);
it("publishes only when the curator approves the draft", async () => {
  api.request.mockImplementation(async (p: string) =>
    p.endsWith("/approve") ? { ...story, status: "approved" } : { story },
  );
  render(<StoryPanel exhibitId="e" csrf="t" curator />);
  fireEvent.click(await screen.findByText("Approve and publish to family"));
  await waitFor(() =>
    expect(api.request).toHaveBeenCalledWith("/stories/s1/approve", {
      csrf: "t",
      body: { revision: 1 },
    }),
  );
  expect(await screen.findByText("Approved")).toBeTruthy();
});
it("gives viewers the story and sources without curator controls", async () => {
  api.request.mockResolvedValue({ story: { ...story, status: "approved" } });
  render(<StoryPanel exhibitId="e" csrf="t" curator={false} />);
  await screen.findByText("A memory.");
  expect(screen.getAllByText("for festivals").length).toBeGreaterThan(0);
  expect(screen.queryByRole("button")).toBeNull();
});
it("shows both conflicting accounts as unresolved", async () => {
  const account = (id: string, value: string) => ({
    ...story.claims[0],
    id,
    value,
    status: "conflicted",
    conflict_group: "year",
    sources: [{ label: id, excerpt: value, audio_url: null }],
  });
  api.request.mockResolvedValue({
    story: {
      ...story,
      blocks: [],
      claims: [account("a", "1978"), account("b", "1982")],
    },
  });
  render(<StoryPanel exhibitId="e" csrf="t" curator />);
  await screen.findByText(/Unresolved:/);
  expect(screen.getByRole("heading", { name: "1978" })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "1982" })).toBeTruthy();
});
it("lets the curator choose who to ask the next question", async () => {
  const quest = { en: "Who owned it?", ta: "யார்?", rationale: "Unknown", person: "" };
  api.request.mockImplementation(async (path: string) =>
    path.endsWith("/invitations")
      ? { url: "http://localhost/contribute#token=synthetic" }
      : { story: { ...story, quest } },
  );
  render(<StoryPanel exhibitId="e" csrf="t" curator />);
  const create = (await screen.findByText(
    "Create private invitation",
  )) as HTMLButtonElement;
  expect(create.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("Who will you ask?"), {
    target: { value: "Aunt" },
  });
  fireEvent.click(create);
  expect(await screen.findByDisplayValue(/token=synthetic/)).toBeTruthy();
});
