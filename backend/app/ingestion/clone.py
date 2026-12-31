"""Get source onto disk safely: an uploaded ZIP or a public GitHub repository."""
import re
import stat
import zipfile
from pathlib import Path

import httpx

from ..core import config
from .file_filter import excluded

GITHUB = re.compile(r"^https://github\.com/([A-Za-z0-9-]{1,39})/([A-Za-z0-9._-]{1,100}?)(?:\.git)?/?$")


def parse_github_url(url: str):
    found = GITHUB.match(url.strip())
    if not found or found.group(2) in (".", ".."):
        raise ValueError("Use a link like https://github.com/owner/repository")
    return found.group(1), found.group(2)


def download_github(url: str, dest: Path):
    """Fetch a snapshot of a PUBLIC repository. Only github.com hosts are contacted."""
    owner, name = parse_github_url(url)
    address = f"https://codeload.github.com/{owner}/{name}/zip/HEAD"
    try:
        _save(address, dest)
    except httpx.HTTPError as exc:
        code = getattr(getattr(exc, "response", None), "status_code", None)
        reason = f"GitHub answered {code}" if code else "could not connect"
        raise ValueError(f"Could not download the repository ({reason}). "
                         "Download the ZIP from GitHub and upload it instead.") from exc


def _save(address: str, dest: Path):
    with httpx.stream("GET", address, timeout=60) as response:
        if response.status_code == 404:
            raise ValueError("Repository not found. Only public repositories work.")
        response.raise_for_status()
        size = 0
        with dest.open("wb") as out:
            for block in response.iter_bytes():
                size += len(block)
                if size > config.MAX_DOWNLOAD_BYTES:
                    raise ValueError(f"Repository download is larger than {config.MAX_DOWNLOAD_BYTES // 2**20} MB. "
                                     "Remove datasets and model files, or upload a ZIP of just the code.")
                out.write(block)


GIT_ENTRY = re.compile(r"^(?P<root>(?:[^/]+/)?)\.git/(?P<rest>.+)$")


def _extract_git(zf, git_dest: Path):
    """Copy only object data and refs from an uploaded .git folder (never config, hooks or attributes)."""
    from ..services import history
    entries, total = [], 0
    for m in zf.infolist():
        found = GIT_ENTRY.match(m.filename)
        if found and not m.is_dir() and history.SAFE_GIT_PATH.match(found["rest"]) \
                and not stat.S_ISLNK(m.external_attr >> 16) and "alternates" not in found["rest"]:
            entries.append((m, found["rest"]))
            total += m.file_size
    if not entries or len(entries) > 30000 or total > 80 * 1024 * 1024:
        return
    for m, rest in entries:
        target = (git_dest / rest).resolve()
        if target.is_relative_to(git_dest.resolve()):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(m))
    history.prepare_extracted(git_dest)


def extract(zip_path: Path, dest: Path, git_dest: Path = None):
    with zipfile.ZipFile(zip_path) as zf:
        if git_dest is not None:
            _extract_git(zf, git_dest)
        everything = [m for m in zf.infolist() if not m.is_dir()]
        members = [m for m in everything if not excluded(m.filename) and m.file_size <= config.MAX_FILE_BYTES]
        if len(members) > config.MAX_FILES:
            raise ValueError("Too many files in ZIP")
        if sum(m.file_size for m in members) > config.MAX_UNZIPPED_BYTES:
            raise ValueError("ZIP expands to more than the size limit")
        dest.mkdir(parents=True, exist_ok=True)
        for m in members:
            target = (dest / m.filename).resolve()
            if not target.is_relative_to(dest.resolve()):
                raise ValueError("ZIP contains an unsafe path")
            if stat.S_ISLNK(m.external_attr >> 16):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(m))
    # GitHub ZIPs wrap everything in one folder: treat that folder as the root
    entries = list(dest.iterdir())
    if len(entries) == 1 and entries[0].is_dir() and not (entries[0] / "__init__.py").exists():
        for child in list(entries[0].iterdir()):
            child.rename(dest / child.name)
        entries[0].rmdir()
    return len(everything) - len(members)
