import { useCallback, useEffect, useState } from "react";
import { api } from "../services/api";
import type { Repo } from "../types";

/** Repository list; polls quickly while something is being indexed. */
export function useRepos(signedIn: boolean) {
  const [repos, setRepos] = useState<Repo[]>([]);
  const refresh = useCallback(() => api<Repo[]>("/repos").then(setRepos).catch(() => {}), []);
  const working = repos.some((r) => r.status === "queued" || r.status === "indexing");
  useEffect(() => {
    if (!signedIn) { setRepos([]); return; }
    refresh();
    const timer = setInterval(refresh, working ? 800 : 5000);
    return () => clearInterval(timer);
  }, [signedIn, working, refresh]);
  return { repos, refresh };
}
