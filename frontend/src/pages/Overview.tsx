import { useState } from "react";
import { download } from "../services/api";
import type { Repo, Settings } from "../types";

export default function Overview({ repo, settings, go, onSettings, base }: { repo: Repo; settings?: Settings; go: (tab: string, question?: string) => void; onSettings: () => void; base: string }) {
  const [err, setErr] = useState("");
  const report = (ai: boolean) => download(`${base}/report.md?ai=${ai}`, "report.md").then(() => setErr(""), (e) => setErr(e.message));
  const d = repo.detail;
  const rows: [string, number][] = [["Files", d.files], ["Functions and methods", d.functions], ["Classes", d.classes], ["Data models", d.models], ["API routes", d.routes], ["Search chunks", d.chunks]];
  const prompts = ["What are the main entry points?", "Where is data read and saved?", "How are errors handled?"];
  return (
    <div className="overview">
      <section className="panel">
        <h2>What was found</h2>
        <table><tbody>
          {rows.map(([k, v]) => <tr key={k}><th>{k}</th><td>{v ?? 0}</td></tr>)}
          {Object.entries(d.relations ?? {}).map(([k, v]) => <tr key={k}><th>Relationships: {k}</th><td>{v as number}</td></tr>)}
          <tr><th>Languages</th><td className="text">{Object.entries(d.languages ?? {}).map(([k, v]) => `${k} ${v}`).join(", ")}</td></tr>
          <tr><th>Git history</th><td className="text">{d.history ? "found" : "not included"}</td></tr>
          <tr><th>Files skipped</th><td>{d.ignored ?? 0}</td></tr>
        </tbody></table>
        {d.parse_errors?.length > 0 && <p className="warn">{d.parse_errors.length} files could not be parsed: {d.parse_errors.map((e: any) => e.path).join(", ")}</p>}
      </section>
      <section className="panel">
        <h2>Start here</h2>
        {prompts.map((q) => <button key={q} className="prompt" onClick={() => go("Ask", q)}>{q}</button>)}
        <button className="prompt" onClick={() => go("Trace")}>Follow a feature across files</button>
        <button className="prompt" onClick={() => go("Impact")}>See what a change could break</button>
        <h2>Report</h2>
        <button className="prompt" onClick={() => report(false)}>Download report (Markdown)</button>
        {settings?.ai && <button className="prompt" onClick={() => report(true)}>Download report with AI summary</button>}
        <p className="error">{err}</p>
        <h2>Setup</h2>
        <p><span className={settings?.ai ? "dot on" : "dot"} />AI written answers: {settings?.ai ? `on (${settings.model})` : "off"} <button className="link" onClick={onSettings}>{settings?.ai ? "change" : "set up"}</button></p>
        <p><span className={d.embeddings && d.embeddings !== "hash" ? "dot on" : "dot"} />
          Semantic search: {d.embeddings && d.embeddings !== "hash" ? d.embeddings : "off, matching words only"}</p>
        {settings?.embeddings.note && <p className="warn">{settings.embeddings.note}</p>}
      </section>
    </div>
  );
}
