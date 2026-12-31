import { useEffect, useState } from "react";
import { useRun } from "../hooks/useRun";
import { api } from "../services/api";
import type { AIConfig } from "../types";

export default function AISettings({ onClose, onChanged }: { onClose: () => void; onChanged: () => void }) {
  const [cfg, setCfg] = useState<AIConfig>();
  const [preset, setPreset] = useState("gemini");
  const [f, setF] = useState({ provider: "openai", base_url: "", model: "", api_key: "" });
  const [msg, setMsg] = useState("");
  const [found, setFound] = useState<string[]>([]);
  const [local, setLocal] = useState<{ running: boolean; models: string[] }>();
  const { busy, error, run } = useRun();

  useEffect(() => {
    api<AIConfig>("/ai/settings").then((c) => {
      setCfg(c);
      const known = Object.entries(c.presets).find(([, p]) => p.provider === c.provider && p.base_url === c.base_url)?.[0];
      setPreset(c.model ? known ?? "custom" : "gemini");
      setF(c.model ? { provider: c.provider, base_url: c.base_url, model: c.model, api_key: "" }
        : { provider: "openai", base_url: c.presets.gemini.base_url, model: c.presets.gemini.model, api_key: "" });
    });
  }, []);
  useEffect(() => { if (preset === "ollama" && cfg?.can_edit) api<any>("/ai/ollama-models").then(setLocal).catch(() => {}); }, [preset, cfg?.can_edit]);
  if (!cfg) return <div className="panel"><p className="muted">Loading</p></div>;
  const p = cfg.presets[preset];
  const pick = (name: string) => {
    const x = cfg.presets[name];
    setPreset(name); setMsg(""); setFound([]);
    setF({ provider: x.provider, base_url: x.base_url, model: x.model, api_key: "" });
  };
  const save = () => run(async () => {
    const r = await api<AIConfig>("/ai/settings", { preset, ...f, keep_key: true });
    setCfg({ ...cfg, ...r }); onChanged(); setMsg("Saved.");
  });
  const test = () => run(async () => {
    const r = await api<any>("/ai/test", {});
    setMsg(r.ok ? `Connected. ${f.model} answered in ${r.seconds}s.` : `Could not connect: ${r.error}`);
  });
  const list = () => run(async () => {
    const r = await api<any>("/ai/models", { provider: f.provider, base_url: f.base_url, api_key: f.api_key });
    setFound(r.models); setMsg(r.ok ? `${r.models.length} models available.` : `Could not list models: ${r.error}`);
  });
  return (
    <section className="panel ai-settings" aria-labelledby="ai-h">
      <div className="row"><h2 id="ai-h">AI provider</h2><button className="secondary" onClick={onClose}>Close</button></div>
      <p>The AI writes answers and review notes from the evidence RepoMind finds. Without one, you still get the evidence.
        Currently: <strong>{cfg.ai ? `${cfg.model} (${cfg.provider === "anthropic" ? "Claude" : "OpenAI-compatible"})` : "off"}</strong>.</p>
      {!cfg.can_edit && <p className="warn">Only the first account on this server can change this.</p>}
      <label htmlFor="prov">Provider</label>
      <select id="prov" value={preset} onChange={(e) => pick(e.target.value)} disabled={!cfg.can_edit}>
        {Object.entries(cfg.presets).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
      </select>
      {p?.help && <p className="muted">{p.help}</p>}
      {preset === "ollama" && local && (local.running
        ? <p>Ollama is running. {local.models.length ? <>Installed models: {local.models.map((m) =>
            <button key={m} className="link" onClick={() => setF({ ...f, model: m })}>{m}</button>)}</> : "No models yet. Run: ollama pull qwen2.5-coder:7b"}</p>
        : <p className="warn">Ollama is not running on this computer. Install it from ollama.com and start it.</p>)}
      {preset === "custom" && <><label htmlFor="url">Base URL</label>
        <input id="url" value={f.base_url} onChange={(e) => setF({ ...f, base_url: e.target.value })} placeholder="https://host/v1" disabled={!cfg.can_edit} /></>}
      <label htmlFor="model">Model</label>
      <input id="model" list="found-models" value={f.model} onChange={(e) => setF({ ...f, model: e.target.value })} disabled={!cfg.can_edit} />
      <datalist id="found-models">{found.map((m) => <option key={m} value={m} />)}</datalist>
      {(p?.needs_key || preset === "custom") && <><label htmlFor="key">API key {cfg.key_set && <small>(saved, leave empty to keep it)</small>}</label>
        <input id="key" type="password" autoComplete="off" value={f.api_key} onChange={(e) => setF({ ...f, api_key: e.target.value })} disabled={!cfg.can_edit} /></>}
      <div className="row">
        <button onClick={save} disabled={busy || !cfg.can_edit || !f.model.trim()}>Save</button>
        <button className="secondary" onClick={list} disabled={busy || !cfg.can_edit}>List models</button>
        <button className="secondary" onClick={test} disabled={busy || !cfg.ai}>Test connection</button>
      </div>
      <p role="status">{msg}</p><p className="error">{error}</p>
      <p className="muted">The key is stored on this computer in the data folder and is never sent back to the browser. Hosted providers receive the code snippets used in each question; Ollama keeps everything on your computer.</p>
    </section>
  );
}
