"""Apply an approved patch to a copy and run only the related tests."""
import shutil
import tempfile
from pathlib import Path

from . import sandbox
from .patch_manager import safe_file


def run_tests(root: Path, rel: str, old: str, new: str, test_files: list) -> dict:
    if not test_files:
        return {"status": "not_run", "output": "No related tests were found, so nothing is verified."}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "repo"
        shutil.copytree(root, work, symlinks=False, ignore_dangling_symlinks=True)
        target = safe_file(work, rel)
        target.write_text(target.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
        pytest_args = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "--",
                       *[f"./{t}" for t in test_files]]
        result = sandbox.run(work, tmp, pytest_args)
        return {**result, "tests": test_files} if "exit_code" in result else result
