import { useEffect, useState } from "react";
import { api } from "../services/api";

type Hot = { path: string; commits: number; bugfixes: number; authors: number; recent: number; last: number; heat: number; partners: [string, number][] };
type Summary = { available: boolean; reason?: string; commits?: number; authors?: number; shallow?: boolean; hot_files?: Hot[] };

export default function History({ base }: { base: string }) {
  const [data, setData] = useState<Summary | null>(null);
  useEffect(() => { api<Summary>(`${base}/history`).then(setData).catch(() => setData({ available: false, reason: "Could not load the history." })); }, [base]);
  if (!data) return <p className="muted">Loading</p>;
  if (!data.available) return <div className="panel"><h2>No git history</h2><p>{data.reason}</p>
    <p>To see which files change most and which ones break often, upload a ZIP that includes the <code>.git</code> folder, or add the project from GitHub.</p></div>;
  return (
    <div>
      <p>{data.commits} commits by {data.authors} authors{data.shallow ? ", most recent only" : ""}. Files ranked by how often they change and how often those changes were fixes.</p>
      <table className="hot"><thead><tr><th>File</th><th>Changes</th><th>Fixes</th><th>Authors</th><th>Last 90 days</th><th>Usually changes with</th></tr></thead>
        <tbody>{data.hot_files!.map((f) => <tr key={f.path}>
          <td><code>{f.path}</code></td><td>{f.commits}</td><td>{f.bugfixes}</td><td>{f.authors}</td><td>{f.recent}</td>
          <td>{f.partners.slice(0, 2).map(([p, n]) => `${p} (${n})`).join(", ") || "none"}</td></tr>)}</tbody></table>
    </div>
  );
}
