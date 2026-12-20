
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Node:
    line: int = 0


@dataclass
class Program(Node):
    statements: list[Any] = field(default_factory=list)


@dataclass
class Block(Node):
    statements: list[Any] = field(default_factory=list)


@dataclass
class Expression(Node):
    source: str = ""


@dataclass
class Print(Node):
    expression: Expression | None = None


@dataclass
class Input(Node):
    name: str = ""


@dataclass
class Assignment(Node):
    name: str = ""
    expression: Expression | None = None
    declaration: bool = False
    mode: str = "local"


@dataclass
class If(Node):
    condition: Expression | None = None
    body: Block = field(default_factory=Block)
    else_body: Block | None = None


@dataclass
class Repeat(Node):
    count: Expression | None = None
    body: Block = field(default_factory=Block)


@dataclass
class While(Node):
    condition: Expression | None = None
    body: Block = field(default_factory=Block)


@dataclass
class FunctionDef(Node):
    name: str = ""
    parameters: list[str] = field(default_factory=list)
    body: Block = field(default_factory=Block)
    defaults: dict[str, str] = field(default_factory=dict)
    vararg: str | None = None
    kwarg: str | None = None
    decorators: list[Any] = field(default_factory=list)
    annotations: dict[str, Any] = field(default_factory=dict)
    returns_annotation: Any = None
    closure: Any = None
    is_async: bool = False


@dataclass
class FunctionCall(Node):
    name: str = ""
    arguments: list[Expression] = field(default_factory=list)


@dataclass
class Return(Node):
    expression: Expression | None = None


@dataclass
class Import(Node):
    target: str = ""
    is_plugin: bool = False
    alias: str | None = None


@dataclass
class Command(Node):
    name: str = ""
    arguments: list[Expression] = field(default_factory=list)
    raw_arguments: str = ""


@dataclass
class GoTo(Node):
    target: Expression | None = None


@dataclass
class Label(Node):
    name: str = ""


@dataclass
class Throw(Node):
    expression: Expression | None = None


@dataclass
class Exit(Node):
    pass


@dataclass
class Composition(Node):
    operator: str = ""
    left: Any = None
    right: Any = None


@dataclass
class DeferredExecution(Node):
    operation: Any = None
    deferred: Any = None


@dataclass
class AppendRedirection(Node):
    statement: Any = None
    destination: Expression | None = None


@dataclass
class ExpressionStatement(Node):
    expression: Expression | None = None


@dataclass
class Empty(Node):
    pass


@dataclass
class Try(Node):
    body: Block = field(default_factory=Block)
    error_name: str | None = None
    handler: Block | None = None
    finally_body: Block | None = None


@dataclass
class ClassDef(Node):
    name: str = ""
    parent: Expression | None = None
    methods: list[Any] = field(default_factory=list)
    type_parameters: list[str] = field(default_factory=list)


@dataclass
class InterfaceDef(Node):
    name: str = ""
    parent: Expression | None = None
    methods: list[Any] = field(default_factory=list)


@dataclass
class Yield(Node):
    expression: Expression | None = None


@dataclass
class YieldFrom(Node):
    expression: Expression | None = None


@dataclass
class For(Node):
    name: str = ""
    iterable: Expression | None = None
    body: Block = field(default_factory=Block)


@dataclass
class MatchCase(Node):
    pattern: Expression | None = None
    body: Block = field(default_factory=Block)


@dataclass
class Match(Node):
    expression: Expression | None = None
    cases: list[MatchCase] = field(default_factory=list)


@dataclass
class AsyncFor(Node):
    name: str = ""
    iterable: Expression | None = None
    body: Block = field(default_factory=Block)


@dataclass
class AsyncWith(Node):
    expression: Expression | None = None
    name: str | None = None
    body: Block = field(default_factory=Block)
