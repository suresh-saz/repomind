import { useState } from "react";
import { useRun } from "../hooks/useRun";
import { api } from "../services/api";
import type { Repo } from "../types";

type Props = { repos: Repo[]; active?: number; onPick: (id: number) => void; onAdded: (id: number) => void; onSignOut: () => void; onSettings: () => void };

export default function Sidebar({ repos, active, onPick, onAdded, onSignOut, onSettings }: Props) {
  const [url, setUrl] = useState("");
  const { busy, error, run } = useRun();
  const upload = (file?: File) => {
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    run(async () => onAdded((await api("/repos", form)).id));
  };
  return (
    <aside>
      <div className="brand">RepoMind</div>
      <form onSubmit={(e) => { e.preventDefault(); run(async () => { onAdded((await api("/repos/github", { url })).id); setUrl(""); }); }}>
        <label htmlFor="gh">Public GitHub repository</label>
        <input id="gh" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://github.com/owner/repo" />
        <button disabled={busy || !url.trim()}>Add from GitHub</button>
      </form>
      <label className="drop">Or upload a ZIP
        <input type="file" accept=".zip" onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />
      </label>
      <p className="error">{error}</p>
      <nav aria-label="Repositories" className="repos">
        {repos.map((r) => (
          <button key={r.id} className={r.id === active ? "repo current" : "repo"} onClick={() => onPick(r.id)}>
            <span>{r.name}</span><small className={r.status}>{r.status}</small>
          </button>
        ))}
      </nav>
      <button className="quiet" onClick={onSettings}>AI settings</button>
      <button className="quiet" onClick={onSignOut}>Sign out</button>
    </aside>
  );
}
