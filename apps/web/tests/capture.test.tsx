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
import CaptureForm from "../app/components/capture-form";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
function form() {
  return render(
    <CaptureForm
      museumId="synthetic"
      csrf="csrf-test"
      onSaved={vi.fn()}
      onCancel={vi.fn()}
    />,
  );
}

describe("camera and upload recovery", () => {
  it("explains denied camera access and retains file upload", async () => {
    vi.stubGlobal("isSecureContext", true);
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: {
        getUserMedia: vi
          .fn()
          .mockRejectedValue(new DOMException("denied", "NotAllowedError")),
      },
    });
    form();
    await userEvent.click(screen.getByRole("button", { name: "Use camera" }));
    expect(
      await screen.findByText(/Camera access was not allowed/),
    ).toBeTruthy();
    expect(screen.getByLabelText("Choose an object photo")).toBeTruthy();
  });

  it("cancels an unanswered permission request and stops any late stream", async () => {
    vi.stubGlobal("isSecureContext", true);
    let resolve!: (stream: unknown) => void;
    const pending = new Promise((r) => {
      resolve = r;
    });
    const stop = vi.fn();
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: { getUserMedia: vi.fn().mockReturnValue(pending) },
    });
    form();
    await userEvent.click(screen.getByRole("button", { name: "Use camera" }));
    await userEvent.click(
      screen.getByRole("button", { name: "Cancel camera request" }),
    );
    expect(screen.getByText(/Camera request cancelled/)).toBeTruthy();
    resolve({ getTracks: () => [{ stop }] });
    await waitFor(() => expect(stop).toHaveBeenCalledOnce());
    expect(screen.queryByLabelText("Live camera preview")).toBeNull();
  });

  it("preserves object text after missing-photo validation", async () => {
    form();
    await userEvent.type(
      screen.getByLabelText("Object name"),
      "Synthetic object",
    );
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "Save object" }));
    expect(await screen.findByRole("alert")).toHaveProperty(
      "textContent",
      "Choose or take an object photograph before saving.",
    );
    expect(screen.getByLabelText("Object name")).toHaveProperty(
      "value",
      "Synthetic object",
    );
  });

  it("keeps the selected photo and text on a server failure and retries with the same key", async () => {
    vi.stubGlobal(
      "URL",
      class extends URL {
        static createObjectURL() {
          return "blob:synthetic";
        }
        static revokeObjectURL() {}
      },
    );
    const fetcher = vi
      .fn()
      .mockResolvedValue({
        ok: false,
        json: async () => ({ message: "Storage temporarily unavailable" }),
      });
    vi.stubGlobal("fetch", fetcher);
    form();
    const photo = new File([new Uint8Array([1, 2, 3])], "synthetic.png", {
      type: "image/png",
    });
    fireEvent.change(screen.getByLabelText("Choose an object photo"), {
      target: { files: [photo] },
    });
    await userEvent.type(
      screen.getByLabelText("Object name"),
      "Synthetic object",
    );
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "Save object" }));
    expect(await screen.findByRole("alert")).toHaveProperty(
      "textContent",
      "Storage temporarily unavailable",
    );
    expect(
      screen.getByAltText("Selected object photograph preview"),
    ).toBeTruthy();
    expect(screen.getByLabelText("Object name")).toHaveProperty(
      "value",
      "Synthetic object",
    );
    await userEvent.click(screen.getByRole("button", { name: "Save object" }));
    await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
    expect(fetcher.mock.calls[0][1].headers["Idempotency-Key"]).toBe(
      fetcher.mock.calls[1][1].headers["Idempotency-Key"],
    );
  });

  it("rejects unsupported image selection before upload", () => {
    form();
    fireEvent.change(screen.getByLabelText("Choose an object photo"), {
      target: {
        files: [
          new File(["<svg/>"], "unsupported.svg", { type: "image/svg+xml" }),
        ],
      },
    });
    expect(screen.getByRole("alert")).toHaveProperty(
      "textContent",
      "Choose a JPEG, PNG or WebP photograph.",
    );
  });
});
