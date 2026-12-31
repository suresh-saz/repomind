"""Module names and what each import alias points to."""
import ast
from pathlib import Path


def module_name(rel: Path) -> str:
    parts = list(rel.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts) or "__root__"


def collect_imports(tree, module: str, is_package: bool) -> dict:
    package = module.split(".") if is_package else module.split(".")[:-1]
    imports = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                imports[a.asname or a.name] = a.name
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else []
            base = base + (node.module.split(".") if node.module else [])
            for a in node.names:
                imports[a.asname or a.name] = ".".join([*base, a.name])
    return imports
