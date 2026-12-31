"""Java support: classes, methods, Spring routes, JPA entities, dependency injection, JUnit tests.

Java files are mapped onto the same Symbol/Module facts the Python parser produces, so the call graph,
trace, impact and search work unchanged. Module name = fully qualified name of the file's main class.
"""
import re
from collections import defaultdict

import tree_sitter_java

from .symbols import Call, Module, Symbol
from .ts_util import line, end_line, make_parser, text, verb_path, walk

PARSER = make_parser(tree_sitter_java.language())
TYPE_DECLS = {"class_declaration": "class", "interface_declaration": "interface",
              "enum_declaration": "enum", "record_declaration": "record"}
HTTP = {"GetMapping": "GET", "PostMapping": "POST", "PutMapping": "PUT",
        "PatchMapping": "PATCH", "DeleteMapping": "DELETE"}
ENTITY = {"Entity", "Embeddable", "MappedSuperclass", "Document", "Table", "Node"}
STEREOTYPES = {"RestController": "controller", "Controller": "controller", "Service": "service",
               "Repository": "repository", "Component": "component", "Configuration": "configuration"}
HTTP_VERBS = {"get", "post", "put", "patch", "delete"}


def _annotations(node):
    """[(name, arguments node)] for annotations in the node's modifiers."""
    out = []
    for mods in (c for c in node.children if c.type == "modifiers"):
        for a in mods.children:
            if a.type in ("marker_annotation", "annotation"):
                out.append((text(a.child_by_field_name("name")).split(".")[-1], a.child_by_field_name("arguments")))
    return out


def _string_args(args, keys=("value", "path")) -> list:
    """String literals from an annotation's arguments: @X("/a"), @X(path = "/a"), @X({"/a"})."""
    if args is None:
        return []
    out = []
    for n in walk(args):
        if n.type == "string_literal":
            parent = n.parent
            pair = parent if parent.type == "element_value_pair" else None
            if pair is not None and text(pair.child_by_field_name("key")) not in keys:
                continue
            out.append(text(n).strip('"'))
    return out


def _request_method(args) -> str:
    found = re.search(r"RequestMethod\.(GET|POST|PUT|PATCH|DELETE)", text(args)) if args else None
    return found.group(1) if found else "ANY"


def _type_name(node) -> str:
    """`List<Order>` -> List, `a.b.Order` -> Order."""
    if node is None:
        return ""
    if node.type == "generic_type":
        return _type_name(node.children[0])
    if node.type == "array_type":
        return _type_name(node.child_by_field_name("element"))
    return text(node).split(".")[-1].split("<")[0]


def _type_args(node) -> list:
    return [_type_name(n) for n in walk(node) if n.type == "type_identifier"] if node is not None else []


def parse_java(root, rel: str, source: str, modules: dict, symbols: dict):
    data = source.encode("utf-8")
    tree = PARSER.parse(data)
    top = tree.root_node
    lines = source.splitlines()
    package = next((text(n.children[1]) for n in top.children if n.type == "package_declaration"), "")
    stem = rel.rsplit("/", 1)[-1][:-5]
    name = f"{package}.{stem}" if package else stem
    mod = Module(name, rel, lines=lines, lang="java")
    mod.extra.update(package=package, wildcards=[], classes={})
    modules[name] = mod

    for n in top.children:
        if n.type == "import_declaration":
            if any(c.type == "static" for c in n.children):
                continue
            target = next((text(c) for c in n.children if c.type == "scoped_identifier"), "")
            if any(c.type == "asterisk" for c in n.children):
                mod.extra["wildcards"].append(target)
            elif target:
                mod.imports[target.rsplit(".", 1)[-1]] = target

    def add(node, sid, simple, kind, cls=""):
        base = sid
        n = 2
        while sid in symbols:  # overloaded methods share a name
            sid, n = f"{base}~{n}", n + 1
        doc = ""
        sym = Symbol(sid, simple, kind, name, rel, line(node), end_line(node),
                     "\n".join(lines[line(node) - 1:end_line(node)]), doc, cls, lang="java")
        symbols[sid] = sym
        return sym

    def visit_type(node, sid, outer=""):
        kind = TYPE_DECLS[node.type]
        sym = add(node, sid, text(node.child_by_field_name("name")), "class")
        sym.tag = "interface" if kind == "interface" else kind if kind in ("enum", "record") else ""
        annotations = _annotations(node)
        names = {a for a, _ in annotations}
        for a in names:
            if a in STEREOTYPES:
                sym.tag = STEREOTYPES[a]
        sym.is_model = bool(names & ENTITY)
        if sym.is_model:
            sym.tag = "entity"
        mod.extra["classes"][sym.name] = sid
        prefix = ""
        for a, args in annotations:
            if a == "RequestMapping":
                prefix = (_string_args(args) or [""])[0]
        # supertypes
        for child in node.children:
            if child.type in ("superclass", "super_interfaces", "extends_interfaces", "type_list"):
                for t in walk(child):
                    if t.type == "type_identifier" and t.parent.type != "scoped_type_identifier":
                        if _is_direct(t, child):
                            sym.bases.append(_type_name(t))
                        else:
                            sym.refs.append(Call(_type_name(t), line(t)))
        if any(b.endswith("Repository") or b in ("JpaRepository", "CrudRepository", "MongoRepository",
                                                 "PagingAndSortingRepository") for b in sym.bases):
            sym.tag = "repository"
        fields = {}
        body = node.child_by_field_name("body")
        record_params = node.child_by_field_name("parameters")
        if record_params is not None:
            for p in record_params.children:
                if p.type == "formal_parameter":
                    fields[text(p.child_by_field_name("name"))] = _type_name(p.child_by_field_name("type"))
        members = body.children if body is not None else []
        for m in members:
            if m.type == "field_declaration":
                ftype = _type_name(m.child_by_field_name("type"))
                for d in (c for c in m.children if c.type == "variable_declarator"):
                    fname = text(d.child_by_field_name("name"))
                    init = d.child_by_field_name("value")
                    if init is not None and init.type == "object_creation_expression":
                        ftype = _type_name(init.child_by_field_name("type")) or ftype
                    fields[fname] = ftype
                sym.refs.extend(Call(t, line(m)) for t in _type_args(m.child_by_field_name("type")))
        for fname, ftype in fields.items():
            mod.attr_types[(sid, fname)] = ftype
        for m in members:
            if m.type in ("method_declaration", "constructor_declaration"):
                visit_method(m, sid, fields, prefix, sym)
            elif m.type in TYPE_DECLS:
                inner = text(m.child_by_field_name("name"))
                visit_type(m, f"{sid}.{inner}", sid)
            elif m.type == "enum_body_declarations":
                for e in m.children:
                    if e.type in ("method_declaration", "constructor_declaration"):
                        visit_method(e, sid, fields, prefix, sym)

    def _is_direct(t, container):
        """True for `extends Foo` / `implements Foo`, False for the `Bar` in `Foo<Bar>`."""
        parent = t.parent
        while parent is not None and parent is not container:
            if parent.type == "type_arguments":
                return False
            parent = parent.parent
        return True

    def visit_method(node, cid, fields, prefix, cls_sym):
        mname = text(node.child_by_field_name("name"))
        sym = add(node, f"{cid}.{mname}", mname, "method", cid)
        names = {a: args for a, args in _annotations(node)}
        if node.type == "constructor_declaration":
            sym.tag = "constructor"
        if "Test" in names or "ParameterizedTest" in names or "RepeatedTest" in names:
            sym.tag = "test"
        for a, args in names.items():
            verb = HTTP.get(a) or (_request_method(args) if a == "RequestMapping" else "")
            if verb:
                path = (_string_args(args) or [""])[0]
                sym.route = f"{verb} {verb_path(prefix, path)}"
        local = {}
        for p in walk(node):
            if p.type in ("formal_parameter", "spread_parameter") and p.child_by_field_name("name") is not None:
                local[text(p.child_by_field_name("name"))] = _type_name(p.child_by_field_name("type"))
            elif p.type == "local_variable_declaration":
                vtype = _type_name(p.child_by_field_name("type"))
                for d in (c for c in p.children if c.type == "variable_declarator"):
                    init = d.child_by_field_name("value")
                    t = vtype
                    if (vtype == "var" or not vtype) and init is not None and init.type == "object_creation_expression":
                        t = _type_name(init.child_by_field_name("type"))
                    elif init is not None and init.type == "object_creation_expression" and vtype in ("", "var"):
                        t = _type_name(init.child_by_field_name("type"))
                    local[text(d.child_by_field_name("name"))] = t
        sym.local_types.update({k: v for k, v in local.items() if v and v != "var"})

        def dotted_target(obj):
            """Text of the receiver the way the call graph wants it, or '' if it cannot be typed."""
            if obj is None or obj.type == "this":
                return "self"
            if obj.type == "identifier":
                n = text(obj)
                if n in local:
                    return n
                return f"self.{n}" if n in fields else n
            if obj.type == "field_access":
                inner = dotted_target(obj.child_by_field_name("object"))
                return f"{inner}.{text(obj.child_by_field_name('field'))}" if inner else ""
            if obj.type == "object_creation_expression":
                return _type_name(obj.child_by_field_name("type")) + "()"
            if obj.type == "super":
                return "self"
            return ""

        for n in walk(node):
            if n.type == "method_invocation":
                obj = n.child_by_field_name("object")
                target = dotted_target(obj)
                mname_call = text(n.child_by_field_name("name"))
                if obj is None or target:
                    if target.endswith("()"):
                        sym.calls.append(Call(f"{target}.{mname_call}", line(n)))
                    else:
                        sym.calls.append(Call(f"{target}.{mname_call}" if target else mname_call, line(n)))
                if mname_call in HTTP_VERBS:
                    args = n.child_by_field_name("arguments")
                    first = next((c for c in (args.children if args else []) if c.type == "string_literal"), None)
                    if first is not None and text(first).strip('"').startswith("/"):
                        sym.http_calls.append((mname_call.upper(), text(first).strip('"')))
            elif n.type == "object_creation_expression":
                t = _type_name(n.child_by_field_name("type"))
                if t:
                    sym.calls.append(Call(t, line(n)))
            elif n.type == "type_identifier":
                sym.refs.append(Call(text(n), line(n)))
            elif n.type == "return_statement" and any(c.type == "null_literal" for c in n.children):
                sym.returns_none.append(line(n))
            elif n.type == "method_reference":
                head = n.children[0]
                if head.type in ("identifier", "this"):
                    sym.refs.append(Call(text(head), line(n)))

    mod.extra["explicit"] = dict(mod.imports)
    top_types = [n for n in top.children if n.type in TYPE_DECLS]
    for node in top_types:
        tname = text(node.child_by_field_name("name"))
        visit_type(node, name if tname == stem else (f"{package}.{tname}" if package else tname))
    return mod


def finalize_java(modules: dict, symbols: dict):
    """Add what Java makes implicit: same-package classes and wildcard imports are visible."""
    by_package = defaultdict(dict)
    for m in modules.values():
        if m.lang == "java":
            for cname, sid in m.extra["classes"].items():
                if "." not in sid[len(m.extra["package"]) + 1:] if m.extra["package"] else "." not in sid:
                    by_package[m.extra["package"]][cname] = sid
    for m in modules.values():
        if m.lang != "java":
            continue
        for cname, sid in m.extra["classes"].items():  # classes declared in this very file
            m.imports.setdefault(cname, sid)
        for wildcard in m.extra["wildcards"]:
            for cname, sid in by_package.get(wildcard, {}).items():
                m.imports.setdefault(cname, sid)
        for cname, sid in by_package.get(m.extra["package"], {}).items():
            m.imports.setdefault(cname, sid)
