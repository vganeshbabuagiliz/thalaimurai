"use client";
import { FormEvent, useEffect, useRef, useState } from "react";

export type CapturedExhibit = {
  id: string;
  title: string;
  context: string;
  status: string;
  cover_asset_id: string | null;
};

export default function CaptureForm({
  museumId,
  csrf,
  onSaved,
  onCancel,
}: {
  museumId: string;
  csrf: string;
  onSaved: (item: CapturedExhibit) => void;
  onCancel: () => void;
}) {
  const [photo, setPhoto] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [error, setError] = useState("");
  const [cameraMessage, setCameraMessage] = useState("");
  const [cameraOpen, setCameraOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [cameraPending, setCameraPending] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const alive = useRef(true);
  const cameraRequest = useRef(0);
  const errorPanel = useRef<HTMLParagraphElement>(null);
  const requestKey = useRef("");
  const lastIntent = useRef("");

  function stopCamera() {
    cameraRequest.current += 1;
    setCameraPending(false);
    stream.current?.getTracks().forEach((track) => track.stop());
    stream.current = null;
    setCameraOpen(false);
  }
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      cameraRequest.current += 1;
      stream.current?.getTracks().forEach((track) => track.stop());
    };
  }, []);
  useEffect(() => {
    if (!photo) {
      setPreview("");
      return;
    }
    const url = URL.createObjectURL(photo);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);
  useEffect(() => {
    if (cameraOpen && video.current) {
      video.current.srcObject = stream.current;
      void video.current
        .play()
        .catch(() =>
          setCameraMessage(
            "Tap the video to start the camera, or choose a photo instead.",
          ),
        );
    }
  }, [cameraOpen]);
  useEffect(() => {
    if (error) errorPanel.current?.focus();
  }, [error]);

  function choose(file?: File) {
    if (!file) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setError("Choose a JPEG, PNG or WebP photograph.");
      return;
    }
    if (!file.size || file.size > 10 * 1024 * 1024) {
      setError("Choose a photograph up to 10 MB.");
      return;
    }
    stopCamera();
    requestKey.current = "";
    setPhoto(file);
    setError("");
  }
  async function openCamera() {
    const request = ++cameraRequest.current;
    setCameraMessage("");
    setCameraPending(true);
    try {
      if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia)
        throw new Error("unavailable");
      const device = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" } },
        audio: false,
      });
      if (!alive.current || request !== cameraRequest.current) {
        device.getTracks().forEach((track) => track.stop());
        return;
      }
      stream.current = device;
      setCameraOpen(true);
    } catch (e) {
      if (!alive.current || request !== cameraRequest.current) return;
      const denied =
        e instanceof DOMException &&
        (e.name === "NotAllowedError" || e.name === "PermissionDeniedError");
      setCameraMessage(
        denied
          ? "Camera access was not allowed. Choose a photo instead, or enable camera access in your browser settings and try again."
          : "The camera is unavailable here. Choose an existing photo instead. Camera access needs HTTPS or localhost.",
      );
    } finally {
      if (alive.current && request === cameraRequest.current)
        setCameraPending(false);
    }
  }
  function takePhoto() {
    const element = video.current;
    if (!element?.videoWidth) {
      setCameraMessage("The camera is still opening. Try again in a moment.");
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = element.videoWidth;
    canvas.height = element.videoHeight;
    canvas.getContext("2d")?.drawImage(element, 0, 0);
    canvas.toBlob(
      (blob) => {
        if (blob && alive.current) {
          choose(new File([blob], "object-photo.jpg", { type: "image/jpeg" }));
          stopCamera();
        }
      },
      "image/jpeg",
      0.92,
    );
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    if (!photo) {
      setError("Choose or take an object photograph before saving.");
      return;
    }
    const form = new FormData(event.currentTarget);
    form.set("image", photo);
    form.set(
      "identity_confirmed",
      form.get("confirmed") === "on" ? "true" : "false",
    );
    form.delete("confirmed");
    const intent = JSON.stringify([
      form.get("title"),
      form.get("context"),
      photo.name,
      photo.size,
      photo.lastModified,
    ]);
    if (!requestKey.current || intent !== lastIntent.current) {
      requestKey.current = crypto.randomUUID();
      lastIntent.current = intent;
    }
    setBusy(true);
    setError("");
    try {
      const response = await fetch(
        `/api/v1/museums/${museumId}/exhibits/capture`,
        {
          method: "POST",
          credentials: "same-origin",
          cache: "no-store",
          headers: {
            "X-CSRF-Token": csrf,
            "Idempotency-Key": requestKey.current,
          },
          body: form,
        },
      );
      const result = await response.json();
      if (!response.ok)
        throw new Error(
          result.message || "The object could not be saved. Please try again.",
        );
      stopCamera();
      onSaved(result);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "The object could not be saved. Please try again.",
      );
    } finally {
      if (alive.current) setBusy(false);
    }
  }
  return (
    <form className="panel form" onSubmit={submit} aria-busy={busy}>
      <p className="eyebrow">NEW EXHIBIT</p>
      <h2>What does your family remember?</h2>
      <p>
        Start with a photograph. Add only details you can confirm; leave
        uncertain memories as questions.
      </p>
      {error && (
        <p ref={errorPanel} tabIndex={-1} className="error" role="alert">
          {error}
        </p>
      )}
      <fieldset disabled={busy}>
        <legend className="sr-only">Object details</legend>
        <div className="photo-actions">
          <button
            type="button"
            className="quiet"
            disabled={cameraPending || cameraOpen}
            onClick={() => void openCamera()}
          >
            {cameraPending ? "Requesting camera access…" : "Use camera"}
          </button>
          <label className="file-button">
            Choose a photo
            <input
              aria-label="Choose an object photo"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => choose(e.target.files?.[0])}
            />
          </label>
        </div>
        {cameraPending && (
          <div className="notice" role="status">
            <p>
              Your browser is asking for camera access. You can choose a saved
              photo instead.
            </p>
            <button
              type="button"
              className="quiet"
              onClick={() => {
                stopCamera();
                setCameraMessage(
                  "Camera request cancelled. You can choose a photo or try the camera again.",
                );
              }}
            >
              Cancel camera request
            </button>
          </div>
        )}
        <p className="muted">
          JPEG, PNG or WebP · up to 10 MB. You can use a saved photo if camera
          access is unavailable.
        </p>
        {cameraMessage && (
          <p className="notice" role="status">
            {cameraMessage}
          </p>
        )}
        {cameraOpen && (
          <div className="camera">
            <video
              ref={video}
              playsInline
              muted
              autoPlay
              aria-label="Live camera preview"
            />
            <div className="actions">
              <button type="button" onClick={takePhoto}>
                Take photograph
              </button>
              <button type="button" className="quiet" onClick={stopCamera}>
                Close camera
              </button>
            </div>
          </div>
        )}
        {preview && (
          <figure className="photo-preview">
            <img
              src={preview}
              alt="Selected object photograph preview"
              onError={() => {
                setPhoto(null);
                setError(
                  "This photograph could not be displayed. Choose another image.",
                );
              }}
            />
            <figcaption>Preview · replace using “Choose a photo”</figcaption>
          </figure>
        )}
        <label>
          Object name
          <input
            name="title"
            required
            maxLength={160}
            placeholder="A brass lamp, an old photograph…"
          />
        </label>
        <label>
          What you already know <span className="muted">(optional)</span>
          <textarea
            name="context"
            maxLength={5000}
            rows={5}
            placeholder="Include only confirmed details. It's okay to leave questions unanswered."
          />
        </label>
        <label className="check">
          <input type="checkbox" name="confirmed" required />I confirm this
          object description. Uncertain details are marked as uncertain.
        </label>
        <div className="actions">
          <button disabled={busy}>
            {busy ? "Saving photograph and object…" : "Save object"}
          </button>
          <button
            type="button"
            className="quiet"
            onClick={() => {
              stopCamera();
              onCancel();
            }}
          >
            Cancel
          </button>
        </div>
      </fieldset>
      <p role="status" aria-live="polite">
        {busy
          ? "Saving your original privately and creating a display preview. Please keep this page open."
          : ""}
      </p>
    </form>
  );
}
