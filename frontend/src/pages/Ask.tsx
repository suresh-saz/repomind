import { useState } from "react";
import Snippet from "../components/Snippet";
import { useRun } from "../hooks/useRun";
import { api } from "../services/api";
import type { Evidence } from "../types";

type Result = { answer: string; mode: string; evidence: Evidence[]; warnings: string[]; steps: { n: number; tool: string; arg: string; found: number }[] };

export default function Ask({ base, initial }: { base: string; initial: string }) {
  const [question, setQuestion] = useState(initial);
  const [res, setRes] = useState<Result | null>(null);
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const { busy, error, run } = useRun();

  const show = (ref: string) => {
    setOpen((o) => ({ ...o, [ref]: true }));
    document.getElementById(ref)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  };
  // Code fences become blocks, [E1] becomes a button that opens the evidence.
  const render = (text: string) => text.split(/```(?:\w+)?\n?/).map((part, i) =>
    i % 2 ? <pre key={i}>{part}</pre> : (
      <div key={i} className="prose">
        {part.split(/(\[E\d+\])/).map((bit, j) => /^\[E\d+\]$/.test(bit)
          ? <button key={j} className="cite" onClick={() => show(bit.slice(1, -1))}>{bit.slice(1, -1)}</button>
          : bit)}
      </div>
    ));

  return (
    <div>
      <form className="bar" onSubmit={(e) => { e.preventDefault(); run(async () => { setOpen({}); setRes(await api(`${base}/ask`, { question })); }); }}>
        <input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Ask about this code" aria-label="Question" />
        <button disabled={busy || question.trim().length < 2}>{busy ? "Investigating" : "Ask"}</button>
      </form>
      <p className="error">{error}</p>
      {!res && !busy && <p className="muted">Answers list the exact files and lines they come from.</p>}
      {res && <>
        {res.warnings.map((w) => <p className="warn" key={w}>{w}</p>)}
        {res.mode === "evidence-only" && <p className="warn">No AI answer: this is the matching code and how it connects.</p>}
        <div className="panel answer">{render(res.answer)}</div>
        <details className="steps-log">
          <summary>How it investigated ({res.steps.length} steps)</summary>
          <ol>{res.steps.map((s) => <li key={s.n}><code>{s.tool}</code> {s.arg.length > 70 ? s.arg.slice(0, 70) + "…" : s.arg}<span className="muted">, {s.found} new</span></li>)}</ol>
        </details>
        <h2>Evidence</h2>
        {res.evidence.map((e) => <Snippet key={e.ref} id={e.ref} name={`${e.ref}  ${e.id}`} path={e.path} start={e.start} note={e.why} source={e.source}
          open={!!open[e.ref]} onToggle={(v) => setOpen((o) => ({ ...o, [e.ref]: v }))} />)}
      </>}
    </div>
  );
}
