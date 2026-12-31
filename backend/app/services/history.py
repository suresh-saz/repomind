"""Git history: which files change most, which fix bugs, and which change together.

The history comes from a .git folder inside an uploaded ZIP, or from a shallow clone of a public
GitHub repository. An uploaded .git folder is untrusted, so only its object data is used: its
config, hooks and attribute files are never copied, and git runs with a fresh config.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

BUGFIX = re.compile(r"\b(fix(es|ed|ing)?|bug(fix(es)?|s)?|hotfix|patch(ed|es)?|crash(es|ed)?|regression|issues?|errors?)\b", re.I)
MAX_COMMITS = 3000
SAFE_GIT_PATH = re.compile(r"^(objects/.+|refs/.+|packed-refs|HEAD)$")


def _git(git_dir: Path, *args, timeout=60):
    env = {"PATH": os.environ.get("PATH", os.defpath), "GIT_DIR": str(git_dir), "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0", "HOME": tempfile.gettempdir(),
           "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
    return subprocess.run(["git", "--no-pager", "-c", "core.fsmonitor=false", *args], env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout)


def prepare_extracted(git_dir: Path):
    """After copying objects and refs out of a ZIP, give the folder a safe config of our own."""
    (git_dir / "config").write_text("[core]\n\trepositoryformatversion = 0\n\tbare = true\n")


def clone_github(owner: str, name: str, git_dir: Path) -> str:
    """Shallow, blobless clone: commit and file names only, no file contents. Returns '' or a reason."""
    if not shutil.which("git"):
        return "git is not installed on the server"
    shutil.rmtree(git_dir, ignore_errors=True)
    try:
        done = subprocess.run(
            ["git", "clone", "--bare", "--filter=blob:none", "--depth", "500", "--no-tags",
             f"https://github.com/{owner}/{name}.git", str(git_dir)],
            capture_output=True, text=True, timeout=120,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_GLOBAL": os.devnull})
    except subprocess.TimeoutExpired:
        return "the history download took too long"
    if done.returncode != 0:
        shutil.rmtree(git_dir, ignore_errors=True)
        return "the history could not be downloaded"
    return ""


def build(repo_dir: Path, note: str = "") -> dict:
    """Read the git folder in repo_dir/git (if any) and write repo_dir/history.json."""
    git_dir, out = repo_dir / "git", repo_dir / "history.json"
    result = {"available": False, "reason": note or "No git history was included. Upload a ZIP that contains the .git folder."}
    if (git_dir / "HEAD").exists():
        if not shutil.which("git"):
            result["reason"] = "git is not installed on the server"
        else:
            try:
                log = _git(git_dir, "log", "--no-ext-diff", "--no-textconv", "--no-renames", "-n", str(MAX_COMMITS),
                           "--name-only", "--format=%x1e%H%x1f%an%x1f%at%x1f%s")
                result = summarise(log.stdout) if log.returncode == 0 and log.stdout.strip() else {
                    "available": False, "reason": "The git history could not be read"}
                result["shallow"] = (git_dir / "shallow").exists()
            except (subprocess.TimeoutExpired, OSError):
                result["reason"] = "Reading the git history took too long"
    out.write_text(json.dumps(result))
    return result


def summarise(log: str) -> dict:
    commits = []
    for block in log.split("\x1e")[1:]:
        head, *files = block.strip("\n").split("\n")
        sha, author, ts, subject = (head.split("\x1f") + ["", "", "", ""])[:4]
        commits.append({"author": author, "ts": int(ts or 0), "subject": subject, "files": [f for f in files if f]})
    if not commits:
        return {"available": False, "reason": "The repository has no commits"}
    newest = max(c["ts"] for c in commits)
    files = defaultdict(lambda: {"commits": 0, "authors": Counter(), "bugfixes": 0, "recent": 0, "last": 0})
    pairs = Counter()
    for c in commits:
        bug = bool(BUGFIX.search(c["subject"]))
        for f in c["files"]:
            s = files[f]
            s["commits"] += 1
            s["authors"][c["author"]] += 1
            s["bugfixes"] += bug
            s["recent"] += c["ts"] >= newest - 90 * 86400
            s["last"] = max(s["last"], c["ts"])
        if 2 <= len(c["files"]) <= 30:  # huge commits (renames, formatting) say nothing about coupling
            for i, a in enumerate(sorted(c["files"])):
                for b in sorted(c["files"])[i + 1:]:
                    pairs[(a, b)] += 1
    partners = defaultdict(list)
    for (a, b), n in pairs.items():
        if n >= 3:
            for x, y in ((a, b), (b, a)):
                if n / files[x]["commits"] >= 0.4:
                    partners[x].append([y, n])
    return {"available": True, "commits": len(commits), "authors": len({c["author"] for c in commits}),
            "newest": newest, "oldest": min(c["ts"] for c in commits),
            "files": {f: {"commits": s["commits"], "authors": len(s["authors"]), "top_author_share": round(max(s["authors"].values()) / s["commits"], 2),
                          "bugfixes": s["bugfixes"], "recent": s["recent"], "last": s["last"],
                          "partners": sorted(partners.get(f, []), key=lambda p: -p[1])[:5]} for f, s in files.items()}}


def read(repo_dir: Path) -> dict:
    try:
        return json.loads((repo_dir / "history.json").read_text())
    except (OSError, ValueError):
        return {"available": False, "reason": "No git history was included."}


def stats_for(history: dict, path: str):
    """File stats by repository path; also finds it when the project sits inside a bigger git repo."""
    files = history.get("files", {}) if history.get("available") else {}
    if path in files:
        return path, files[path]
    hits = [k for k in files if k.endswith("/" + path)]
    return (hits[0], files[hits[0]]) if len(hits) == 1 else ("", None)


def hot_files(history: dict, limit=12) -> list:
    if not history.get("available"):
        return []
    files = history["files"]
    top = max((s["commits"] for s in files.values()), default=1)
    rows = [{"path": p, "commits": s["commits"], "bugfixes": s["bugfixes"], "authors": s["authors"], "recent": s["recent"],
             "last": s["last"], "partners": s["partners"],
             "heat": round(0.6 * s["commits"] / top + 0.4 * min(1, s["bugfixes"] / 5), 2)} for p, s in files.items()]
    return sorted(rows, key=lambda r: -r["heat"])[:limit]
