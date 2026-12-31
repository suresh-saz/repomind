"""Layer 2: connect symbols into a call graph, then walk it.

Every edge carries a confidence:
  resolved  - followed through definitions/imports/constructors in the code
  inferred  - only one method in the repo has that name (a guess, labelled as one)
"""
from collections import defaultdict, deque

COMMON = {"get", "add", "set", "items", "keys", "values", "append", "update", "pop", "join",
          "split", "read", "write", "close", "open", "save", "delete", "create", "run", "execute",
          "commit", "query", "filter", "all", "first", "format", "strip", "count", "index"}


class CodeGraph:
    def __init__(self, modules, symbols):
        self.modules, self.symbols = modules, symbols
        self.out = defaultdict(list)  # caller -> [(callee, line, confidence)]
        self.inc = defaultdict(list)  # callee -> [(caller, line, confidence)]
        self.uses = defaultdict(list) # target -> [(user, line, "references" | "inherits")]
        self.imports = []             # (module, imported module or symbol)
        self.by_name = defaultdict(list)
        for s in symbols.values():
            self.by_name[s.name].append(s.id)
        self._build()

    def _lookup(self, target: str):
        """Find a symbol or module by dotted path, tolerating src/ style prefixes."""
        if target in self.symbols or target in self.modules:
            return target
        hits = [k for k in [*self.symbols, *self.modules] if k.endswith("." + target)]
        return hits[0] if len(hits) == 1 else None

    def _method(self, cls_id, name, seen=(), fallback=True):
        if f"{cls_id}.{name}" in self.symbols:
            return f"{cls_id}.{name}"
        cls = self.symbols.get(cls_id)
        for base in (cls.bases if cls else []):  # inherited methods
            b = self._resolve_name(cls.module, base)
            if b and b not in seen:
                found = self._method(b, name, (*seen, cls_id), fallback=False)
                if found:
                    return found
        # Spring Data repositories and Mongoose models get methods (findByName, findById) generated at run time
        if fallback and cls and cls.tag in ("repository", "model"):
            return cls_id
        return None

    def _resolve_name(self, module, name, depth=0):
        """Resolve a dotted name written inside `module` to a symbol id."""
        if depth > 4:
            return None
        mod = self.modules[module]
        head, _, rest = name.partition(".")
        if f"{module}.{head}" in self.symbols:
            current = f"{module}.{head}"
        elif head in mod.imports:
            target = mod.imports[head]
            current = self._lookup(target)
            if current is None:  # `from x import instance`
                owner, _, var = target.rpartition(".")
                owner = self._lookup(owner)
                if owner in self.modules and var in self.modules[owner].var_types:
                    cls = self._resolve_name(owner, self.modules[owner].var_types[var], depth + 1)
                    return self._method(cls, rest) if cls and rest else cls
                return None
        elif head in mod.var_types:
            cls = self._resolve_name(module, mod.var_types[head], depth + 1)
            return self._method(cls, rest) if cls and rest else None
        else:
            return None
        for part in filter(None, rest.split(".")):
            if f"{current}.{part}" in self.symbols or f"{current}.{part}" in self.modules:
                current = f"{current}.{part}"
            elif current in self.symbols and self.symbols[current].kind == "class":
                current = self._method(current, part)
            elif current in self.modules and part in self.modules[current].var_types:
                current = self._resolve_name(current, self.modules[current].var_types[part], depth + 1)
            else:
                return None
            if current is None:
                return None
        return current if current in self.symbols else None

    def _resolve_call(self, sym, name):
        if "()." in name:
            ctor, method = name.split("().", 1)
            cls = self._resolve_name(sym.module, ctor)
            if cls and self.symbols[cls].kind == "class":
                return self._method(cls, method), "resolved"
            return None, ""
        parts = name.split(".")
        if parts[0] == "self" and sym.cls:
            if len(parts) == 2:
                return self._method(sym.cls, parts[1]), "resolved"
            ctor = self.modules[sym.module].attr_types.get((sym.cls, parts[1]))
            if ctor and len(parts) == 3:
                cls = self._resolve_name(sym.module, ctor)
                if cls:
                    return self._method(cls, parts[2]), "resolved"
        elif parts[0] in sym.local_types and len(parts) == 2:
            cls = self._resolve_name(sym.module, sym.local_types[parts[0]])
            if cls:
                return self._method(cls, parts[1]), "resolved"
        else:
            found = self._resolve_name(sym.module, name)
            if found:
                return found, "resolved"
        last = parts[-1]
        hits = [i for i in self.by_name.get(last, []) if self.symbols[i].kind == "method"]
        if len(parts) > 1 and len(hits) == 1 and last not in COMMON:
            return hits[0], "inferred"
        return None, ""

    def _add(self, a, b, line, conf):
        if a != b and not any(c == b for c, _, _ in self.out[a]):
            self.out[a].append((b, line, conf))
            self.inc[b].append((a, line, conf))

    def _build(self):
        routes = [(s.route.split(" ", 1), s.id) for s in self.symbols.values() if s.route]
        for sym in list(self.symbols.values()):
            for call in sym.calls:
                target, conf = self._resolve_call(sym, call.name)
                if target:
                    self._add(sym.id, target, call.line, conf)
            for method, url in sym.http_calls:  # test -> route handler over HTTP
                for (m, path), handler in routes:
                    a, b = url.split("?")[0].strip("/").split("/"), path.strip("/").split("/")
                    wild = lambda seg: seg.startswith(("{", ":"))  # {id} and :id match any value
                    if m == method and len(a) == len(b) and all(
                            wild(x) or wild(y) or x == y for x, y in zip(a, b)):
                        self._add(sym.id, handler, sym.start, "inferred")

    # ---------- queries ----------
    def ref(self, sid):
        s = self.symbols[sid]
        return {"id": sid, "kind": s.kind, "path": s.path, "start": s.start, "end": s.end,
                "route": s.route,
                "model": s.is_model, "tag": s.tag, "lang": s.lang}

    def walk(self, start, direction="down", max_depth=5):
        """Breadth-first walk. down = what this calls; up = who depends on it."""
        starts = [start] + [i for i, s in self.symbols.items() if s.cls == start]
        seen, queue, steps = set(starts), deque((s, 0, "resolved") for s in starts), []
        while queue:
            node, depth, path_conf = queue.popleft()
            if depth >= max_depth:
                continue
            if direction == "down":
                links = [(o, l, c, "calls") for o, l, c in self.out.get(node, [])]
            else:
                links = [(o, l, c, "calls") for o, l, c in self.inc.get(node, [])]
                links += [(o, l, "resolved", kind) for o, l, kind in self.uses.get(node, [])]
            for other, line, conf, relation in links:
                if other in seen:
                    continue
                seen.add(other)
                # one guessed link makes the whole chain a guess
                chain = "inferred" if "inferred" in (conf, path_conf) else "resolved"
                caller = node if direction == "down" else other
                steps.append({**self.ref(other), "via": node, "depth": depth + 1,
                              "confidence": chain, "relation": relation,
                              "call_site": f"{self.symbols[caller].path}:{line}"})
                queue.append((other, depth + 1, chain))
        return steps
