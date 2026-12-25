import React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import EvidencePanel from "../app/components/evidence-panel";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
const sample = {
  id: "synthetic",
  source_label: "Synthetic invitation",
  mime: "application/pdf",
  byte_size: 1024,
  preview_url: null,
  download_url: "/api/v1/assets/synthetic/download",
  review_status: "curator_review",
};
function response(body: unknown, ok = true) {
  return { ok, json: async () => body };
}
function show() {
  return render(<EvidencePanel exhibitId="exhibit" csrf="synthetic-csrf" />);
}

describe("TH-03 optional supporting evidence", () => {
  it("shows saved source labels with download-only PDF access", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response([sample])));
    show();
    expect(
      await screen.findByRole("heading", { name: "Synthetic invitation" }),
    ).toBeTruthy();
    expect(
      screen
        .getByRole("link", { name: "Download PDF for review" })
        .getAttribute("href"),
    ).toBe(sample.download_url);
    expect(document.querySelector("iframe,object,embed")).toBeNull();
  });
  it("preserves file and source label when upload fails, then retries without duplication", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(response([]))
      .mockResolvedValueOnce(
        response(
          {
            message:
              "The attachment could not be saved. The main object is unchanged; please retry.",
          },
          false,
        ),
      )
      .mockResolvedValueOnce(response(sample));
    vi.stubGlobal("fetch", fetcher);
    show();
    await screen.findByText(/No supporting files yet/);
    await userEvent.click(
      screen.getByRole("button", { name: "Add supporting evidence" }),
    );
    fireEvent.change(screen.getByLabelText("Choose supporting file"), {
      target: {
        files: [
          new File(["%PDF-test-fixture"], "synthetic.pdf", {
            type: "application/pdf",
          }),
        ],
      },
    });
    await userEvent.type(
      screen.getByLabelText("Source label"),
      "Synthetic invitation",
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Attach evidence" }),
    );
    expect(await screen.findByRole("alert")).toHaveProperty(
      "textContent",
      "The attachment could not be saved. The main object is unchanged; please retry.",
    );
    expect(screen.getByLabelText("Source label")).toHaveProperty(
      "value",
      "Synthetic invitation",
    );
    expect(screen.getByText(/Selected: synthetic.pdf/)).toBeTruthy();
    await userEvent.click(
      screen.getByRole("button", { name: "Attach evidence" }),
    );
    expect(
      await screen.findByRole("heading", { name: "Synthetic invitation" }),
    ).toBeTruthy();
    expect(fetcher.mock.calls[1][1].headers["Idempotency-Key"]).toBe(
      fetcher.mock.calls[2][1].headers["Idempotency-Key"],
    );
    expect(screen.queryByLabelText("Source label")).toBeNull();
    expect(
      screen.getByText(
        "Supporting evidence saved. Your main object is unchanged.",
      ),
    ).toBeTruthy();
  });
  it("rejects unsupported files and lets the curator cancel", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response([])));
    show();
    await screen.findByText(/No supporting files yet/);
    await userEvent.click(
      screen.getByRole("button", { name: "Add supporting evidence" }),
    );
    fireEvent.change(screen.getByLabelText("Choose supporting file"), {
      target: {
        files: [
          new File(["x"], "unsupported.exe", {
            type: "application/octet-stream",
          }),
        ],
      },
    });
    expect(screen.getByRole("alert")).toHaveProperty(
      "textContent",
      "Choose a JPEG, PNG, WebP image or PDF document.",
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Cancel attachment" }),
    );
    expect(screen.queryByLabelText("Source label")).toBeNull();
  });
  it("recovers a failed evidence-list request", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(
        response({ message: "Temporarily unavailable" }, false),
      )
      .mockResolvedValueOnce(response([sample]));
    vi.stubGlobal("fetch", fetcher);
    show();
    await screen.findByRole("alert");
    await userEvent.click(
      screen.getByRole("button", { name: "Retry loading evidence" }),
    );
    expect(
      await screen.findByRole("heading", { name: "Synthetic invitation" }),
    ).toBeTruthy();
  });
});
