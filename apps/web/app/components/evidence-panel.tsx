"use client";
import { FormEvent, useEffect, useRef, useState } from "react";

type Evidence = {
  id: string;
  source_label: string;
  mime: string;
  byte_size: number;
  preview_url: string | null;
  download_url: string;
  review_status: string;
};

export default function EvidencePanel({
  exhibitId,
  csrf,
}: {
  exhibitId: string;
  csrf: string;
}) {
  const [items, setItems] = useState<Evidence[]>([]);
  const [loading, setLoading] = useState(true);
  const [listError, setListError] = useState("");
  const [adding, setAdding] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  const requestKey = useRef("");
  const lastIntent = useRef("");
  const errorPanel = useRef<HTMLParagraphElement>(null);
  const alive = useRef(true);
  const opener = useRef<HTMLButtonElement>(null);
  const restoreFocus = useRef(false);
  useEffect(() => {
    if (restoreFocus.current && !adding && !busy) {
      restoreFocus.current = false;
      opener.current?.focus();
    }
  }, [adding, busy]);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => {
    let ignore = false;
    setLoading(true);
    setListError("");
    fetch(`/api/v1/exhibits/${exhibitId}/evidence`, {
      credentials: "same-origin",
      cache: "no-store",
    })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok)
          throw new Error(
            data.message || "Supporting evidence could not be loaded.",
          );
        return data;
      })
      .then((data) => {
        if (!ignore) setItems(data);
      })
      .catch((e) => {
        if (!ignore)
          setListError(
            e instanceof Error
              ? e.message
              : "Supporting evidence could not be loaded.",
          );
      })
      .finally(() => {
        if (!ignore) setLoading(false);
      });
    return () => {
      ignore = true;
    };
  }, [exhibitId, reload]);
  useEffect(() => {
    if (!file || file.type === "application/pdf") {
      setPreview("");
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  useEffect(() => {
    if (error) errorPanel.current?.focus();
  }, [error]);

  function choose(value?: File) {
    if (!value) return;
    if (
      !["image/jpeg", "image/png", "image/webp", "application/pdf"].includes(
        value.type,
      )
    ) {
      setFile(null);
      setError("Choose a JPEG, PNG, WebP image or PDF document.");
      return;
    }
    const maximum = value.type === "application/pdf" ? 15 : 10;
    if (!value.size || value.size > maximum * 1024 * 1024) {
      setFile(null);
      setError(
        `Choose ${value.type === "application/pdf" ? "a PDF up to 15 MB" : "an image up to 10 MB"}.`,
      );
      return;
    }
    setFile(value);
    setError("");
    setStatus("");
    requestKey.current = "";
  }
  function closeForm() {
    restoreFocus.current = true;
    setAdding(false);
    setFile(null);
    setError("");
    requestKey.current = "";
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    if (!file) {
      setError("Choose a supporting file before attaching it.");
      return;
    }
    const form = new FormData(event.currentTarget);
    const source = String(form.get("source_label") || "").trim();
    if (!source) {
      setError(
        "Enter a source label so your family knows where this came from.",
      );
      return;
    }
    form.set("source_label", source);
    form.set("file", file);
    const intent = JSON.stringify([
      source,
      file.name,
      file.type,
      file.size,
      file.lastModified,
    ]);
    if (!requestKey.current || lastIntent.current !== intent) {
      requestKey.current = crypto.randomUUID();
      lastIntent.current = intent;
    }
    setBusy(true);
    setError("");
    setStatus("");
    try {
      const response = await fetch(`/api/v1/exhibits/${exhibitId}/evidence`, {
        method: "POST",
        cache: "no-store",
        credentials: "same-origin",
        headers: {
          "X-CSRF-Token": csrf,
          "Idempotency-Key": requestKey.current,
        },
        body: form,
      });
      const result = await response.json();
      if (!response.ok)
        throw new Error(
          result.message ||
            "The attachment could not be saved. Your object is unchanged; please retry.",
        );
      if (!alive.current) return;
      setItems((current) =>
        current.some((item) => item.id === result.id)
          ? current
          : [...current, result],
      );
      closeForm();
      setStatus("Supporting evidence saved. Your main object is unchanged.");
    } catch (e) {
      if (alive.current)
        setError(
          e instanceof Error
            ? e.message
            : "The attachment could not be saved. Your object is unchanged; please retry.",
        );
    } finally {
      if (alive.current) setBusy(false);
    }
  }

  return (
    <section className="evidence-section" aria-labelledby="evidence-heading">
      <div className="evidence-heading">
        <div>
          <h2 id="evidence-heading">Supporting evidence</h2>
          <p className="muted">
            Optional photographs and documents, with a note about where they
            came from. These sources are private to your curator workspace until
            reviewed for a story.
          </p>
        </div>
        <button
          ref={opener}
          className="quiet"
          type="button"
          disabled={busy}
          onClick={() => {
            setAdding(true);
            setStatus("");
          }}
        >
          Add supporting evidence
        </button>
      </div>
      {loading && <p role="status">Loading supporting evidence…</p>}
      {listError && (
        <div className="error" role="alert">
          {listError}
          <button
            className="quiet"
            type="button"
            onClick={() => setReload(reload + 1)}
          >
            Retry loading evidence
          </button>
        </div>
      )}
      {!loading && !listError && items.length === 0 && (
        <p className="muted">
          No supporting files yet. You can add one now or continue with the
          object on its own.
        </p>
      )}
      <p role="status" aria-live="polite">
        {status}
      </p>
      {adding && (
        <form className="evidence-form" onSubmit={submit} aria-busy={busy}>
          <h3>Add a source</h3>
          <p>
            Images up to 10 MB; static, unencrypted PDFs up to 15 MB and 200
            pages. PDFs are downloaded for your review.
          </p>
          {error && (
            <p className="error" ref={errorPanel} tabIndex={-1} role="alert">
              {error}
            </p>
          )}
          <fieldset disabled={busy}>
            <legend className="sr-only">Supporting file details</legend>
            <label className="file-button">
              Choose supporting file
              <input
                aria-label="Choose supporting file"
                type="file"
                accept="image/jpeg,image/png,image/webp,application/pdf"
                onChange={(e) => choose(e.target.files?.[0])}
              />
            </label>
            {file && (
              <p className="selected-file">
                Selected: {file.name} ·{" "}
                {Math.max(1, Math.ceil(file.size / 1024))} KB
              </p>
            )}
            {preview && (
              <img
                className="evidence-local-preview"
                src={preview}
                alt="Selected supporting image preview"
                onError={() => {
                  setFile(null);
                  setError(
                    "This image could not be displayed. Choose another file.",
                  );
                }}
              />
            )}
            <label className="source-label">
              Source label
              <input
                name="source_label"
                required
                maxLength={160}
                placeholder="For example: invitation kept in the family album"
                autoFocus
              />
            </label>
            <p className="muted">
              Describe the source, not an unconfirmed historical conclusion.
            </p>
            <div className="actions">
              <button disabled={busy}>
                {busy ? "Attaching…" : "Attach evidence"}
              </button>
              <button type="button" className="quiet" onClick={closeForm}>
                Cancel attachment
              </button>
            </div>
          </fieldset>
          <p role="status" aria-live="polite">
            {busy
              ? "Saving this supporting file privately. Your main photograph and object details are unchanged."
              : ""}
          </p>
        </form>
      )}
      {items.length > 0 && (
        <ul className="evidence-list">
          {items.map((item) => (
            <li key={item.id}>
              {item.preview_url ? (
                <img
                  className="evidence-thumbnail"
                  src={item.preview_url}
                  alt={`Supporting image: ${item.source_label}`}
                  loading="lazy"
                />
              ) : (
                <div className="document-mark" aria-hidden="true">
                  PDF
                </div>
              )}
              <div>
                <p className="badge">
                  {item.mime === "application/pdf" ? "PDF" : "Image"} · Curator
                  review
                </p>
                <h3>{item.source_label}</h3>
                <p className="muted">
                  {Math.max(1, Math.ceil(item.byte_size / 1024))} KB · Original
                  retained
                </p>
                <a className="button quiet" href={item.download_url} download>
                  {item.mime === "application/pdf"
                    ? "Download PDF for review"
                    : "Download original image"}
                </a>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
