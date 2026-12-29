import React from "react";
import {
  render,
  screen,
  waitFor,
  fireEvent,
  cleanup,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, it, expect, vi } from "vitest";
import Contribute from "../app/contribute/page";
const api = vi.hoisted(() => ({ request: vi.fn() }));
vi.mock("../app/lib/api", () => api);
const base = {
  object_title: "Synthetic lamp",
  context: "Synthetic only",
  object_photo_url: "/photo",
  question: { en: "What do you remember?", ta: "உங்களுக்கு என்ன நினைவிருக்கிறது?" },
  consent_version: "interview-2026-12-v1",
  consent_text: "Test consent",
  language: "en-IN",
  state: "consent_required",
  contribution: null,
};
beforeEach(() => {
  api.request.mockReset();
  api.request.mockImplementation(async (path: string) =>
    path === "/auth/options" ? { csrf_token: "test" } : base,
  );
});
afterEach(cleanup);
it("requires consent before any recording control is available", async () => {
  render(<Contribute />);
  await screen.findByText("Test consent");
  expect(screen.queryByRole("button", { name: "Start recording" })).toBeNull();
  expect(
    (
      screen.getByRole("button", {
        name: "Begin interview",
      }) as HTMLButtonElement
    ).disabled,
  ).toBe(true);
});
it("offers a typed answer when microphone permission is denied", async () => {
  api.request.mockImplementation(async (p: string) =>
    p === "/auth/options"
      ? { csrf_token: "test" }
      : {
          ...base,
          state: "draft",
          contribution: { transcripts: [], jobs: [] },
        },
  );
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: { getUserMedia: vi.fn().mockRejectedValue(new Error("denied")) },
  });
  vi.stubGlobal("MediaRecorder", class {});
  render(<Contribute />);
  fireEvent.click(
    await screen.findByRole("button", { name: "Start recording" }),
  );
  await screen.findByText(/Microphone access was not granted/);
  const text = screen.getByRole("textbox");
  fireEvent.change(text, { target: { value: "A typed memory" } });
  expect(
    (
      screen.getByRole("button", {
        name: "Save answer for review",
      }) as HTMLButtonElement
    ).disabled,
  ).toBe(false);
  vi.unstubAllGlobals();
});
it("keeps the original machine transcript separate and confirms correction before submit", async () => {
  const review = {
    ...base,
    state: "review_ready",
    contribution: {
      transcripts: [
        { id: "original", kind: "machine_original", text: "Original text" },
      ],
      jobs: [],
      audio_url: "/original",
    },
  };
  api.request.mockImplementation(async (p: string) =>
    p === "/auth/options"
      ? { csrf_token: "test" }
      : p === "/interview/transcript"
        ? { id: "corrected" }
        : p === "/interview/submit"
          ? { removal_url: "http://localhost/remove#token=synthetic" }
          : review,
  );
  render(<Contribute />);
  const input = await screen.findByRole("textbox", {
    name: "Your reviewed transcript",
  });
  await waitFor(() =>
    expect((input as HTMLTextAreaElement).value).toBe("Original text"),
  );
  fireEvent.change(input, { target: { value: "Corrected text" } });
  expect((input as HTMLTextAreaElement).value).toBe("Corrected text");
  expect(screen.getByText("Original text", { selector: "p" })).toBeTruthy();
  const submit = screen.getByRole("button", {
    name: "Submit reviewed answer",
  }) as HTMLButtonElement;
  expect(submit.disabled).toBe(true);
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(submit);
  await waitFor(() =>
    expect(api.request).toHaveBeenCalledWith(
      "/interview/submit",
      expect.objectContaining({
        body: { confirmed: true, transcript_id: "corrected" },
      }),
    ),
  );
});
it("retries transcription using the saved recording", async () => {
  api.request.mockImplementation(async (p: string) =>
    p === "/auth/options"
      ? { csrf_token: "test" }
      : {
          ...base,
          state: "transcription_failed",
          contribution: { transcripts: [], jobs: [], audio_url: "/saved" },
        },
  );
  render(<Contribute />);
  fireEvent.click(
    await screen.findByRole("button", { name: "Retry transcription" }),
  );
  await waitFor(() =>
    expect(api.request).toHaveBeenCalledWith(
      "/interview/transcribe/retry",
      expect.anything(),
    ),
  );
  expect(screen.queryByRole("button", { name: "Start recording" })).toBeNull();
});

it("keeps a recording preview when upload fails", async () => {
  const stop = vi.fn();
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: {
      getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [{ stop }] }),
    },
  });
  class Recorder {
    static isTypeSupported() {
      return true;
    }
    state = "inactive";
    mimeType = "audio/webm";
    ondataavailable: any;
    onstop: any;
    onerror: any;
    start() {
      this.state = "recording";
    }
    stop() {
      this.state = "inactive";
      this.ondataavailable({
        data: new Blob(["synthetic audio"], { type: this.mimeType }),
      });
      this.onstop();
    }
  }
  vi.stubGlobal("MediaRecorder", Recorder);
  URL.createObjectURL = vi.fn(() => "blob:synthetic-preview");
  URL.revokeObjectURL = vi.fn();
  api.request.mockImplementation(async (p: string) => {
    if (p === "/interview/contribution")
      throw new Error("Upload interrupted. Please retry.");
    return p === "/auth/options"
      ? { csrf_token: "test" }
      : {
          ...base,
          state: "draft",
          contribution: { transcripts: [], jobs: [] },
        };
  });
  render(<Contribute />);
  fireEvent.click(
    await screen.findByRole("button", { name: "Start recording" }),
  );
  fireEvent.click(
    await screen.findByRole("button", { name: "Stop recording" }),
  );
  await screen.findByText("Preview your recording");
  fireEvent.click(
    screen.getByRole("button", { name: "Save answer for review" }),
  );
  await screen.findByText("Upload interrupted. Please retry.");
  expect(screen.getByText("Preview your recording")).toBeTruthy();
  expect(stop).toHaveBeenCalled();
  cleanup();
  vi.unstubAllGlobals();
});
it("stops a microphone stream granted after cancellation", async () => {
  let grant: any;
  const stop = vi.fn();
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: {
      getUserMedia: () =>
        new Promise((r) => {
          grant = r;
        }),
    },
  });
  vi.stubGlobal("MediaRecorder", class {});
  api.request.mockImplementation(async (p: string) =>
    p === "/auth/options"
      ? { csrf_token: "test" }
      : {
          ...base,
          state: "draft",
          contribution: { transcripts: [], jobs: [] },
        },
  );
  render(<Contribute />);
  fireEvent.click(
    await screen.findByRole("button", { name: "Start recording" }),
  );
  fireEvent.click(
    screen.getByRole("button", { name: "Cancel microphone request" }),
  );
  grant({ getTracks: () => [{ stop }] });
  await waitFor(() => expect(stop).toHaveBeenCalled());
  expect(screen.queryByRole("button", { name: "Stop recording" })).toBeNull();
  vi.unstubAllGlobals();
});

import Remove from "../app/remove/page";
it.each(["constructor", "start"])(
  "releases both tracks on %s failure",
  async (stage) => {
    const tracks = [{ stop: vi.fn() }, { stop: vi.fn() }];
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: { getUserMedia: async () => ({ getTracks: () => tracks }) },
    });
    vi.stubGlobal(
      "MediaRecorder",
      class {
        static isTypeSupported() {
          return true;
        }
        constructor() {
          if (stage === "constructor") throw Error();
        }
        start() {
          throw Error();
        }
      },
    );
    api.request.mockImplementation(async (p: string) =>
      p === "/auth/options"
        ? { csrf_token: "test" }
        : {
            ...base,
            state: "draft",
            contribution: { transcripts: [], jobs: [] },
          },
    );
    try {
      render(<Contribute />);
      fireEvent.click(await screen.findByText("Start recording"));
      await screen.findByText(/Could not start the recorder/);
      tracks.forEach((track) => expect(track.stop).toHaveBeenCalledTimes(1));
      expect(screen.queryByText("Stop recording")).toBeNull();
    } finally {
      vi.unstubAllGlobals();
    }
  },
);
it("shows Tamil consent and review instructions", async () => {
  api.request.mockImplementation(async () => ({ ...base, language: "ta-IN" }));
  render(<Contribute />);
  await screen.findByText(/24 மணி/);
  expect(screen.getByRole("checkbox", { name: /செயலாக்கவும்/ })).toBeTruthy();
  cleanup();
  api.request.mockImplementation(async () => ({
    ...base,
    language: "ta-IN",
    state: "review_ready",
    contribution: {
      transcripts: [{ id: "t", kind: "machine_original", text: "பதில்" }],
      jobs: [],
    },
  }));
  render(<Contribute />);
  await screen.findByText(/நீங்கள் சரிபார்த்த உரை/);
  expect(
    screen.getByRole("checkbox", { name: /பகிர விரும்புகிறேன்/ }),
  ).toBeTruthy();
});
it("reports exhausted cleanup in the contribution language", async () => {
  api.request.mockImplementation(async () => ({
    language: "ta-IN",
    access_removed: true,
    state: "cleanup_failed",
    cleanup_complete: false,
  }));
  render(<Remove />);
  await screen.findByText(/நீக்க உதவி தேவை/);
});
it("offers a typed answer once transcription retries are used up", async () => {
  api.request.mockImplementation(async (p: string) =>
    p === "/auth/options"
      ? { csrf_token: "test" }
      : {
          ...base,
          state: "transcription_failed",
          contribution: {
            transcripts: [],
            jobs: [
              { kind: "transcription", status: "failed", retryable: false },
            ],
            audio_url: "/saved",
          },
        },
  );
  render(<Contribute />);
  fireEvent.change(await screen.findByRole("textbox"), {
    target: { value: "A typed memory" },
  });
  expect(
    screen.queryByRole("button", { name: "Retry transcription" }),
  ).toBeNull();
  fireEvent.click(
    screen.getByRole("button", { name: "Save answer for review" }),
  );
  await waitFor(() =>
    expect(api.request).toHaveBeenCalledWith(
      "/interview/contribution",
      expect.anything(),
    ),
  );
});
