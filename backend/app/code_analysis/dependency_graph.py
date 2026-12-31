"""The call graph plus imports, references and inheritance, and impact analysis."""
import re

from .call_graph import CodeGraph


class DependencyGraph(CodeGraph):
    def __init__(self, modules, symbols):
        super().__init__(modules, symbols)
        self._link_dependencies()

    def _link_dependencies(self):
        for sym in self.symbols.values():
            if sym.kind == "class":
                for base in sym.bases:
                    self._use(self._resolve_name(sym.module, base), sym.id, sym.start, "inherits")
            for ref in sym.refs:
                if not ref.name.startswith("self."):
                    self._use(self._resolve_name(sym.module, ref.name), sym.id, ref.line, "references")
        for mod in self.modules.values():
            for target in mod.extra.get("explicit", mod.imports).values():
                found = self._lookup(target) or self._lookup(target.rpartition(".")[0])
                if found and found != mod.name and (mod.name, found) not in self.imports:
                    self.imports.append((mod.name, found))

        self._link_implementations()

    def _link_implementations(self):
        """A call to an interface method may run any implementation. Add those edges, as guesses."""
        implementers = {}
        for sym in self.symbols.values():
            if sym.kind == "class":
                for base in sym.bases:
                    found = self._resolve_name(sym.module, base)
                    if found:
                        implementers.setdefault(found, []).append(sym.id)
        for caller, edges in list(self.out.items()):
            for callee, line, _ in list(edges):
                target = self.symbols[callee]
                owner = self.symbols.get(target.cls) if target.cls else None
                if owner and owner.tag == "interface" or (owner and owner.tag == "abstract"):
                    for impl in implementers.get(owner.id, []):
                        method = self._method(impl, target.name, fallback=False)
                        if method:
                            self._add(caller, method, line, "inferred")

    def _use(self, target, user, line, kind):
        if target and target != user and not any(u == user for u, _, _ in self.uses[target]) \
                and not any(c == target for c, _, _ in self.out.get(user, [])):
            self.uses[target].append((user, line, kind))

    def relations(self):
        """Every relationship as (type, source, target, line, confidence), for storage."""
        for a, edges in self.out.items():
            for b, line, conf in edges:
                yield "calls", a, b, line, conf
        for target, users in self.uses.items():
            for user, line, kind in users:
                yield kind, user, target, line, "resolved"
        for a, b in self.imports:
            yield "imports", a, b, 0, "resolved"

    def is_test(self, path):
        """Test files by language convention. A bare name like test_runner.py is not enough."""
        parts = path.split("/")
        name = parts[-1]
        if name.endswith(".java"):
            return "test" in parts[:-1] or any(s.path == path and s.tag == "test" for s in self.symbols.values())
        if name.endswith((".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs")):
            return bool(re.search(r"\.(test|spec)\.[jt]sx?$", name)) or "__tests__" in parts[:-1]
        if not (name.startswith("test_") or name.endswith("_test.py")):
            return False
        return "tests" in parts[:-1] or any(
            s.path == path and s.name.startswith("test_") for s in self.symbols.values())

    def impact(self, sid):
        affected = self.walk(sid, "up", 8)
        tests = [a for a in affected if self.is_test(a["path"])]
        code = [a for a in affected if not self.is_test(a["path"])]
        routes = sorted({a["route"] for a in [self.ref(sid), *code] if a["route"]})
        return {"target": self.ref(sid), "affected": code, "routes": routes, "tests": tests,
                "test_files": sorted({t["path"] for t in tests}),
                "note": "Static analysis: dynamic calls (getattr, plugins, reflection) can be missed. "
                        "No listed test does not prove the change is safe."}
