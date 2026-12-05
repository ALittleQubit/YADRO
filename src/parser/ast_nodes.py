"""AST-узлы YADRO (26.1.1 §5)."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from ..lexer.tokens import Span

@dataclass
class Node:
    span: Span

@dataclass
class Module(Node):
    env_dirs: list[EnvDir]
    use_decls: list[UseDecl]
    items: list[Item]

@dataclass
class EnvDir(Node):
    kind: str
    entries: dict[str, Any]

@dataclass
class UseDecl(Node):
    path: list[str]
    alias: str | None = None

@dataclass
class Item(Node):
    attributes: list[Attribute]
    visibility: str | None 

@dataclass
class Attribute(Node):
    name: str
    args: list[Any]

@dataclass
class FnDecl(Item):
    modifiers: list[str]
    name: str
    generics: list[GenericParam]
    params: list[Param]
    return_type: Type | None
    effects: list[str]
    where_clause: list[WherePred]
    body: Block | None

@dataclass
class Param(Node):
    name: str
    type: Type
    default: Expr | None = None
    is_var: bool = False
    is_self: bool = False
    self_mut: bool = False

@dataclass
class StructDecl(Item):
    name: str
    generics: list[GenericParam]
    params: list[Param]
    where_clause: list[WherePred]
    body: TypeBody

@dataclass
class ClassDecl(Item):
    modifiers: list[str]  # "open", "sealed", "final", "actor"
    name: str
    generics: list[GenericParam]
    params: list[Param]
    extends: Type | None
    where_clause: list[WherePred]
    body: TypeBody

# Типы
@dataclass
class Type(Node):
    pass

@dataclass
class NamedType(Type):
    path: list[str]
    args: list[TypeArg]

@dataclass
class RefType(Type):
    lifetime: str | None
    mutable: bool
    inner: Type

@dataclass
class FnType(Type):
    params: list[Type]
    return_type: Type
    effects: list[str]

# Выражения
@dataclass
class Expr(Node):
    pass

@dataclass
class IntLit(Expr):
    value: int
    suffix: str | None = None

@dataclass
class BinOp(Expr):
    op: str
    left: Expr
    right: Expr

@dataclass
class Call(Expr):
    callee: Expr
    args: list[Expr]

# Операторы
@dataclass
class Stmt(Node):
    pass

@dataclass
class LetDecl(Stmt):
    pattern: Pattern
    type: Type | None
    value: Expr | None

@dataclass
class VarDecl(Stmt):
    name: str
    type: Type | None
    value: Expr | None

@dataclass
class Assign(Stmt):
    lvalue: Expr
    op: str
    value: Expr

@dataclass
class IfStmt(Stmt):
    condition: Expr
    then_block: Block
    elsif_clauses: list[tuple[Expr, Block]]
    else_block: Block | None

@dataclass
class Block(Node):
    spec_block: SpecBlock | None
    stmts: list[Stmt]