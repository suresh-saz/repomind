"""Compare keyword, vector and hybrid search on code RepoMind's author did not write.

Run:  python evaluate.py
Uses the installed `click` and `httpx` packages. Questions avoid function names
where possible, which is where semantic embeddings should help.
"""
import importlib.util
import os
import tempfile
from pathlib import Path

os.environ["REPOMIND_DATA"] = tempfile.mkdtemp()  # never clashes with a running server

from app.core import config  # noqa: E402
from app.ingestion.analyzer import RepoIndex  # noqa: E402
from app.retrieval import embeddings  # noqa: E402

config.DATA_DIR.mkdir(parents=True, exist_ok=True)

GOLD = {
    "click": [
        ("ask the person at the terminal to type a value", "termui.prompt"),
        ("yes or no question before continuing", "termui.confirm"),
        ("show a progress indicator while looping", "termui.progressbar"),
        ("add colour and bold to text", "termui.style"),
        ("print a message to the console", "utils.echo"),
        ("open the user's text editor", "termui.edit"),
        ("find the folder where an application keeps its settings", "utils.get_app_dir"),
        ("turn a function into a command", "decorators.command"),
        ("wipe the terminal screen", "termui.clear"),
        ("wait until any key is hit", "termui.pause"),
    ],
    "httpx": [
        ("send a one-off request without creating a session", "_api.request"),
        ("download a response piece by piece", "_api.stream"),
        ("check whether the server answered with a failure code", "_models.Response.raise_for_status"),
        ("parse the body as structured data", "_models.Response.json"),
        ("login with username and password header", "_auth.BasicAuth._build_auth_header"),
        ("follow the server to a new location", "_client.Client._send_handling_redirects"),
        ("choose which proxy to use from environment variables", "_utils.get_environment_proxies"),
        ("build the multipart form body for file uploads", "_multipart.MultipartStream.iter_chunks"),
    ],
}


def rank(index, question, expected, mode):
    hits = index.search.search(question, 10, mode)
    return next((n for n, h in enumerate(hits, 1) if h.endswith(expected)), 0)


totals = {m: [0, 0, 0.0] for m in ("keyword", "vector", "hybrid")}
count = 0
for package, questions in GOLD.items():
    folder = Path(importlib.util.find_spec(package).origin).parent
    index = RepoIndex(f"eval_{package}", folder)
    for question, expected in questions:
        if not any(s.endswith(expected) for s in index.graph.symbols):
            print(f"skipped (not in your {package} version): {expected}")
            continue
        count += 1
        for mode, t in totals.items():
            r = rank(index, question, expected, mode)
            t[0] += r == 1
            t[1] += 0 < r <= 5
            t[2] += 1 / r if r else 0

print(f"\nembeddings: {embeddings.status['mode']}   questions: {count}")
print(f"{'search':10}{'hit@1':>8}{'hit@5':>8}{'MRR':>8}")
for mode, (h1, h5, mrr) in totals.items():
    print(f"{mode:10}{h1:>8}{h5:>8}{mrr / count:>8.2f}")
