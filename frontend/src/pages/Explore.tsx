import { useState } from "react";
import CodeView from "../components/CodeView";
import Graph from "../components/Graph";
import SymbolPicker from "../components/SymbolPicker";
import { useRun } from "../hooks/useRun";
import { api } from "../services/api";
import type { Ref, Risk, Step } from "../types";

/** Trace walks down the call graph; Impact walks up it. */
export default function Explore({ base, symbols, mode }: { base: string; symbols: Ref[]; mode: "trace" | "impact" }) {
  const [value, setValue] = useState("");
  const [res, setRes] = useState<any>(null);
  const [risk, setRisk] = useState<Risk | null>(null);
  const [code, setCode] = useState<{ id: string; path: string; source: string } | null>(null);
  const { error, run } = useRun();

  const showCode = (id: string) => run(async () => setCode({ id, ...(await api<{ path: string; source: string }>(`${base}/source?symbol=${encodeURIComponent(id)}`)) }));
  const pick = (id: string) => {
    setValue(id);
    setRes(null);
    setCode(null);
    setRisk(null);
    if (!id) return;
    if (mode === "impact") api<Risk>(`${base}/risk?symbol=${encodeURIComponent(id)}`).then(setRisk).catch(() => {});
    run(async () => setRes(await api(`${base}/${mode}?symbol=${encodeURIComponent(id)}`)));
  };
  const steps: Step[] = res ? (mode === "trace" ? res.steps : [...res.affected, ...res.tests]) : [];
  const start = code && symbols.find((s) => s.id === code.id)?.start;

  return (
    <div>
      <p>{mode === "trace" ? "Pick a starting point to see what it calls, file by file." : "Pick the code you want to change to see what depends on it."}</p>
      <SymbolPicker symbols={symbols} value={value} onChange={pick} />
      <p className="error">{error}</p>
      {res && <>
        {mode === "impact" && risk && <div className="panel risk">
          <h2>Change risk: <span className={"level " + risk.level}>{risk.level}, {risk.score} of 100</span></h2>
          <div className="meter" role="img" aria-label={`Risk ${risk.score} of 100`}><span style={{ width: `${risk.score}%` }} className={risk.level} /></div>
          <table><tbody>{risk.factors.map((f) => <tr key={f.name}><th>{f.name}</th><td>{f.detail}</td><td className="muted">{Math.round(f.value * 100)}%</td></tr>)}</tbody></table>
          {risk.coupled_files.length > 0 && <p className="warn">These files usually change together with this one, but the code does not link them: {risk.coupled_files.map((c) => `${c.path} (${c.together} times)`).join(", ")}</p>}
          <p className="muted">{risk.note}</p>
        </div>}
        {mode === "impact" && <div className="panel">
          <p><strong>Routes affected:</strong> {res.routes.join(", ") || "none found"}</p>
          <p><strong>Tests to run:</strong> {res.test_files.join(", ") || "none found"}</p>
          <p className="muted">{res.note}</p>
        </div>}
        {steps.length === 0 ? <p>No connections found by reading the code.</p> : <>
          <p className="legend"><span className="key resolved" />followed through the code<span className="key inferred" />inferred, so check it. Click a box to read its code.</p>
          <Graph root={res.start ?? res.target} steps={steps} selected={code?.id ?? ""} onSelect={showCode} />
          {code && <div className="panel"><h2>{code.id}</h2><CodeView source={code.source} start={start || 1} /></div>}
          <table className="steps"><tbody>
            {steps.map((s) => <tr key={s.id}>
              <td><button className="link" onClick={() => showCode(s.id)}>{s.id}</button></td>
              <td>{s.relation} at {s.call_site}</td>
              <td><span className={"tag " + s.confidence}>{s.confidence}</span></td>
            </tr>)}
          </tbody></table>
        </>}
      </>}
    </div>
  );
}
