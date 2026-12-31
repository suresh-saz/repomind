"""Review a unified diff against the repository graph. Facts come from the graph; the model only summarises them."""
import re

from . import risk

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


def parse_diff(text: str) -> dict:
    """{path: [(first_line, last_line)]} for the new side of each hunk."""
    files, path = {}, None
    for line in text.splitlines():
        if line.startswith("+++ "):
            name = line[4:].split("\t")[0].strip()
            path = None if name == "/dev/null" else re.sub(r"^[ab]/", "", name)
            if path:
                files.setdefault(path, [])
        elif line.startswith("--- ") and not path:
            continue
        elif path and (m := HUNK.match(line)):
            start, count = int(m.group(1)), int(m.group(2) or 1)
            files[path].append((start, start + max(count, 1) - 1))
    return files


def _match(graph_paths, path):
    return next((p for p in graph_paths if p == path or p.endswith("/" + path) or path.endswith("/" + p)), None)


def review(diff: str, graph, history: dict) -> dict:
    files = parse_diff(diff)
    if not files:
        raise ValueError("No changed files found. Paste a unified diff, for example the output of git diff.")
    paths = {s.path for s in graph.symbols.values()}
    changed, unknown = {}, []
    for path, ranges in files.items():
        known = _match(paths, path)
        if not known:
            unknown.append(path)
            continue
        for sid, s in graph.symbols.items():
            if s.path == known and s.kind != "class" and any(a <= s.end and b >= s.start for a, b in ranges):
                changed[sid] = known
        if not any(p == known for p in changed.values()):  # edits outside any function: use the classes
            for sid, s in graph.symbols.items():
                if s.path == known and any(a <= s.end and b >= s.start for a, b in ranges):
                    changed[sid] = known
    symbols = []
    for sid in changed:
        a, imp = risk.assess(sid, graph, history), graph.impact(sid)
        symbols.append({"id": sid, "path": graph.symbols[sid].path, "score": a["score"], "level": a["level"],
                        "affected": len(imp["affected"]), "routes": imp["routes"], "test_files": imp["test_files"],
                        "top_factor": max(a["factors"], key=lambda f: f["weight"] * f["value"])["detail"] if a["factors"] else ""})
    symbols.sort(key=lambda x: -x["score"])
    findings = []
    for s in symbols:
        if not s["test_files"] and not graph.is_test(s["path"]):
            findings.append(f"{s['id']} changed and no test reaches it.")
        if s["routes"]:
            findings.append(f"{s['id']} is behind {', '.join(s['routes'][:3])}, so users can notice a break.")
        if s["level"] == "high":
            findings.append(f"{s['id']} has high change risk ({s['score']}/100): {s['top_factor']}.")
    if unknown:
        findings.append(f"Not in the indexed repository, so not analysed: {', '.join(unknown[:5])}.")
    if not symbols and not unknown:
        findings.append("The changed lines are outside any function or class (imports, constants or comments).")
    tests_to_run = sorted({t for s in symbols for t in s["test_files"]})
    level = max((s["level"] for s in symbols), key=["low", "medium", "high"].index, default="low")
    return {"files": list(files), "symbols": symbols, "findings": findings, "tests_to_run": tests_to_run, "level": level,
            "note": "Static analysis of the diff against the indexed code. It does not judge whether the change is correct."}


def evidence(result: dict) -> str:
    lines = [f"[E{i}] {f}" for i, f in enumerate(result["findings"], 1)]
    n = len(lines)
    if result["tests_to_run"]:
        lines.append(f"[E{n + 1}] Tests that reach the changed code: {', '.join(result['tests_to_run'][:8])}.")
    return "\n".join(lines)
