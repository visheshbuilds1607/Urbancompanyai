"use client";
import { Bot, Send } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { PageHeader } from "@/components/ui";
import { api, useApi } from "@/lib/api";

type Message = { role: "user" | "assistant"; content: string; mode?: string; notice?: string | null };

const SUGGESTIONS = [
  "Which micro-markets require immediate operational intervention?",
  "Why is fulfilment low in Sector 56?",
  "Which service categories have the largest supply-demand gap?",
  "What happens if demand increases by 20%?",
  "Where should additional partners be allocated?",
  "Which categories have the weakest contribution margins?",
  "What are the three most important operational recommendations for tomorrow?",
];

/** Minimal, safe formatting: **bold**, "- " bullets and numbered lines. No raw HTML. */
function Formatted({ text }: { text: string }) {
  const inline = (s: string): ReactNode[] => s.split(/\*\*(.+?)\*\*/g).map((p, i) => (i % 2 ? <strong key={i}>{p}</strong> : p));
  return (
    <div className="space-y-1.5">
      {text.split("\n").filter((l) => l.trim()).map((line, i) => {
        const bullet = line.match(/^\s*[-•]\s+(.*)/);
        const clean = line.replace(/^#+\s*/, "");
        return bullet
          ? <div key={i} className="flex gap-2 pl-1"><span aria-hidden>•</span><span>{inline(bullet[1])}</span></div>
          : <p key={i}>{inline(clean)}</p>;
      })}
    </div>
  );
}

export default function CopilotPage() {
  const health = useApi<{ llm_configured: boolean }>("/api/health");
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => { if (messages.length) bottom.current?.scrollIntoView({ block: "end" }); }, [messages, busy]);

  async function ask(question: string) {
    const q = question.trim();
    if (q.length < 2 || busy) return;
    const history = messages.slice(-6).map(({ role, content }) => ({ role, content: content.slice(0, 4000) }));
    setMessages((m) => [...m, { role: "user", content: q }]);
    setInput("");
    setBusy(true);
    try {
      const r = await api<{ answer: string; mode: string; notice: string | null }>("/api/copilot", { question: q, history });
      setMessages((m) => [...m, { role: "assistant", content: r.answer, mode: r.mode, notice: r.notice }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", content: `I couldn't answer that: ${(e as Error).message}` }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader title="AI Operations Copilot" subtitle="Ask about the calculated metrics. Answers separate observed records, forecasts and simulations.">
        <span className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-600">
          {health.data ? (health.data.llm_configured ? "AI mode: language model on app data" : "Rule-based mode: no API key set") : "Checking mode…"}
        </span>
      </PageHeader>

      <div className="flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <button key={s} onClick={() => ask(s)} disabled={busy} className="rounded-full border border-slate-300 bg-white px-3 py-1.5 text-left text-xs text-slate-700 hover:bg-slate-100 disabled:opacity-50">{s}</button>
        ))}
      </div>

      <div className="mt-4 flex min-h-[24rem] flex-col rounded-xl border border-slate-200 bg-white">
        <div className="flex-1 space-y-4 p-4" aria-live="polite">
          {messages.length === 0 && (
            <div className="grid h-full min-h-64 place-items-center text-center text-sm text-slate-500">
              <div><Bot className="mx-auto mb-2 size-7" aria-hidden />Pick a question above or type your own.</div>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={m.role === "user" ? "flex justify-end" : ""}>
              <div className={`max-w-3xl rounded-xl px-4 py-3 text-sm ${m.role === "user" ? "bg-slate-900 text-white" : "bg-slate-50"}`}>
                {m.notice && <p className="mb-2 rounded bg-amber-50 p-2 text-xs text-amber-900">{m.notice}</p>}
                <Formatted text={m.content} />
                {m.mode && <p className="mt-2 text-xs text-slate-400">{m.mode === "llm" ? "Written by a language model from app data. Verify figures before acting." : "Rule-based answer from app data."}</p>}
              </div>
            </div>
          ))}
          {busy && <p className="animate-pulse text-sm text-slate-500">Analysing…</p>}
          <div ref={bottom} />
        </div>
        <form onSubmit={(e) => { e.preventDefault(); ask(input); }} className="sticky bottom-0 flex gap-2 rounded-b-xl border-t border-slate-200 bg-white p-3">
          <input value={input} onChange={(e) => setInput(e.target.value)} maxLength={500} aria-label="Your question"
            placeholder="e.g. What happens if we add 3 partners in Sohna Road?" className="h-10 min-w-0 flex-1 rounded-lg border border-slate-300 px-3 text-sm" />
          <button type="submit" disabled={busy || input.trim().length < 2} className="flex h-10 items-center gap-1.5 rounded-lg bg-slate-900 px-4 text-sm font-medium text-white disabled:opacity-40">
            <Send className="size-4" aria-hidden /> Ask
          </button>
        </form>
      </div>
    </>
  );
}
