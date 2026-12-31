import { useEffect, useState } from "react";
import Pipeline from "./components/Pipeline";
import Sidebar from "./components/Sidebar";
import { useRepos } from "./hooks/useRepos";
import Ask from "./pages/Ask";
import Debug from "./pages/Debug";
import Explore from "./pages/Explore";
import History from "./pages/History";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import Repair from "./pages/Repair";
import Search from "./pages/Search";
import AISettings from "./pages/AISettings";
import Review from "./pages/Review";
import { api } from "./services/api";
import type { Ref, Settings } from "./types";

const TABS = ["Overview", "Ask", "Search", "Trace", "Impact", "Debug", "Review", "Repair", "History"];

export default function App() {
  const [signedIn, setSignedIn] = useState(!!sessionStorage.getItem("token"));
  const [id, setId] = useState<number>();
  const [tab, setTab] = useState("Overview");
  const [question, setQuestion] = useState("");
  const [symbols, setSymbols] = useState<Ref[]>([]);
  const [settings, setSettings] = useState<Settings>();
  const [showAI, setShowAI] = useState(false);
  const loadSettings = () => api<Settings>("/config").then(setSettings).catch(() => {});
  const { repos, refresh } = useRepos(signedIn);
  const repo = repos.find((r) => r.id === id) ?? repos.at(-1);
  const base = `/repos/${repo?.id}`;

  const signOut = () => { sessionStorage.removeItem("token"); setSignedIn(false); setId(undefined); setSymbols([]); };
  useEffect(() => {
    window.addEventListener("signed-out", signOut);
    return () => window.removeEventListener("signed-out", signOut);
  }, []);
  useEffect(() => {
    setSymbols([]);
    if (repo?.status !== "ready") return;
    api<Ref[]>(`${base}/symbols`).then(setSymbols).catch(() => {});
    loadSettings();
  }, [repo?.id, repo?.status]);

  if (!signedIn) return <Login onDone={() => setSignedIn(true)} />;
  const go = (next: string, q = "") => { setQuestion(q); setTab(next); };

  return (
    <div className="layout">
      <Sidebar repos={repos} active={repo?.id} onSignOut={signOut} onSettings={() => setShowAI(true)}
        onPick={(n) => { setId(n); go("Overview"); }}
        onAdded={(n) => { setId(n); go("Overview"); refresh(); }} />
      <main>
        {showAI && <AISettings onClose={() => setShowAI(false)} onChanged={loadSettings} />}
        {!repo ? (
          <div className="panel empty">
            <h1>Add a repository to begin</h1>
            <p>Paste a public GitHub link or upload a ZIP of a Python, Java, JavaScript or TypeScript project. RepoMind reads the code without running it. Include the .git folder in the ZIP to see change history.</p>
          </div>
        ) : <>
          <h1>{repo.name}</h1>
          {repo.status !== "ready" ? <Pipeline stage={repo.detail.stage} failed={repo.status === "failed"} error={repo.detail.error} /> : <>
            <nav className="tabs">{TABS.map((t) => <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => go(t)}>{t}</button>)}</nav>
            {/* Every tab stays mounted and is only hidden, so results survive switching tabs.
                Keyed by repository, so nothing carries over to another repository. */}
            <div key={repo.id}>
              <div hidden={tab !== "Overview"}><Overview repo={repo} settings={settings} go={go} onSettings={() => setShowAI(true)} base={base} /></div>
              <div hidden={tab !== "Ask"}><Ask key={question} base={base} initial={question} /></div>
              <div hidden={tab !== "Search"}><Search base={base} /></div>
              <div hidden={tab !== "Trace"}><Explore base={base} symbols={symbols} mode="trace" /></div>
              <div hidden={tab !== "Impact"}><Explore base={base} symbols={symbols} mode="impact" /></div>
              <div hidden={tab !== "Debug"}><Debug base={base} /></div>
              <div hidden={tab !== "Review"}><Review base={base} ai={!!settings?.ai} /></div>
              <div hidden={tab !== "History"}><History base={base} /></div>
              <div hidden={tab !== "Repair"}><Repair base={base} symbols={symbols} settings={settings} /></div>
            </div>
          </>}
        </>}
      </main>
    </div>
  );
}
