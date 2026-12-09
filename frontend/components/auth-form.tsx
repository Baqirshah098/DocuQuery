"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { createClient } from "@/lib/supabase-client";
import { Icon } from "./icon";

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter();
  const supabase = createClient();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    const result = mode === "login"
      ? await supabase.auth.signInWithPassword({ email, password })
      : await supabase.auth.signUp({ email, password });
    if (result.error) setError(result.error.message);
    else router.replace("/");
    router.refresh();
    setLoading(false);
  }

  return (
    <main className="relative grid min-h-screen overflow-hidden bg-canvas lg:grid-cols-[1.08fr_.92fr]">
      <div className="absolute inset-0 overflow-hidden" aria-hidden="true">
        <div className="absolute -left-24 -top-24 h-72 w-72 rounded-full bg-brand-soft opacity-70 blur-3xl" />
        <div className="absolute bottom-[-8rem] right-[18%] h-80 w-80 rounded-full bg-success-soft opacity-50 blur-3xl" />
      </div>

      <section className="relative hidden flex-col justify-between p-12 lg:flex xl:p-16">
        <div className="flex items-center gap-3">
          <div className="grid h-11 w-11 place-items-center rounded-2xl bg-brand text-brand-ink shadow-comfort"><Icon name="document" size={22} /></div>
          <span className="text-xl font-bold tracking-tight">DocuQuery</span>
        </div>
        <div className="max-w-xl">
          <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-line bg-elevated px-3 py-2 text-sm font-semibold text-brand"><Icon name="sparkle" size={16} /> Evidence-first document analysis</div>
          <h1 className="text-5xl font-semibold leading-[1.08] tracking-tight xl:text-6xl">Turn your documents into clear answers.</h1>
          <p className="mt-6 max-w-lg text-lg leading-8 text-muted">Upload files, ask natural questions, and follow every answer back to the exact page or source.</p>
          <div className="mt-10 grid max-w-lg grid-cols-3 gap-3">
            {[["01", "Upload", "PDFs and files"], ["02", "Ask", "In plain language"], ["03", "Verify", "See the source"]].map(([number, title, caption]) => (
              <div key={number} className="rounded-2xl border border-line bg-elevated/90 p-4 backdrop-blur"><p className="text-xs font-bold text-brand">{number}</p><p className="mt-2 font-bold">{title}</p><p className="mt-1 text-sm text-muted">{caption}</p></div>
            ))}
          </div>
        </div>
        <p className="text-sm text-muted">Private, grounded, and designed for focused reading.</p>
      </section>

      <section className="relative z-10 flex items-center justify-center px-5 py-8 sm:px-8 lg:border-l lg:border-line lg:bg-elevated/35">
        <form onSubmit={submit} className="w-full max-w-md rounded-[2rem] border border-line bg-elevated p-6 shadow-comfort sm:p-8">
          <div className="mb-7">
            <div className="mb-5 grid h-12 w-12 place-items-center rounded-2xl bg-brand text-brand-ink shadow-comfort lg:hidden"><Icon name="document" size={24} /></div>
            <p className="mb-2 text-sm font-bold uppercase tracking-[0.18em] text-brand">{mode === "login" ? "Welcome back" : "Get started"}</p>
            <h2 className="text-3xl font-semibold tracking-tight">{mode === "login" ? "Sign in to DocuQuery" : "Create your account"}</h2>
            <p className="mt-2 text-sm leading-6 text-muted">{mode === "login" ? "Continue your reading and analysis workspace." : "Start organizing and questioning your documents."}</p>
          </div>
          <label className="block text-sm font-semibold" htmlFor="email">Email address
            <input id="email" required type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="mt-2 w-full rounded-xl border border-line bg-surface px-4 py-3.5 text-base font-normal outline-none transition-colors focus:border-brand" placeholder="you@example.com" />
          </label>
          <label className="mt-4 block text-sm font-semibold" htmlFor="password">Password
            <input id="password" required type="password" minLength={6} value={password} onChange={(e) => setPassword(e.target.value)} className="mt-2 w-full rounded-xl border border-line bg-surface px-4 py-3.5 text-base font-normal outline-none transition-colors focus:border-brand" placeholder="At least 6 characters" />
          </label>
          {error && <p role="alert" className="mt-4 rounded-xl border border-danger/20 bg-danger-soft px-4 py-3 text-sm text-danger">{error}</p>}
          <button disabled={loading} className="mt-6 flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-brand px-4 py-3 font-bold text-brand-ink shadow-sm transition hover:bg-brand-hover disabled:opacity-60">
            {loading ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}<Icon name={loading ? "sparkle" : "arrow-right"} size={18} />
          </button>
          <p className="mt-6 text-center text-sm text-muted">
            {mode === "login" ? "New to DocuQuery? " : "Already have an account? "}
            <a className="font-bold text-brand hover:underline" href={mode === "login" ? "/signup" : "/login"}>{mode === "login" ? "Create account" : "Sign in"}</a>
          </p>
        </form>
      </section>
    </main>
  );
}
