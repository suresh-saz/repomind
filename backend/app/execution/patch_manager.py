"""Validate a proposed change and show it as a diff. The repository is not modified."""
import ast
import difflib
from pathlib import Path

from ..services import llm


def safe_file(root: Path, rel: str) -> Path:
    target = (root / rel).resolve()
    if not target.is_relative_to(root.resolve()) or not target.is_file():
        raise ValueError("File is not part of this repository")
    return target


def propose(root: Path, rel: str, old: str, new: str) -> str:
    """Validate an exact replacement and return a unified diff."""
    before = safe_file(root, rel).read_text(encoding="utf-8")
    if not old or before.count(old) != 1:
        raise ValueError("The text to replace must appear exactly once in the file")
    after = before.replace(old, new)
    if rel.endswith(".py"):
        try:
            ast.parse(after)
        except SyntaxError as exc:
            raise ValueError(f"Patch breaks Python syntax at line {exc.lineno}") from exc
    return "".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                        f"a/{rel}", f"b/{rel}"))


def suggest(symbol_source: str, problem: str) -> str:
    """Ask the model for a replacement of one function. Still needs approval."""
    if not llm.available():
        raise ValueError("No language model configured; edit the replacement by hand")
    reply = llm.complete(f"Problem: {problem}\n\nReturn ONLY the corrected version of this code, "
                         f"same indentation, no markdown:\n{symbol_source}")
    return reply.strip("\n").removeprefix("```python\n").removesuffix("\n```")
