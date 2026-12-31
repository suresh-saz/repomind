"""JavaScript and TypeScript support: functions, classes, React components, Express and Nest routes,
imports and require(), Mongoose models and Jest/Vitest tests.

Facts go into the same Symbol/Module structures as the Python parser, so the call graph, trace,
impact and search work unchanged. Module name = file path with slashes turned into dots.
"""
import posixpath
import re

import tree_sitter_javascript
import tree_sitter_typescript

from .symbols import Call, Module, Symbol
from .ts_util import end_line, line, make_parser, text, verb_path, walk

SUFFIXES = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}
PARSERS = {"js": make_parser(tree_sitter_javascript.language()),
           "ts": make_parser(tree_sitter_typescript.language_typescript()),
           "tsx": make_parser(tree_sitter_typescript.language_tsx())}
VERBS = {"get", "post", "put", "patch", "delete"}
NEST = {"Get": "GET", "Post": "POST", "Put": "PUT", "Patch": "PATCH", "Delete": "DELETE"}
TEST_BLOCKS = {"describe", "context", "suite"}
TEST_CASES = {"it", "test"}
FUNCTION_NODES = {"arrow_function", "function_expression", "function", "generator_function"}
ENTRY = [".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"]


def string_value(node) -> str:
    """Text of a string or template literal; `${x}` becomes `{x}`. '' for anything else."""
    if node is None:
        return ""
    if node.type == "string":
        return "".join(text(c) for c in node.children if c.type == "string_fragment")
    if node.type == "template_string":
        out = ""
        for c in node.children:
            if c.type == "string_fragment":
                out += text(c)
            elif c.type == "template_substitution":
                out += "{" + (text(c.children[1]) if len(c.children) > 2 else "x").split(".")[-1] + "}"
        return out
    return ""


def chain(node) -> str:
    """`this.repo.save` -> self.repo.save; `new Foo().bar` -> Foo().bar; '' if it cannot be named."""
    if node is None:
        return ""
    t = node.type
    if t == "identifier":
        return text(node)
    if t in ("this", "super"):
        return "self"
    if t in ("parenthesized_expression", "await_expression", "non_null_expression", "as_expression"):
        inner = next((c for c in node.children if c.is_named and c.type != "type_annotation"), None)
        return chain(inner)
    if t == "member_expression":
        obj, prop = node.child_by_field_name("object"), node.child_by_field_name("property")
        if obj is not None and obj.type == "new_expression":
            return f"{chain(obj.child_by_field_name('constructor'))}().{text(prop)}"
        head = chain(obj)
        return f"{head}.{text(prop)}" if head and prop is not None else ""
    return ""


def module_id(rel: str):
    stem = posixpath.splitext(rel)[0]
    parts = stem.split("/")
    if parts[-1] == "index" and len(parts) > 1:
        parts.pop()
    return ".".join(p.replace(".", "_").replace("-", "_") for p in parts), stem


def _slug(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_")[:40] or "x"


def _decorators(node, before=()):
    """[(name, string args)] for a node's own decorators plus those listed just before it."""
    out = []
    for d in [*before, *(c for c in node.children if c.type == "decorator")]:
        call = next((c for c in d.children if c.type == "call_expression"), None)
        ident = next((c for c in d.children if c.type == "identifier"), None)
        if call is not None:
            args = call.child_by_field_name("arguments")
            out.append((text(call.child_by_field_name("function")), [string_value(a) for a in (args.named_children if args else []) if a.type == "string"]))
        elif ident is not None:
            out.append((text(ident), []))
    return out


def parse_js(rel: str, source: str, modules: dict, symbols: dict):
    suffix = posixpath.splitext(rel)[1].lower()
    kind = "tsx" if suffix == ".tsx" else "ts" if suffix == ".ts" else "js"
    tree = PARSERS[kind].parse(source.encode("utf-8"))
    lines = source.splitlines()
    name, stem = module_id(rel)
    mod = Module(name, rel, lines=lines, lang="typescript" if kind != "js" else "javascript")
    mod.extra.update(stem=stem, raw_imports=[], default="", export_names={}, reexports=[], stars=[], mounts=[])
    modules[name] = mod

    def add(node, sym_name, sym_kind, cls="", sid=None):
        sid = sid or (f"{name}.{sym_name}" if not cls else f"{cls}.{sym_name}")
        base, n = sid, 2
        while sid in symbols:
            sid, n = f"{base}~{n}", n + 1
        sym = Symbol(sid, sym_name, sym_kind, name, rel, line(node), end_line(node),
                     "\n".join(lines[line(node) - 1:end_line(node)]), "", cls, lang=mod.lang)
        symbols[sid] = sym
        return sym

    # ---------- bodies ----------
    def scan(sym, body, params, fields=None):
        """Calls, references, local types and `return null` inside one function."""
        fields = fields or {}
        if params is not None:
            for p in params.children:
                pn = p.child_by_field_name("pattern") or (p if p.type == "identifier" else None)
                if pn is not None and pn.type == "identifier":
                    ann = next((c for c in p.children if c.type == "type_annotation"), None)
                    ty = next((text(t) for t in (walk(ann) if ann is not None else []) if t.type == "type_identifier"), "")
                    if ty:
                        sym.local_types[text(pn)] = ty
        jsx = False
        for n in walk(body):
            t = n.type
            if t == "call_expression":
                fn = n.child_by_field_name("function")
                target = chain(fn)
                if target:
                    sym.calls.append(Call(target, line(n)))
                args = n.child_by_field_name("arguments")
                arg_nodes = args.named_children if args is not None else []
                prop = text(fn.child_by_field_name("property")) if fn is not None and fn.type == "member_expression" else ""
                first = string_value(arg_nodes[0]) if arg_nodes else ""
                if prop in VERBS and first.startswith("/"):
                    sym.http_calls.append((prop.upper(), first))
                elif target == "fetch" and first.startswith("/"):
                    opts = text(arg_nodes[1]) if len(arg_nodes) > 1 else ""
                    found = re.search(r"method\s*:\s*['\"](\w+)", opts)
                    sym.http_calls.append(((found.group(1) if found else "GET").upper(), first))
                for a in arg_nodes:  # callbacks passed by name
                    if a.type in ("identifier", "member_expression") and chain(a):
                        sym.refs.append(Call(chain(a), line(a)))
            elif t == "new_expression":
                ctor = chain(n.child_by_field_name("constructor"))
                if ctor:
                    sym.calls.append(Call(ctor, line(n)))
                    parent = n.parent
                    if parent.type == "variable_declarator" and parent.child_by_field_name("name").type == "identifier":
                        sym.local_types[text(parent.child_by_field_name("name"))] = ctor
            elif t in ("jsx_opening_element", "jsx_self_closing_element"):
                jsx = True
                tag = chain(n.child_by_field_name("name"))
                if tag and tag[0].isupper():
                    sym.calls.append(Call(tag, line(n)))
            elif t == "variable_declarator":
                ann = next((c for c in n.children if c.type == "type_annotation"), None)
                nm = n.child_by_field_name("name")
                if ann is not None and nm is not None and nm.type == "identifier":
                    ty = next((text(x) for x in walk(ann) if x.type == "type_identifier"), "")
                    if ty:
                        sym.local_types[text(nm)] = ty
            elif t == "type_identifier":
                sym.refs.append(Call(text(n), line(n)))
            elif t == "assignment_expression" and sym.cls:
                left = n.child_by_field_name("left")
                right = n.child_by_field_name("right")
                if left is not None and left.type == "member_expression" and chain(left).startswith("self.") \
                        and chain(left).count(".") == 1 and right is not None:
                    attr = chain(left)[5:]
                    if right.type == "new_expression":
                        mod.attr_types[(sym.cls, attr)] = chain(right.child_by_field_name("constructor"))
                    elif right.type == "identifier" and text(right) in sym.local_types:
                        mod.attr_types[(sym.cls, attr)] = sym.local_types[text(right)]
            elif t == "return_statement":
                value = next((c for c in n.children if c.is_named), None)
                if value is not None and (value.type == "null" or text(value) == "undefined"):
                    sym.returns_none.append(line(n))
        if jsx and sym.name[:1].isupper():
            sym.tag = "component"
        elif sym.name.startswith("use") and sym.name[3:4].isupper():
            sym.tag = "hook"

    def function_symbol(node, value, sym_name, cls="", fields=None, sid=None):
        """`node` gives the source range; `value` is the function node with parameters and body."""
        sym = add(node, sym_name, "method" if cls else "function", cls, sid)
        body = value.child_by_field_name("body")
        scan(sym, body if body is not None else value, value.child_by_field_name("parameters"), fields)
        return sym

    # ---------- classes ----------
    def class_symbol(node, decs, sym_name=None):
        cname = sym_name or text(node.child_by_field_name("name"))
        sym = add(node, cname, "class")
        names = {d for d, _ in decs}
        prefix = next((a[0] for d, a in decs if d == "Controller" and a), "")
        if "Controller" in names:
            sym.tag = "controller"
        elif "Injectable" in names:
            sym.tag = "service"
        elif names & {"Entity", "Schema", "Table"}:
            sym.tag, sym.is_model = "entity", True
        for h in (c for c in node.children if c.type == "class_heritage"):
            for clause in h.children:
                if clause.type == "extends_clause":
                    sym.bases += [chain(c) or text(c) for c in clause.children if c.is_named and c.type != "type_arguments"][:1]
                elif clause.type == "implements_clause":
                    sym.bases += [text(c) for c in clause.children if c.type == "type_identifier"]
                elif clause.type not in ("extends", "implements"):  # plain JS: class_heritage > extends + expression
                    sym.bases.append(chain(clause) or text(clause))
        if {b.split(".")[-1] for b in sym.bases} & {"Model", "Document", "BaseEntity"}:
            sym.is_model = True
        body = node.child_by_field_name("body")
        members, pending, fields = [], [], {}
        for c in (body.children if body is not None else []):
            if c.type == "decorator":
                pending.append(c)
                continue
            if c.is_named and c.type not in ("comment",):
                members.append((c, pending))
                pending = []
        for m, _ in members:  # field types first, so methods can use them
            if m.type in ("public_field_definition", "field_definition"):
                fname = text(m.child_by_field_name("name") or m.child_by_field_name("property"))
                ann = next((c for c in m.children if c.type == "type_annotation"), None)
                val = m.child_by_field_name("value")
                ty = next((text(t) for t in (walk(ann) if ann is not None else []) if t.type == "type_identifier"), "")
                if val is not None and val.type == "new_expression":
                    ty = chain(val.child_by_field_name("constructor")) or ty
                if ty:
                    mod.attr_types[(sym.id, fname)] = ty
                    fields[fname] = ty
            elif m.type == "method_definition" and text(m.child_by_field_name("name")) == "constructor":
                for p in m.child_by_field_name("parameters").children:
                    if p.type in ("required_parameter", "optional_parameter") and any(
                            c.type in ("accessibility_modifier", "readonly") for c in p.children):
                        pn = text(p.child_by_field_name("pattern"))
                        ty = next((text(t) for t in walk(p) if t.type == "type_identifier"), "")
                        if ty:
                            mod.attr_types[(sym.id, pn)] = ty
                            fields[pn] = ty
        for m, before in members:
            if m.type == "method_definition":
                mname = text(m.child_by_field_name("name"))
                msym = function_symbol(m, m, mname, sym.id, fields)
                if mname == "constructor":
                    msym.tag = "constructor"
                for d, a in _decorators(m, before):
                    if d in NEST:
                        msym.route = f"{NEST[d]} {verb_path(prefix, a[0] if a else '')}"
            elif m.type in ("public_field_definition", "field_definition"):
                val = m.child_by_field_name("value")
                if val is not None and val.type in FUNCTION_NODES:  # handle = async (req, res) => {}
                    function_symbol(m, val, text(m.child_by_field_name("name") or m.child_by_field_name("property")), sym.id, fields)
        return sym

    # ---------- routes and tests ----------
    def handler_calls(sym, arg_nodes):
        for a in arg_nodes:
            c = chain(a)
            if a.type in ("identifier", "member_expression") and c:
                sym.calls.append(Call(c, line(a)))
            elif a.type in FUNCTION_NODES:
                scan(sym, a.child_by_field_name("body") or a, a.child_by_field_name("parameters"))

    def route_symbol(stmt, verb, path, arg_nodes):
        sym = add(stmt, f"{verb.upper()} {path}", "function", sid=f"{name}.route_{verb.upper()}_{_slug(path)}")
        sym.route, sym.tag = f"{verb.upper()} {path}", "route"
        handler_calls(sym, arg_nodes)

    def statement_call(stmt, call):
        fn = call.child_by_field_name("function")
        args = call.child_by_field_name("arguments")
        arg_nodes = args.named_children if args is not None else []
        if fn is None:
            return
        head = text(fn.child_by_field_name("object")) if fn.type == "member_expression" and fn.child_by_field_name("object").type == "identifier" else ""
        fname = text(fn) if fn.type == "identifier" else head
        # tests
        if fname in TEST_BLOCKS | TEST_CASES:
            title = string_value(arg_nodes[0]) if arg_nodes else ""
            cb = next((a for a in reversed(arg_nodes) if a.type in FUNCTION_NODES), None)
            if cb is None:
                return
            if fname in TEST_BLOCKS:
                body = cb.child_by_field_name("body")
                for s in (body.named_children if body is not None and body.type == "statement_block" else []):
                    visit_stmt(s)
            else:
                sym = add(stmt, title or "test", "function", sid=f"{name}.test_{_slug(title)}")
                sym.tag = "test"
                scan(sym, cb.child_by_field_name("body") or cb, cb.child_by_field_name("parameters"))
            return
        if fn.type != "member_expression":
            return
        prop = text(fn.child_by_field_name("property"))
        obj = fn.child_by_field_name("object")
        if prop == "use":
            prefix = string_value(arg_nodes[0]) if arg_nodes and arg_nodes[0].type in ("string", "template_string") else ""
            for a in arg_nodes:
                if a.type == "identifier":
                    mod.extra["mounts"].append((prefix, "alias", text(a)))
                elif a.type == "call_expression" and text(a.child_by_field_name("function")) == "require":
                    spec = string_value(next(iter((a.child_by_field_name("arguments") or a).named_children), None))
                    mod.extra["mounts"].append((prefix, "spec", spec))
            return
        if prop in VERBS | {"all"} and arg_nodes:
            path = string_value(arg_nodes[0])
            if path.startswith("/") and any(a.type in ("identifier", "member_expression", *FUNCTION_NODES) for a in arg_nodes[1:]):
                route_symbol(stmt, prop if prop != "all" else "get", path, arg_nodes[1:])
                return
        if prop in VERBS and obj is not None and obj.type == "call_expression":  # router.route('/x').get(h).post(h)
            pairs, cur = [], call
            while cur is not None and cur.type == "call_expression":
                f = cur.child_by_field_name("function")
                if f is None or f.type != "member_expression":
                    break
                p = text(f.child_by_field_name("property"))
                a = cur.child_by_field_name("arguments")
                if p == "route":
                    path = string_value((a.named_children if a else [None])[0])
                    for verb, hargs in pairs:
                        route_symbol(stmt, verb, path, hargs)
                    return
                pairs.append((p, a.named_children if a else []))
                cur = f.child_by_field_name("object")

    # ---------- statements ----------
    def declarator(decl_node, d):
        nm, val = d.child_by_field_name("name"), d.child_by_field_name("value")
        if nm is None or val is None:
            return ""
        if val.type == "call_expression" and text(val.child_by_field_name("function")) == "require":
            spec = string_value(next(iter((val.child_by_field_name("arguments") or val).named_children), None))
            if nm.type == "identifier":
                mod.extra["raw_imports"].append((text(nm), "require", spec, ""))
            else:
                for p in nm.children:
                    if p.type == "shorthand_property_identifier_pattern":
                        mod.extra["raw_imports"].append((text(p), "named", spec, text(p)))
                    elif p.type == "pair_pattern":
                        mod.extra["raw_imports"].append((text(p.child_by_field_name("value")), "named", spec, text(p.child_by_field_name("key"))))
            return ""
        if nm.type != "identifier":
            return ""
        vname = text(nm)
        if val.type in FUNCTION_NODES:
            function_symbol(decl_node, val, vname)
            return vname
        if val.type == "new_expression":
            ctor = chain(val.child_by_field_name("constructor"))
            if ctor.endswith("Schema"):
                sym = add(decl_node, vname, "class")
                sym.is_model, sym.tag = True, "schema"
                return vname
            if ctor:
                mod.var_types[vname] = ctor
                return ""
        if val.type == "call_expression":
            fn = chain(val.child_by_field_name("function"))
            if fn.endswith(".model") or fn.endswith(".define") or fn == "model":
                sym = add(decl_node, vname, "class")
                sym.is_model, sym.tag = True, "model"
                return vname
        return ""

    def visit_decl(node, decs, before=()):
        t = node.type
        if t in ("function_declaration", "generator_function_declaration"):
            n = text(node.child_by_field_name("name"))
            function_symbol(node, node, n)
            return n
        if t in ("class_declaration", "abstract_class_declaration"):
            return class_symbol(node, decs or _decorators(node, before)).name
        if t in ("lexical_declaration", "variable_declaration"):
            found = ""
            for d in (c for c in node.children if c.type == "variable_declarator"):
                found = declarator(node, d) or found
            return found
        if t in ("interface_declaration", "type_alias_declaration", "enum_declaration"):
            sym = add(node, text(node.child_by_field_name("name")), "class")
            sym.tag = {"interface_declaration": "interface", "type_alias_declaration": "type", "enum_declaration": "enum"}[t]
            sym.refs += [Call(text(x), line(x)) for x in walk(node) if x.type == "type_identifier" and x.parent.type != "interface_declaration"]
            return sym.name
        return ""

    def visit_stmt(node, before=()):
        t = node.type
        if t == "import_statement":
            spec = string_value(node.child_by_field_name("source"))
            clause = next((c for c in node.children if c.type == "import_clause"), None)
            for part in (clause.children if clause is not None else []):
                if part.type == "identifier":
                    mod.extra["raw_imports"].append((text(part), "default", spec, ""))
                elif part.type == "namespace_import":
                    mod.extra["raw_imports"].append((text(part.children[-1]), "namespace", spec, ""))
                elif part.type == "named_imports":
                    for s in (c for c in part.children if c.type == "import_specifier"):
                        orig = text(s.child_by_field_name("name"))
                        mod.extra["raw_imports"].append((text(s.child_by_field_name("alias")) or orig, "named", spec, orig))
        elif t == "export_statement":
            decs = _decorators(node, before)
            source_node = node.child_by_field_name("source")
            clause = next((c for c in node.children if c.type == "export_clause"), None)
            if source_node is not None:
                spec = string_value(source_node)
                if clause is None:
                    mod.extra["stars"].append(spec)
                else:
                    for s in (c for c in clause.children if c.type == "export_specifier"):
                        orig = text(s.child_by_field_name("name"))
                        mod.extra["reexports"].append((text(s.child_by_field_name("alias")) or orig, orig, spec))
                return
            if clause is not None:
                for s in (c for c in clause.children if c.type == "export_specifier"):
                    orig = text(s.child_by_field_name("name"))
                    alias = text(s.child_by_field_name("alias")) or orig
                    mod.extra["export_names"][alias] = orig
                    if alias == "default":
                        mod.extra["default"] = orig
                return
            is_default = any(c.type == "default" for c in node.children)
            decl, value = node.child_by_field_name("declaration"), node.child_by_field_name("value")
            if decl is not None:
                n = visit_decl(decl, decs)
                if is_default and n:
                    mod.extra["default"] = n
            elif value is not None and is_default:
                if value.type == "identifier":
                    mod.extra["default"] = text(value)
                elif value.type in FUNCTION_NODES:
                    function_symbol(node, value, "default")
                    mod.extra["default"] = "default"
                elif value.type == "class":
                    class_symbol(value, decs, "default")
                    mod.extra["default"] = "default"
        elif t == "expression_statement":
            expr = node.children[0]
            if expr.type == "await_expression":
                expr = next((c for c in expr.children if c.type == "call_expression"), expr)
            if expr.type == "call_expression":
                statement_call(node, expr)
            elif expr.type == "assignment_expression":  # CommonJS exports
                left, right = chain(expr.child_by_field_name("left")), expr.child_by_field_name("right")
                if left == "module.exports" and right is not None:
                    if right.type == "identifier":
                        mod.extra["default"] = text(right)
                    elif right.type == "object":
                        for p in right.named_children:
                            if p.type == "shorthand_property_identifier":
                                mod.extra["export_names"][text(p)] = text(p)
                            elif p.type == "pair":
                                v = p.child_by_field_name("value")
                                if v is not None and v.type == "identifier":
                                    mod.extra["export_names"][text(p.child_by_field_name("key"))] = text(v)
                    elif right.type in FUNCTION_NODES:
                        own = right.child_by_field_name("name")
                        function_symbol(node, right, text(own) if own is not None else "default")
                        mod.extra["default"] = text(own) if own is not None else "default"
                    elif right.type == "class":
                        own = right.child_by_field_name("name")
                        class_symbol(right, [], text(own) if own is not None else "default")
                        mod.extra["default"] = text(own) if own is not None else "default"
                    elif right.type == "call_expression" and text(right.child_by_field_name("function")).endswith(".model"):
                        args = right.child_by_field_name("arguments")
                        model_name = string_value(args.named_children[0]) if args and args.named_children else "default"
                        sym = add(node, model_name or "default", "class")
                        sym.is_model, sym.tag = True, "model"
                        mod.extra["default"] = sym.name
                elif left.startswith(("exports.", "module.exports.")) and right is not None:
                    n = left.rsplit(".", 1)[1]
                    if right.type in FUNCTION_NODES:
                        function_symbol(node, right, n)
                    elif right.type == "identifier":
                        mod.extra["export_names"][n] = text(right)
        else:
            visit_decl(node, (), before)

    pending = []
    for child in tree.root_node.children:
        if child.type == "decorator":
            pending.append(child)
            continue
        if child.type in ("comment", ";"):
            continue
        visit_stmt(child, pending)
        pending = []
    return mod


def _resolve_spec(mod, spec, by_stem):
    """Which parsed module does `./x`, `../x` or `@/x` refer to?  None for packages like `express`."""
    if spec.startswith("."):
        base = posixpath.normpath(posixpath.join(posixpath.dirname(mod.path), spec))
    elif spec.startswith(("@/", "~/")):
        base = "src/" + spec[2:]
    else:
        base = spec if f"src/{spec}" in by_stem or spec in by_stem else None
        if base is None:
            return None
    for ext in ("", ".js", ".ts"):  # `./x.js` in TypeScript means ./x
        trimmed = base[: -len(ext)] if ext and base.endswith(ext) else base
        for candidate in (trimmed, trimmed + "/index", "src/" + trimmed):
            if candidate in by_stem:
                return by_stem[candidate]
    return None


def finalize_js(modules: dict, symbols: dict):
    js = [m for m in modules.values() if m.lang in ("javascript", "typescript")]
    if not js:
        return
    by_stem = {m.extra["stem"]: m for m in js}

    def export_target(m, name, depth=0):
        """The symbol id (or module-level variable) that `m` exports under `name`."""
        if depth > 3:
            return ""
        real = m.extra["export_names"].get(name, name)
        if f"{m.name}.{real}" in symbols or real in m.var_types:
            return f"{m.name}.{real}"
        for alias, orig, spec in m.extra["reexports"]:
            other = _resolve_spec(m, spec, by_stem)
            if alias == name and other is not None:
                return export_target(other, orig, depth + 1)
        for spec in m.extra["stars"]:
            other = _resolve_spec(m, spec, by_stem)
            found = export_target(other, name, depth + 1) if other is not None else ""
            if found:
                return found
        return ""

    def default_target(m):
        d = m.extra["default"]
        return f"{m.name}.{d}" if d and f"{m.name}.{d}" in symbols else m.name

    for m in js:
        for alias, how, spec, orig in m.extra["raw_imports"]:
            other = _resolve_spec(m, spec, by_stem)
            if other is None:
                continue
            if how in ("default", "require"):
                m.imports[alias] = default_target(other)
            elif how == "namespace":
                m.imports[alias] = other.name
            else:
                target = export_target(other, orig)
                if target:
                    m.imports[alias] = target
        m.extra["explicit"] = dict(m.imports)

    # Express: app.use("/api/orders", ordersRouter) puts a prefix in front of that router file's routes
    prefix = {}
    for _ in range(3):
        for m in js:
            for pre, how, ref in m.extra["mounts"]:
                if how == "spec":
                    other = _resolve_spec(m, ref, by_stem)
                else:
                    target = m.imports.get(ref, "")
                    other = modules.get(target) or (modules.get(symbols[target].module) if target in symbols else None)
                if other is not None and other is not m:
                    prefix[other.name] = verb_path(prefix.get(m.name, ""), pre)
    for s in symbols.values():
        if s.route and s.lang in ("javascript", "typescript") and prefix.get(s.module):
            verb, path = s.route.split(" ", 1)
            s.route = f"{verb} {verb_path(prefix[s.module], path)}"
            s.name = s.route
