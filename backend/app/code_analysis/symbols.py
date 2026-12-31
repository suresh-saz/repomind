"""The facts extracted from source code."""
import ast
from dataclasses import dataclass, field

MODEL_BASES = {"BaseModel", "Base", "DeclarativeBase", "Model", "Document", "SQLModel"}
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


@dataclass
class Call:
    name: str          # dotted text as written, e.g. "self.repo.save"
    line: int


@dataclass
class Symbol:
    id: str            # "app.services.OrderService.create"
    name: str
    kind: str          # function | method | class
    module: str
    path: str
    start: int
    end: int
    source: str
    doc: str = ""
    cls: str = ""                              # owning class id, for methods
    calls: list = field(default_factory=list)
    local_types: dict = field(default_factory=dict)  # var -> constructor name
    bases: list = field(default_factory=list)
    route: str = ""                            # "POST /orders" for FastAPI handlers
    http_calls: list = field(default_factory=list)   # [(METHOD, path)] used by tests
    returns_none: list = field(default_factory=list) # line numbers that return None
    refs: list = field(default_factory=list)         # names used without being called
    is_model: bool = False                           # data model (Pydantic, ORM, dataclass, @Entity)
    lang: str = "python"                             # python | java | javascript | typescript
    tag: str = ""                                    # interface, controller, service, repository, component, test...


@dataclass
class Module:
    name: str
    path: str
    imports: dict = field(default_factory=dict)   # alias -> dotted target
    var_types: dict = field(default_factory=dict) # module variable -> constructor
    attr_types: dict = field(default_factory=dict)# (class id, attr) -> constructor
    lines: list = field(default_factory=list)
    lang: str = "python"
    extra: dict = field(default_factory=dict)     # language-specific bookkeeping


def dotted(node) -> str:
    """Turn `a.b.c` AST nodes back into text. Returns '' for anything dynamic."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return ""
    return ".".join([node.id, *reversed(parts)])
