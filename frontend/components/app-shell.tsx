"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { createClient } from "@/lib/supabase-client";
import { askQuestion, getMessages, getSessions } from "@/lib/api";
import type { ChatMessage, ChatSession, DocumentRow, UsageRow } from "@/lib/types";
import { ChatSidebar } from "./chat-sidebar";
import { ChatThread } from "./chat-thread";
import { DocumentList } from "./document-list";
import { UploadPanel } from "./upload-panel";
import { UsageCard } from "./usage-card";
import { Icon } from "./icon";

export function AppShell() {
  const supabase = createClient();
  const [token, setToken] = useState("");
  const [email, setEmail] = useState("");
  const [documents, setDocuments] = useState<DocumentRow[]>([]);
  const [usage, setUsage] = useState<UsageRow | null>(null);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [activeDocumentId, setActiveDocumentId] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(true);
  const [rightPanelOpen, setRightPanelOpen] = useState(false);
  const [toast, setToast] = useState("");

  const activeDocument = documents.find((document) => document.id === activeDocumentId) || null;

  const loadWorkspace = useCallback(async (accessToken: string, userId: string) => {
    const [documentResult, usageResult, sessionData] = await Promise.all([
      supabase.from("documents").select("id,title,status,page_count,file_type,mime_type,created_at").eq("user_id", userId).order("created_at", { ascending: false }),
      supabase.from("usage_limits").select("daily_questions_used,monthly_uploads_used,reset_date").eq("user_id", userId).maybeSingle(),
      getSessions(accessToken).catch(() => []),
    ]);
    setDocuments((documentResult.data as DocumentRow[]) || []);
    setUsage((usageResult.data as UsageRow) || null);
    setSessions(sessionData);
  }, [supabase]);

  useEffect(() => {
    let mounted = true;
    supabase.auth.getSession().then(({ data }) => {
      if (!mounted) return;
      if (!data.session) {
        window.location.href = "/login";
        return;
      }
      setToken(data.session.access_token);
      setEmail(data.session.user.email || "");
      void loadWorkspace(data.session.access_token, data.session.user.id);
    });

    const { data: authListener } = supabase.auth.onAuthStateChange((_event, session) => {
      if (!mounted) return;
      if (!session) {
        setToken("");
        window.location.href = "/login";
        return;
      }
      setToken(session.access_token);
      setEmail(session.user.email || "");
    });

    return () => {
      mounted = false;
      authListener.subscription.unsubscribe();
    };
  }, [loadWorkspace, supabase]);

  async function selectSession(id: string) {
    setActiveSessionId(id);
    try { setMessages(await getMessages(token, id)); } catch { setMessages([]); }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!question.trim() || loading) return;
    const content = question.trim();
    setQuestion("");
    setLoading(true);
    try {
      const response = await askQuestion(token, content, activeDocumentId, activeSessionId);
      setActiveSessionId(response.session_id);
      setMessages(await getMessages(token, response.session_id));
      setSessions(await getSessions(token));
      const { data: { session } } = await supabase.auth.getSession();
      if (session) await loadWorkspace(session.access_token, session.user.id);
    } catch (error) {
      setToast(error instanceof Error ? error.message : "Could not answer your question");
    } finally { setLoading(false); }
  }

  async function signOut() {
    await supabase.auth.signOut();
    window.location.href = "/login";
  }

  function newChat() {
    setActiveSessionId(null);
    setMessages([]);
  }

  async function refreshWorkspace() {
    setToast("File uploaded. Reading and indexing your text…");
    const { data: { session } } = await supabase.auth.getSession();
    if (session) await loadWorkspace(session.access_token, session.user.id);
  }

  const scopeLabel = activeDocument ? `Asking: ${activeDocument.title}` : `Asking: All ${documents.length} documents`;

  useEffect(() => {
    if (!drawerOpen && !rightPanelOpen) return;
    function closePanels(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setDrawerOpen(false);
        setRightPanelOpen(false);
      }
    }
    window.addEventListener("keydown", closePanels);
    return () => window.removeEventListener("keydown", closePanels);
  }, [drawerOpen, rightPanelOpen]);

  useEffect(() => {
    if (!toast) return;
    const timeout = window.setTimeout(() => setToast(""), 4000);
    return () => window.clearTimeout(timeout);
  }, [toast]);

  return (
    <main className="flex h-[100dvh] overflow-hidden text-[15px]">
      <div className={`${drawerOpen ? "block" : "hidden"} fixed inset-y-0 left-0 z-40 w-56 shrink-0 overflow-hidden sm:w-60 lg:relative lg:inset-auto lg:left-auto lg:z-auto lg:h-full lg:w-60`}>
        <ChatSidebar sessions={sessions} activeId={activeSessionId} onSelect={selectSession} documents={documents} activeDocumentId={activeDocumentId} onDocumentChange={(id) => { setActiveDocumentId(id); }} onDocumentsChange={refreshWorkspace} />
      </div>
      {drawerOpen && <button aria-label="Close navigation" onClick={() => setDrawerOpen(false)} className="fixed inset-0 z-30 bg-[var(--overlay)] lg:hidden" />}

      <section className="flex min-w-0 flex-1 flex-col bg-canvas">
        <header className="sticky top-0 z-20 flex min-h-16 flex-nowrap items-center justify-between gap-2 overflow-x-auto border-b border-line bg-surface px-2 py-2 sm:px-4">
          <nav aria-label="Main navigation" className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <button onClick={() => setDrawerOpen((open) => !open)} className="flex min-h-11 items-center gap-2 rounded-xl border border-line bg-elevated px-3 font-semibold hover:border-brand" aria-expanded={drawerOpen} aria-label={drawerOpen ? "Hide left panel" : "Show left panel"} title={drawerOpen ? "Hide left panel" : "Show left panel"}><Icon name={drawerOpen ? "arrow-left" : "menu"} size={18} /><span className="hidden sm:inline">Library</span></button>
            <div className="mr-1 hidden items-center gap-2 sm:flex"><div className="grid h-9 w-9 place-items-center rounded-xl bg-brand text-brand-ink"><Icon name="document" size={18} /></div><span className="hidden text-lg font-bold tracking-tight xl:inline">DocuQuery</span></div>
            <button onClick={() => window.history.back()} className="hidden min-h-11 min-w-11 place-items-center rounded-lg hover:bg-elevated sm:grid" aria-label="Go back" title="Back"><Icon name="arrow-left" size={18} /></button>
            <button onClick={() => window.history.forward()} className="hidden min-h-11 min-w-11 place-items-center rounded-lg hover:bg-elevated sm:grid" aria-label="Go forward" title="Forward"><Icon name="arrow-right" size={18} /></button>
            <button onClick={() => { newChat(); window.scrollTo({ top: 0, behavior: "smooth" }); }} className="hidden min-h-11 items-center gap-2 rounded-lg px-3 font-semibold hover:bg-elevated sm:flex"><Icon name="chat" size={18} />Home</button>
            <button onClick={newChat} className="flex min-h-11 items-center gap-2 rounded-xl bg-brand px-4 font-semibold text-brand-ink hover:bg-brand-hover"><Icon name="plus" size={18} /><span className="hidden sm:inline">New Chat</span></button>
          </nav>
          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <UploadPanel token={token} onUploaded={refreshWorkspace} />
            <button onClick={() => setRightPanelOpen((open) => !open)} className="flex min-h-11 items-center gap-2 rounded-xl border border-line bg-elevated px-3 font-semibold hover:border-brand" aria-expanded={rightPanelOpen} aria-label={rightPanelOpen ? "Hide activity panel" : "Show activity panel"} title={rightPanelOpen ? "Hide activity panel" : "Show activity panel"}><Icon name="document" size={18} /><span className="hidden sm:inline">Activity</span></button>
            <button onClick={signOut} className="hidden min-h-11 items-center gap-2 rounded-lg px-3 font-semibold text-muted hover:bg-elevated sm:flex"><Icon name="logout" size={18} />Sign out</button>
          </div>
        </header>

        <div className="sticky top-[64px] z-10 px-3 py-2 sm:px-6 sm:py-3">
          <div className="mx-auto flex w-full max-w-7xl flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0"><p className="text-sm font-bold uppercase tracking-wide text-brand">Active Document Context</p>
              <p className="mt-0.5 truncate text-base font-semibold">{activeDocument ? activeDocument.title : "All My Documents"}</p>
            </div>
            {activeDocument && <div className="flex items-center gap-2 text-sm"><span className="rounded-md bg-elevated px-2 py-1 font-bold text-brand">{formatBadge(activeDocument)}</span><span>{activeDocument.page_count || 0} {activeDocument.file_type === "xlsx" || activeDocument.file_type === "xls" || activeDocument.file_type === "csv" ? "sheets" : "pages"}</span></div>}
            <button onClick={() => setActiveDocumentId(null)} className="min-h-11 rounded-lg border border-line bg-elevated px-3 font-semibold text-brand hover:border-brand">Switch to All My Documents</button>
          </div>
        </div>

        {documents.length === 0 && messages.length === 0 ? (
          <div className="mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center px-4 py-6 text-center sm:px-6 sm:py-10">
            <div className="mx-auto mb-5 grid h-14 w-14 place-items-center rounded-2xl bg-brand-soft text-2xl font-bold text-brand">1</div>
            <h1 className="text-xl font-bold sm:text-2xl">Start with a file</h1>
            <p className="mx-auto mt-3 max-w-xl text-sm leading-6 text-muted sm:text-base">Upload a PDF, Word file, spreadsheet, or image. Then ask a question and we will show the exact source.</p>
            <div className="mx-auto mt-6"><UploadPanel token={token} onUploaded={refreshWorkspace} /></div>
          </div>
        ) : (
          <ChatThread messages={messages} loading={loading} starterQuestions={activeDocument ? ["Summarize this document", "What are the most important points?", "Find a key detail from this file"] : ["Summarize my documents", "What documents are relevant?", "Find the main topics"]} onStarter={(text) => setQuestion(text)} />
        )}

        <form onSubmit={submit} className="shrink-0 bg-canvas px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-2 sm:px-6">
          <div className="mx-auto w-full max-w-7xl"><div className="mb-1 max-w-full truncate rounded-full border border-line bg-elevated px-3 py-1 text-xs font-semibold text-muted sm:text-sm">{scopeLabel}</div>
            <div className="flex items-end gap-2 rounded-2xl border-2 border-line bg-elevated p-2 shadow-comfort focus-within:border-brand">
              <textarea aria-label="Ask a Question" value={question} onChange={(event) => setQuestion(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }} rows={2} placeholder="Ask a Question…" className="max-h-32 min-h-11 min-w-0 flex-1 resize-none border-0 bg-transparent px-2 py-2 text-base leading-6 outline-none sm:px-3" />
              <button disabled={!question.trim() || loading} className="flex min-h-11 shrink-0 items-center gap-2 rounded-xl bg-brand px-3 font-bold text-brand-ink hover:bg-brand-hover disabled:opacity-40 sm:px-5"><Icon name={loading ? "sparkle" : "send"} size={18} /><span className="hidden sm:inline">{loading ? "Working…" : "Send"}</span></button>
            </div>
          </div>
        </form>
      </section>

      {rightPanelOpen && (
        <aside className="fixed inset-y-16 right-0 z-40 w-60 shrink-0 space-y-3 border-l border-line bg-surface p-3 shadow-comfort sm:w-64">
          <DocumentList documents={documents} />
          <UsageCard usage={usage} />
        </aside>
      )}
      {toast && <button onClick={() => setToast("")} role="status" className="fixed bottom-5 left-1/2 z-[60] min-h-11 -translate-x-1/2 rounded-xl bg-brand px-5 py-3 text-base font-semibold text-brand-ink shadow-comfort">{toast}</button>}
    </main>
  );
}

function formatBadge(document: DocumentRow) {
  const type = (document.file_type || document.title.split(".").pop() || "PDF").toUpperCase();
  if (["JPG", "JPEG", "PNG", "WEBP"].includes(type)) return "IMAGE";
  return type;
}
