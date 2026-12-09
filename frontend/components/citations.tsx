import { useEffect, useState } from "react";
import type { Citation } from "@/lib/types";

export function CitationList({ citations }: { citations: Citation[] }) {
  const [selected, setSelected] = useState<Citation | null>(null);

  useEffect(() => {
    if (!selected) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setSelected(null);
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [selected]);

  if (!citations.length) return null;
  return (
    <>
      <div className="mt-3 flex flex-wrap gap-2">
        {citations.map((citation, index) => {
          const lower = citation.document_title.toLowerCase();
          const location =
            lower.endsWith(".xlsx") || lower.endsWith(".xls") || lower.endsWith(".csv")
              ? "Sheet"
              : "Page";
          return (
            <button
              key={`${citation.document_id}-${citation.page_number}-${index}`}
              onClick={() => setSelected(citation)}
              className="min-h-11 rounded-full border border-line bg-brand-soft px-3 py-2 text-sm font-bold text-brand hover:border-brand"
            >
              Source: {citation.document_title} — {location} {citation.page_number}
            </button>
          );
        })}
      </div>
      {selected && (
        <div
          className="fixed inset-0 z-[70] grid place-items-center bg-[var(--overlay)] px-4"
          onClick={() => setSelected(null)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="source-title"
            onClick={(event) => event.stopPropagation()}
            className="w-full max-w-lg rounded-2xl border border-line bg-elevated p-6 shadow-comfort"
          >
            <div className="mb-4 flex items-start justify-between gap-4">
              <div>
                <p className="text-sm font-bold uppercase tracking-wider text-muted">
                  View Source Page
                </p>
                <h3 id="source-title" className="mt-1 text-lg font-bold">
                  {selected.document_title}
                </h3>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="min-h-11 min-w-11 rounded-lg text-2xl text-muted hover:bg-surface"
                aria-label="Close source"
              >
                ×
              </button>
            </div>
            <p className="text-base font-bold text-brand">
              Page or sheet {selected.page_number}
            </p>
            <blockquote className="reading-copy mt-3 border-l-4 border-brand pl-4 text-base leading-7 text-muted">
              “{selected.quote}”
            </blockquote>
          </div>
        </div>
      )}
    </>
  );
}
