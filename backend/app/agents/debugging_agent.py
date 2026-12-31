"""Map a Python traceback onto the graph, keeping facts and guesses apart."""
import re

FRAME = re.compile(r'File "([^"]+)", line (\d+), in (\S+)')
JAVA_FRAME = re.compile(r"^\s*at ([\w.$]+)\.([\w$<>]+)\(([\w$]+\.java):(\d+)\)", re.M)
JS_FRAME = re.compile(r"^\s*at (?:async )?(?:([\w$.<>]+) )?\(?([^\s()]+\.[cm]?[jt]sx?):(\d+):\d+\)?", re.M)
JAVA_EXC = re.compile(r"^(?:Exception in thread \"[^\"]*\" |Caused by: )?([a-z][\w.]*\.[A-Z][\w$]*(?:Exception|Error)|[A-Z]\w*(?:Exception|Error))(?::\s*(.*))?$", re.M)
JS_EXC = re.compile(r"^(?:Uncaught )?((?:Type|Reference|Range|Syntax)Error|Error)(?::\s*(.*))?$", re.M)
EXC = re.compile(r"^([A-Za-z_][\w.]*(?:Error|Exception|Exit|Interrupt|Warning|NotFound))(?::\s*(.*))?$", re.M)

HINTS = {
    "KeyError": "A dictionary key may be missing. Check what builds the dictionary.",
    "AttributeError": "An object may not be what the code expects (often None).",
    "TypeError": "Arguments or operand types may not match. Compare callers with the signature.",
    "IndexError": "A sequence may be shorter than expected, possibly empty.",
    "ZeroDivisionError": "A divisor can be zero. Check inputs such as empty collections.",
    "ValueError": "A value has the right type but unacceptable content.",
    "NullPointerException": "Something is null. Check what returns null and whether the caller tests for it.",
    "IllegalArgumentException": "A method was given a value it rejects. Compare the caller's argument with the checks.",
    "IndexOutOfBoundsException": "A list or array is shorter than expected, possibly empty.",
    "ClassCastException": "An object is a different type than the code assumes.",
    "NoSuchElementException": "An empty Optional or iterator was read without checking.",
}


def _frames(trace, graph):
    """(path, line, function) for every frame, in any supported language, matched to repository files."""
    raw = [(p.replace("\\", "/"), int(n), f) for p, n, f in FRAME.findall(trace)]
    for cls, method, file, n in JAVA_FRAME.findall(trace):
        outer = cls.split("$")[0]
        raw.append((outer.replace(".", "/") + ".java", int(n), method))
    for func, path, n in JS_FRAME.findall(trace):
        raw.append((path.replace("\\", "/").removeprefix("file:///"), int(n), (func or "").split(".")[-1]))
    return raw


def analyse(trace: str, graph):
    facts, causes, frames = [], [], []
    for path, line, func in _frames(trace, graph):
        # longest repo path that the traceback path ends with
        matches = [m for m in graph.modules.values()
                   if path == m.path or path.endswith("/" + m.path) or m.path.endswith("/" + path)]
        if not matches:
            continue
        mod = max(matches, key=lambda m: len(m.path))
        inside = [s for s in graph.symbols.values()
                  if s.path == mod.path and s.start <= line <= s.end and s.kind != "class"]
        sym = min(inside, key=lambda s: s.end - s.start) if inside else None
        code = mod.lines[line - 1].strip() if 0 < line <= len(mod.lines) else ""
        frames.append({"path": mod.path, "line": line, "function": func, "code": code,
                       "symbol": sym.id if sym else None})
        if sym and (sym.name == func or not func or func in ("<anonymous>", "Object")):
            facts.append(f"{mod.path}:{line} is inside {sym.id}: `{code}`")
        elif sym and mod.lang != "python":
            facts.append(f"{mod.path}:{line} is inside {sym.id}: `{code}` (the trace calls it `{func}`)")
        else:
            facts.append(f"WARNING: {mod.path}:{line} does not fall inside `{func}`. "
                         "The traceback may come from a different version of the code.")

    found = EXC.findall(trace) or JAVA_EXC.findall(trace) or JS_EXC.findall(trace)
    error = {"type": found[-1][0], "message": found[-1][1]} if found else None
    if error:
        facts.append(f"The trace reports {error['type']}: {error['message']}")
        hint = HINTS.get(error["type"].split(".")[-1])
        if hint:
            causes.append(hint)

    last = next((f for f in reversed(frames) if f["symbol"]), None)
    callers = []
    if last:
        sid = last["symbol"]
        callers = graph.walk(sid, "up", 4)
        for callee, _, conf in graph.out.get(sid, []):
            target = graph.symbols[callee]
            if target.returns_none:
                where = ", ".join(f"{target.path}:{n}" for n in target.returns_none)
                empty = "null" if target.lang in ("java", "javascript", "typescript") else "None"
                facts.append(f"{sid} calls {callee}, which can return {empty} ({where}).")
                msg = (error or {}).get("message", "") + (error or {}).get("type", "")
                if error and re.search(r"NoneType|NullPointer|null|undefined", msg):
                    causes.insert(0, f"Likely: the {empty} returned by {callee} is used without a check "
                                     f"in {sid}. Not verified until reproduced.")
    if not frames:
        causes.append("No frame matched a file in this repository.")
    return {"error": error, "frames": frames, "verified_facts": facts,
            "possible_causes": causes, "callers": callers}
