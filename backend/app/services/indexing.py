"""Background indexing job and the in-memory cache of ready repositories."""
import shutil
import threading

from ..core import config
from ..ingestion import clone
from ..ingestion.analyzer import RepoIndex
from ..repositories import repos
from . import history

CACHE: dict[int, RepoIndex] = {}
_lock = threading.Lock()


def repo_dir(repo_id):
    return config.DATA_DIR / "repos" / str(repo_id)


def index_job(repo_id, url=""):
    stage = "fetch"

    def report(name, **extra):
        nonlocal stage
        stage = name
        repos.set_status(repo_id, "indexing", {"stage": name, **extra})

    try:
        archive = repo_dir(repo_id) / "upload.zip"
        report("fetch")
        if url:
            clone.download_github(url, archive)
        report("filter")
        root = repo_dir(repo_id) / "src"
        ignored = clone.extract(archive, root, repo_dir(repo_id) / "git")
        note = ""
        if url and not (repo_dir(repo_id) / "git" / "HEAD").exists():
            owner, name = clone.parse_github_url(url)
            note = history.clone_github(owner, name, repo_dir(repo_id) / "git")
            note = f"Could not get the git history ({note})." if note else ""
        history.build(repo_dir(repo_id), note)
        index = RepoIndex(repo_id, root, report)
        index.history = history.read(repo_dir(repo_id))
        if not index.graph.modules:
            raise ValueError("No Python, Java, JavaScript or TypeScript files found. Other languages are not supported yet.")
        report("store")
        index.save(repo_id)
        CACHE[repo_id] = index
        repos.set_status(repo_id, "ready", {**index.stats(), "ignored": ignored})
    except Exception as exc:
        repos.set_status(repo_id, "failed", {"stage": stage, "error": str(exc)[:300]})


def new_repo(user_id, name):
    repo_id = repos.create(user_id, name)
    shutil.rmtree(repo_dir(repo_id), ignore_errors=True)
    repo_dir(repo_id).mkdir(parents=True)
    return repo_id


def load(repo_id) -> RepoIndex:
    with _lock:  # rebuild after a server restart
        if repo_id not in CACHE:
            CACHE[repo_id] = RepoIndex(repo_id, repo_dir(repo_id) / "src")
            CACHE[repo_id].history = history.read(repo_dir(repo_id))
    return CACHE[repo_id]
