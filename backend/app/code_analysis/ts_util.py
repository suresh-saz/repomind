"""Small helpers shared by the Tree-sitter based parsers (Java, JavaScript, TypeScript)."""
from tree_sitter import Language, Parser


def make_parser(language) -> Parser:
    return Parser(Language(language))


def text(node) -> str:
    return node.text.decode("utf-8", "replace") if node is not None else ""


def line(node) -> int:
    return node.start_point[0] + 1


def end_line(node) -> int:
    return node.end_point[0] + 1


def walk(node):
    """Every node below `node`, parents before children, without recursion limits."""
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(reversed(current.children))


def named_children(node, kind):
    return [c for c in node.children if c.type == kind]


def verb_path(prefix: str, path: str) -> str:
    joined = "/" + "/".join(p.strip("/") for p in (prefix, path) if p and p.strip("/"))
    return joined if joined != "/" or not (prefix or path) else "/"
