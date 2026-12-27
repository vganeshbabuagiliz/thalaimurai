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
  expect(screen.getByText("for festivals")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull();
});
