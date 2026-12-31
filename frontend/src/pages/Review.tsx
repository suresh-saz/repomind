import { useState } from "react";
import { useRun } from "../hooks/useRun";
import { api } from "../services/api";
import type { ReviewResult } from "../types";

export default function Review({ base, ai }: { base: string; ai: boolean }) {
  const [diff, setDiff] = useState("");
  const [result, setResult] = useState<ReviewResult>();
  const { busy, error, run } = useRun();
  return (
    <div>
      <p>Paste the output of <code>git diff</code>. RepoMind finds the functions you changed, what depends on them, and which tests reach them.{ai ? " The AI adds a short note from those facts." : ""}</p>
      <label htmlFor="diff">Unified diff</label>
      <textarea id="diff" rows={9} value={diff} onChange={(e) => setDiff(e.target.value)} placeholder={"--- a/app/service.py\n+++ b/app/service.py\n@@ -10,3 +10,4 @@"} />
      <button disabled={busy || diff.trim().length < 10} onClick={() => run(async () => setResult(await api<ReviewResult>(`${base}/review`, { diff })))}>Review this change</button>
      <p className="error">{error}</p>
      {result && <div className="panel">
        <h2>Change risk: <span className={`level ${result.level}`}>{result.level}</span></h2>
        {result.summary && <><h3>AI note</h3><p style={{ whiteSpace: "pre-wrap" }}>{result.summary}</p></>}
        {result.warning && <p className="warn">{result.warning}</p>}
        <h3>Things to check</h3>
        {result.findings.length ? <ul>{result.findings.map((f, i) => <li key={i}>{f}</li>)}</ul> : <p>Nothing stands out.</p>}
        {result.tests_to_run.length > 0 && <><h3>Run these tests first</h3><ul>{result.tests_to_run.map((t) => <li key={t}><code>{t}</code></li>)}</ul></>}
        {result.symbols.length > 0 && <table className="hot"><thead><tr><th>Changed code</th><th>Risk</th><th>Affected</th><th>Routes</th></tr></thead>
          <tbody>{result.symbols.map((s) => <tr key={s.id}><td><code>{s.id}</code></td><td>{s.score} ({s.level})</td><td>{s.affected}</td><td>{s.routes.join(", ") || "none"}</td></tr>)}</tbody></table>}
        <p className="muted">{result.note}</p>
      </div>}
    </div>
  );
}
