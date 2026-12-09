import type { ChatMessage } from "@/lib/types";
import { CitationList } from "./citations";
import { Icon } from "./icon";

export function ChatThread({ messages, loading, starterQuestions = [], onStarter }: { messages: ChatMessage[]; loading: boolean; starterQuestions?: string[]; onStarter?: (question: string) => void }) {
  return (
    <div className="scroll-region mx-auto flex w-full max-w-none flex-1 flex-col gap-3 overflow-y-auto px-2 py-4 sm:max-w-7xl sm:gap-5 sm:px-4 sm:py-8" aria-live="polite" aria-busy={loading}>
      {messages.length === 0 && (
        <div className="my-auto text-center">
          <div className="mx-auto mb-4 grid h-14 w-14 place-items-center rounded-2xl border border-line bg-brand-soft text-brand"><Icon name="sparkle" size={28} /></div>
          <h1 className="text-xl font-bold sm:text-2xl">What would you like to know?</h1>
          <p className="mt-2 text-sm text-muted sm:text-base">Choose a question or type your own below.</p>
          {starterQuestions.length > 0 && <div className="mt-5 flex flex-wrap justify-center gap-2 sm:mt-6">{starterQuestions.map((starter) => <button key={starter} onClick={() => onStarter?.(starter)} className="min-h-10 rounded-xl border border-line bg-elevated px-3 text-sm font-semibold sm:px-4 sm:text-base hover:border-brand hover:text-brand">{starter}</button>)}</div>}
        </div>
      )}
      {messages.map((message) => (
        <div key={message.id} className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}>
          <div className={`reading-copy max-w-[96%] rounded-2xl px-3 py-3 text-sm leading-6 sm:max-w-[92%] sm:px-5 sm:py-4 sm:text-base ${message.role === "user" ? "bg-brand-soft text-ink" : "text-ink"}`}>
            <p className="whitespace-pre-wrap break-words">{message.content}</p>
            {message.role === "assistant" && <CitationList citations={message.citations} />}
          </div>
        </div>
      ))}
      {loading && <div className="flex justify-start" role="status"><div className="flex items-center gap-3 rounded-2xl border border-line bg-elevated px-5 py-4 text-base text-muted"><Icon name="sparkle" size={18} /><span>Reading the documents and preparing an answer…</span></div></div>}
    </div>
  );
}
