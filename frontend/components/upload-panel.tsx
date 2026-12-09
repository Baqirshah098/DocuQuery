"use client";

import { DragEvent, FormEvent, useEffect, useRef, useState } from "react";
import { authenticatedFetch } from "@/lib/api";
import { Icon } from "./icon";

const ACCEPTED = ".pdf,.docx,.xlsx,.xls,.csv,.png,.jpg,.jpeg,.webp";
const STAGES = ["Uploading", "Reading text", "Indexing", "Ready"];

export function UploadPanel({ token, onUploaded }: { token: string; onUploaded: () => void }) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState(0);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [open]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const file = inputRef.current?.files?.[0];
    if (!file) return;
    const extension = file.name.split(".").pop()?.toLowerCase();
    if (!extension || !["pdf","docx","xlsx","xls","csv","png","jpg","jpeg","webp"].includes(extension)) {
      setError("Choose a PDF, Word, Excel, CSV, or image file.");
      return;
    }
    if (file.size > 25 * 1024 * 1024) {
      setError("This file is larger than 25 MB. Choose a smaller file.");
      return;
    }

    setLoading(true);
    setError("");
    setStage(0);
    const form = new FormData();
    form.set("file", file);
    try {
      setStage(1);
      const response = await authenticatedFetch(token, "/api/documents/upload", { method: "POST", body: form });
      setStage(2);
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        setError(body?.detail || "We could not upload this file.");
      } else {
        setStage(3);
        onUploaded();
        window.setTimeout(() => setOpen(false), 600);
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "We could not upload this file.");
    } finally {
      setLoading(false);
    }
  }

  function drop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    if (event.dataTransfer.files[0] && inputRef.current) {
      const transfer = new DataTransfer();
      transfer.items.add(event.dataTransfer.files[0]);
      inputRef.current.files = transfer.files;
    }
  }

  return (
    <>
      <button onClick={() => setOpen(true)} className="flex min-h-11 items-center gap-2 rounded-xl border border-line bg-elevated px-4 text-base font-semibold shadow-sm hover:border-brand"><Icon name="upload" size={18} />Upload a File</button>
      {open && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-[var(--overlay)] px-4" role="dialog" aria-modal="true" aria-labelledby="upload-title">
          <form onSubmit={submit} className="w-full max-w-lg rounded-2xl border border-line bg-elevated p-6 shadow-comfort">
            <div className="mb-5 flex items-start justify-between"><div><h2 id="upload-title" className="text-xl font-bold">Upload a File</h2><p className="mt-1 text-base text-muted">PDF, Word, Excel, CSV, or image · 25 MB maximum</p></div><button type="button" onClick={() => setOpen(false)} className="min-h-11 min-w-11 rounded-lg text-2xl text-muted hover:bg-elevated" aria-label="Close">×</button></div>
            <label onDragOver={(event) => event.preventDefault()} onDrop={drop} className="block cursor-pointer rounded-2xl border-2 border-dashed border-line p-6 text-center hover:border-brand">
              <div className="mb-3 flex justify-center gap-2 text-xs font-bold"><span className="rounded bg-danger-soft px-2 py-1 text-danger">PDF</span><span className="rounded bg-brand-soft px-2 py-1 text-brand">DOCX</span><span className="rounded bg-success-soft px-2 py-1 text-success">XLSX</span><span className="rounded bg-warning-soft px-2 py-1 text-warning">IMAGE</span></div>
              <span className="text-base font-semibold">Choose a file or drag it here</span>
              <input ref={inputRef} required type="file" accept={ACCEPTED} className="mt-4 block w-full text-base file:mr-3 file:min-h-11 file:rounded-lg file:border-0 file:bg-surface file:px-4 file:text-base" />
            </label>
            {loading && <div className="mt-5" role="status"><div className="mb-2 flex justify-between text-sm"><span>{STAGES[stage]}</span><span>{stage + 1} of 4</span></div><div className="h-2 overflow-hidden rounded-full bg-surface"><div className="h-full bg-brand transition-all" style={{ width: `${(stage + 1) * 25}%` }} /></div></div>}
            {error && <p role="alert" className="mt-4 rounded-lg bg-danger-soft px-4 py-3 text-base text-danger">{error}</p>}
            <div className="mt-6 flex justify-end gap-3"><button type="button" onClick={() => setOpen(false)} className="min-h-11 rounded-lg px-4 text-base font-semibold hover:bg-surface">Cancel</button><button disabled={loading} className="min-h-11 rounded-lg bg-brand px-5 text-base font-semibold text-brand-ink hover:bg-brand-hover disabled:opacity-60">{loading ? "Working…" : "Upload File"}</button></div>
          </form>
        </div>
      )}
    </>
  );
}
