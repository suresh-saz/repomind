import { useState } from "react";
import SymbolPicker from "../components/SymbolPicker";
import { useRun } from "../hooks/useRun";
import { api } from "../services/api";
import type { Ref, Settings } from "../types";

export default function Repair({ base, symbols, settings }: { base: string; symbols: Ref[]; settings?: Settings }) {
  const [symbol, setSymbol] = useState("");
  const [problem, setProblem] = useState("");
  const [change, setChange] = useState({ path: "", old: "", new: "" });
  const [proposal, setProposal] = useState<any>(null);
  const [result, setResult] = useState<any>(null);
  const { busy, error, run } = useRun();
  const edit = (patch: Partial<typeof change>) => { setChange((c) => ({ ...c, ...patch })); setProposal(null); setResult(null); };

  const load = (id: string) => {
    setSymbol(id);
    edit({ path: "", old: "", new: "" });
    if (id) run(async () => {
      const { path, source } = await api(`${base}/source?symbol=${encodeURIComponent(id)}`);
      edit({ path, old: source, new: source });
    });
  };

  return (
    <div>
      <p>Change a function, review the diff, then run the related tests on a copy. Your repository is never modified.</p>
      <SymbolPicker symbols={symbols.filter((s) => s.kind !== "class")} value={symbol} onChange={load} />
      {symbol && <>
        {settings?.ai && <div className="bar">
          <input value={problem} onChange={(e) => setProblem(e.target.value)} placeholder="Describe the bug for an AI suggestion" aria-label="Bug description" />
          <button className="secondary" disabled={busy || !problem} onClick={() => run(async () => edit(await api(`${base}/suggest`, { symbol, problem })))}>Suggest a fix</button>
        </div>}
        <label>Replacement for {change.path}
          <textarea rows={12} spellCheck={false} value={change.new} onChange={(e) => edit({ new: e.target.value })} />
        </label>
        <button disabled={busy || !change.old || change.old === change.new}
          onClick={() => run(async () => setProposal(await api(`${base}/proposals`, change)))}>Show diff</button>
      </>}
      <p className="error">{error}</p>
      {proposal && <div className="panel">
        <pre className="diff">{proposal.diff.split("\n").map((l: string, i: number) =>
          <div key={i} className={l[0] === "+" ? "add" : l[0] === "-" ? "del" : ""}>{l || " "}</div>)}</pre>
        <p><strong>Tests that will run:</strong> {proposal.tests.join(", ") || "none found"}</p>
        <button disabled={busy || !!result} onClick={() => run(async () => setResult(await api(`${base}/proposals/${proposal.id}/approve`, {})))}>
          {busy ? "Running tests" : "Approve and run tests"}</button>
      </div>}
      {result && <div className="panel">
        <h2 className={result.status}>Result: {result.status}{result.runner ? `, ${result.runner}` : ""}</h2>
        <pre>{result.output}</pre>
      </div>}
    </div>
  );
}
