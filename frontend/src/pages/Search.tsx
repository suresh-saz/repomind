import { useState } from "react";
import Snippet from "../components/Snippet";
import { useRun } from "../hooks/useRun";
import { api } from "../services/api";
import type { Ref } from "../types";

export default function Search({ base }: { base: string }) {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<(Ref & { source: string })[] | null>(null);
  const { busy, error, run } = useRun();
  return (
    <div>
      <form className="bar" onSubmit={(e) => { e.preventDefault(); run(async () => setHits(await api(`${base}/search?q=${encodeURIComponent(q)}`))); }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Words or a description, such as order total" aria-label="Search" />
        <button disabled={busy || !q.trim()}>Search</button>
      </form>
      <p className="error">{error}</p>
      {hits?.length === 0 && <p>Nothing matched. Try words that appear in the code.</p>}
      {hits?.map((h) => <Snippet key={h.id} name={h.id} path={h.path} start={h.start} note={h.route} source={h.source} />)}
    </div>
  );
}
