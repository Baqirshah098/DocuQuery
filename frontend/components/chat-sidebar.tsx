import type { ChatSession, DocumentRow } from "@/lib/types";
import { Icon } from "./icon";

export function ChatSidebar({ sessions, activeId, onSelect, documents, activeDocumentId, onDocumentChange }: {
  sessions: ChatSession[];
  activeId: string | null;
  onSelect: (id: string) => void;
  documents: DocumentRow[];
  activeDocumentId: string | null;
  onDocumentChange: (id: string | null) => void;
  onDocumentsChange?: () => void;
}) {
  return (
    <aside className="flex h-full w-56 flex-col border-r border-line bg-surface p-3 text-sm shadow-comfort sm:w-60 sm:text-base">
      <h2 className="mb-3 flex items-center gap-2 text-base font-bold sm:text-lg"><Icon name="document" size={19} />My Documents</h2>
      <button onClick={() => onDocumentChange(null)} className={`mb-2 min-h-11 w-full rounded-xl border px-3 text-left font-semibold ${!activeDocumentId ? "border-brand bg-brand-soft text-brand" : "border-line hover:bg-elevated"}`}>
        {!activeDocumentId ? "✓ " : ""}All My Documents
      </button>
      <nav aria-label="Document list" className="scroll-region max-h-48 space-y-2 overflow-y-auto pr-1">
        {documents.map((document) => {
          const active = activeDocumentId === document.id;
          return (
            <button key={document.id} onClick={() => onDocumentChange(document.id)} className={`min-h-14 w-full rounded-xl border px-3 py-2 text-left ${active ? "border-brand bg-brand-soft shadow-sm" : "border-line hover:bg-elevated"}`}>
              <div className="flex items-center justify-between gap-2"><span className="min-w-0 truncate font-semibold">{active ? "✓ " : ""}{document.title}</span>{active && <span className="shrink-0 rounded-full bg-brand px-2 py-1 text-xs font-bold text-brand-ink">Active</span>}</div>
              <span className="mt-1 block text-sm text-muted">{fileBadge(document)} · {document.status}</span>
            </button>
          );
        })}
        {documents.length === 0 && <p className="rounded-xl bg-elevated px-3 py-5 text-center text-sm text-muted">Upload a file to begin.</p>}
      </nav>

      <h2 className="mb-2 mt-5 flex items-center gap-2 text-base font-bold sm:text-lg"><Icon name="chat" size={19} />Recent Chats</h2>
      <nav aria-label="Chat history" className="scroll-region space-y-1 overflow-y-auto pr-1">
        {sessions.map((session) => (
          <button key={session.id} onClick={() => onSelect(session.id)} className={`min-h-11 w-full truncate rounded-lg px-3 text-left ${activeId === session.id ? "bg-elevated font-bold" : "text-muted hover:bg-elevated"}`}>
            <Icon name="chat" className="mr-2 inline-block h-5 w-5" />
            {session.title || "Untitled conversation"}
          </button>
        ))}
      </nav>
    </aside>
  );
}

function fileBadge(document: DocumentRow) {
  const type = (document.file_type || document.title.split(".").pop() || "FILE").toUpperCase();
  return ["JPG", "JPEG", "PNG", "WEBP"].includes(type) ? "Image" : type;
}
