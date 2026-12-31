"""Run a Python command against a throwaway copy, isolated in Docker."""
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

from ..core import config


def _docker_ready():
    return subprocess.run(["docker", "image", "inspect", config.SANDBOX_IMAGE],
                          capture_output=True).returncode == 0


def run(work: Path, tmp: str, python_args: list) -> dict:
    name = f"repomind-{uuid.uuid4().hex[:8]}"
    if shutil.which("docker") and _docker_ready():
        # the sandbox runs as "nobody", so the throwaway copy must be world-readable
        for item in [Path(tmp), work, *work.rglob("*")]:
            item.chmod(0o755 if item.is_dir() else 0o644)
        cmd = ["docker", "run", "--rm", "--name", name, "--network", "none", "--read-only",
               "--tmpfs", "/tmp:rw,mode=1777", "--memory", "512m", "--cpus", "1", "--pids-limit", "128",
               "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
               "--user", "65534:65534", "-e", "PYTHONDONTWRITEBYTECODE=1",
               "-v", f"{work}:/repo:ro", "-w", "/repo", config.SANDBOX_IMAGE, "python", *python_args]
        runner, env = "docker", None
    elif config.ALLOW_UNSAFE_LOCAL_RUNNER:
        # NOT isolated: only for code you wrote yourself. Secrets are not passed on.
        cmd, runner = [sys.executable, *python_args], "local (NOT isolated)"
        # Windows cannot open sockets without SYSTEMROOT
        keep = {k: os.environ[k] for k in ("SYSTEMROOT", "TEMP", "TMP") if k in os.environ}
        env = {**keep, "PATH": os.defpath, "HOME": tmp, "PYTHONDONTWRITEBYTECODE": "1",
               "PYTHONIOENCODING": "utf-8"}
    else:
        return {"status": "not_run", "output": "Docker is unavailable, so tests were not run."}
    try:
        done = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=60)
    except subprocess.TimeoutExpired:
        if runner == "docker":
            subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        return {"status": "timeout", "output": "Tests exceeded 60 seconds.", "runner": runner}
    return {"status": "passed" if done.returncode == 0 else "failed", "exit_code": done.returncode,
            "output": (done.stdout + done.stderr)[-6000:], "runner": runner}
