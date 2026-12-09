import type { DocumentRow } from "@/lib/types";

export function DocumentList({ documents }: { documents: DocumentRow[] }) {
  return (
    <div className="rounded-xl border border-line bg-elevated p-3">
      <p className="mb-3 text-xs font-bold uppercase tracking-wider text-muted">Documents</p>
      <div className="scroll-region max-h-44 space-y-2 overflow-y-auto pr-1">
        {documents.map((document) => (
          <div key={document.id} className="flex items-center gap-3 rounded-lg border border-line px-2 py-2">
            <div className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-danger-soft text-xs font-bold text-danger">{formatBadge(document)}</div>
            <div className="min-w-0"><p className="truncate text-sm font-semibold sm:text-base">{document.title}</p><p className="text-sm capitalize text-muted">{document.status}{document.page_count ? ` · ${document.page_count} ${["xlsx","xls","csv"].includes(document.file_type || "") ? "sheets" : "pages"}` : ""}</p></div>
          </div>
        ))}
        {documents.length === 0 && <p className="py-5 text-center text-base text-muted">No documents uploaded</p>}
      </div>
    </div>
  );
}

function formatBadge(document: DocumentRow) {
  const type = (document.file_type || document.title.split(".").pop() || "FILE").toUpperCase();
  if (["JPG", "JPEG", "PNG", "WEBP"].includes(type)) return "IMG";
  return type;
}
