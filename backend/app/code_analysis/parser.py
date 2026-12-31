"""Layer 1: turn Python source into structured facts using the built-in AST.

Nothing here executes the repository's code; it is only read and parsed.
"""
import ast
from pathlib import Path

from ..ingestion.file_filter import SKIP_DIRS
from .imports import collect_imports, module_name
from .symbols import HTTP_METHODS, MODEL_BASES, Call, Module, Symbol, dotted


def _const_str(node) -> str:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def _scan_body(fn, sym: Symbol):
    """Collect calls, references, local variable types and `return None` inside one function."""
    called = {id(n.func) for n in ast.walk(fn) if isinstance(n, ast.Call)}
    for node in ast.walk(fn):
        if isinstance(node, (ast.Name, ast.Attribute)) and id(node) not in called \
                and isinstance(node.ctx, ast.Load):
            name = dotted(node)  # e.g. a type annotation or a function passed as a value
            if name:
                sym.refs.append(Call(name, node.lineno))
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            # `OrderService().total()`: keep the constructor so it can still be resolved
            if not name and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Call):
                ctor = dotted(node.func.value.func)
                if ctor:
                    name = f"{ctor}().{node.func.attr}"
            if name:
                sym.calls.append(Call(name, node.lineno))
                last = name.split(".")[-1]
                if last in HTTP_METHODS and "client" in name.lower() and node.args:
                    url = _const_str(node.args[0])
                    if url:
                        sym.http_calls.append((last.upper(), url))
                # FastAPI dependency injection: Depends(get_db) is really a call to get_db
                if last == "Depends" and node.args and dotted(node.args[0]):
                    sym.calls.append(Call(dotted(node.args[0]), node.lineno))
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            ctor = dotted(node.value.func)
            for target in node.targets:
                if isinstance(target, ast.Name) and ctor:
                    sym.local_types[target.id] = ctor
        elif isinstance(node, ast.Return):
            v = node.value
            if v is None or (isinstance(v, ast.Constant) and v.value is None) or (
                    isinstance(v, ast.Call) and dotted(v.func).endswith(".get") and len(v.args) == 1):
                sym.returns_none.append(node.lineno)


def parse_repo(root: Path):
    """Return (modules, symbols, errors) for every .py file under root."""
    modules, symbols, errors = {}, {}, []
    for file in sorted(root.rglob("*.py")):
        rel = file.relative_to(root)
        if SKIP_DIRS & set(rel.parts) or file.is_symlink():
            continue
        try:
            text = file.read_text(encoding="utf-8")
            tree = ast.parse(text)
        except (SyntaxError, UnicodeDecodeError, ValueError) as exc:
            errors.append({"path": rel.as_posix(), "error": str(exc)})
            continue
        mod = Module(module_name(rel), rel.as_posix(), lines=text.splitlines())
        modules[mod.name] = mod
        mod.imports = collect_imports(tree, mod.name, file.name == "__init__.py")
        prefixes = {}  # router variable -> URL prefix

        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                ctor = dotted(node.value.func)
                for target in node.targets:
                    if isinstance(target, ast.Name) and ctor:
                        mod.var_types[target.id] = ctor
                        for kw in node.value.keywords:
                            if kw.arg == "prefix":
                                prefixes[target.id] = _const_str(kw.value)

        def add(node, qual, kind, cls=""):
            start = min([node.lineno] + [d.lineno for d in node.decorator_list])
            sym = Symbol(f"{mod.name}.{qual}", node.name, kind, mod.name, mod.path,
                         start, node.end_lineno, "\n".join(mod.lines[start - 1:node.end_lineno]),
                         ast.get_docstring(node) or "", cls)
            symbols[sym.id] = sym
            return sym

        def add_function(node, qual, kind, cls=""):
            sym = add(node, qual, kind, cls)
            _scan_body(node, sym)
            for dec in node.decorator_list:
                if isinstance(dec, ast.Call) and dec.args:
                    owner, _, method = dotted(dec.func).rpartition(".")
                    if method in HTTP_METHODS:
                        path = prefixes.get(owner, "") + _const_str(dec.args[0])
                        sym.route = f"{method.upper()} {path}"

        def visit(body, scope="", cls=""):
            for node in body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    add_function(node, scope + node.name, "method" if cls else "function", cls)
                elif isinstance(node, ast.ClassDef):
                    sym = add(node, scope + node.name, "class")
                    sym.bases = [dotted(b) for b in node.bases if dotted(b)]
                    for sub in ast.walk(node):
                        if isinstance(sub, ast.Assign) and isinstance(sub.value, ast.Call):
                            for t in sub.targets:
                                if dotted(t).startswith("self.") and dotted(sub.value.func):
                                    mod.attr_types[(sym.id, dotted(t)[5:])] = dotted(sub.value.func)
                    sym.is_model = bool({b.split(".")[-1] for b in sym.bases} & MODEL_BASES) or any(
                        dotted(d.func if isinstance(d, ast.Call) else d).endswith("dataclass")
                        for d in node.decorator_list)
                    visit(node.body, scope + node.name + ".", sym.id)

        visit(tree.body)

    # other languages
    from . import java_parser, js_parser
    for file in sorted(root.rglob("*")):
        rel = file.relative_to(root)
        suffix = file.suffix.lower()
        language = "java" if suffix == ".java" else "js" if suffix in js_parser.SUFFIXES else ""
        if not language or not file.is_file() or file.is_symlink() or SKIP_DIRS & set(rel.parts):
            continue
        if file.name.endswith((".min.js", ".d.ts", ".bundle.js")) or file.stat().st_size > 400_000:
            continue
        try:
            source = file.read_text(encoding="utf-8")
            if language == "java":
                java_parser.parse_java(root, rel.as_posix(), source, modules, symbols)
            else:
                js_parser.parse_js(rel.as_posix(), source, modules, symbols)
        except Exception as exc:  # one odd file must not stop the whole repository
            errors.append({"path": rel.as_posix(), "error": f"{type(exc).__name__}: {str(exc)[:100]}"})
    java_parser.finalize_java(modules, symbols)
    js_parser.finalize_js(modules, symbols)
    return modules, symbols, errors
