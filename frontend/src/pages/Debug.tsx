import { useState } from "react";
import { useRun } from "../hooks/useRun";
import { api } from "../services/api";

export default function Debug({ base }: { base: string }) {
  const [trace, setTrace] = useState("");
  const [res, setRes] = useState<any>(null);
  const { busy, error, run } = useRun();
  const list = (items: string[]) => items.length ? <ul>{items.map((i) => <li key={i}>{i}</li>)}</ul> : <p className="muted">Nothing found.</p>;
  return (
    <div>
      <textarea rows={8} value={trace} onChange={(e) => setTrace(e.target.value)} placeholder="Paste the full error trace here (Python, Java or Node.js)" aria-label="Traceback" />
      <button disabled={busy || trace.length < 5} onClick={() => run(async () => setRes(await api(`${base}/debug`, { trace })))}>Investigate</button>
      <p className="error">{error}</p>
      {res && <div className="split">
        <section className="panel facts"><h2>Verified from the code</h2>{list(res.verified_facts)}</section>
        <section className="panel causes"><h2>Possible causes, not verified</h2>{list(res.possible_causes)}</section>
        <section className="panel"><h2>Who calls the failing function</h2>{list(res.callers.map((c: any) => `${c.id} at ${c.call_site}`))}</section>
      </div>}
    </div>
  );
}
