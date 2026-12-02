from dataclasses import dataclass
from enum import Enum,auto
from typing import Any

class TokenKind(Enum):
    ################## 3.6 + 4 YUP 26.1.1 ###################################
    INT_LIT=auto(); FLOAT_LIT=auto(); STR_LIT=auto(); CHAR_LIT=auto()
    BOOL_LIT=auto()
    UNIT_LIT=auto()
    IDENT=auto()
    LIFETIME=auto()
    USE=auto(); AS=auto(); PUB=auto(); PROTECTED=auto(); PRIVATE=auto()
    FUN=auto(); CONST=auto(); LET=auto(); VAR=auto()
    STRUCT=auto(); CLASS=auto(); ENUM=auto(); TRAIT=auto(); IMPL=auto()
    EXTENDS=auto()
    OPEN=auto(); SEALED=auto(); FINAL=auto(); OVERRIDE=auto()
    ASYNC=auto(); TOTAL=auto(); UNSAFE=auto(); EXTERN=auto()
    ACTOR=auto(); MOVE=auto(); SPEC=auto()
    IF=auto(); ELSIF=auto(); ELSE=auto()
    MATCH=auto(); CASE=auto()
    FOR=auto(); IN=auto()
    WHILE=auto(); REPEAT=auto(); UNTIL=auto()
    RETURN=auto(); BREAK=auto(); CONTINUE=auto()
    DEL=auto(); ARENA=auto(); ASM=auto()
    IS=auto(); AND=auto(); OR=auto(); NOT=auto()
    DIV=auto(); MOD=auto()
    DYN=auto(); AWAIT=auto()
    SELF=auto(); SELF_TYPE=auto()
    TRUE=auto(); FALSE=auto()
    EFFECTS=auto(); EFFECT_SET=auto(); EFFECT=auto()
    REQUIRES=auto(); ENSURES=auto(); INVARIANT=auto(); DECREASES=auto()
    AXIOM=auto(); JUSTIFICATION=auto()
    RESULT=auto(); VALUE=auto(); OLD=auto()
    MODIFIES=auto(); IMPLIES=auto(); IFF=auto()
    FORALL=auto(); EXISTS=auto()
    SPEC_INT=auto(); SPEC_BOOL=auto()
    SPEC_SEQ=auto(); SPEC_MAP=auto(); SPEC_SET=auto()
    PLUS=auto(); MINUS=auto(); STAR=auto(); SLASH=auto(); PERCENT=auto()
    PIPE=auto(); CARET=auto(); AMP=auto()
    LSHIFT=auto(); RSHIFT=auto()
    EQ=auto(); NE=auto(); LT=auto(); LE=auto(); GT=auto(); GE=auto()
    PIPE_PIPE=auto()
    DOTDOT=auto(); DOTDOTEQ=auto()
    STAR_STAR=auto()
    QUESTION=auto()
    ARROW=auto()
    FAT_ARROW=auto()
    DOT=auto(); COMMA=auto(); COLON=auto()
    LPAREN=auto(); RPAREN=auto()
    LBRACKET=auto(); RBRACKET=auto()
    LBRACE=auto(); RBRACE=auto()
    ATTR_OPEN=auto()
    ATTR_CLOSE=auto()
    HASH=auto()
    NEWLINE=auto()
    INDENT=auto()
    DEDENT=auto()
    EOF=auto()
    ERROR=auto()
KEYWORDS: dict[str, TokenKind] = {
    "use": TokenKind.USE, "as": TokenKind.AS, "pub": TokenKind.PUB,
    "protected": TokenKind.PROTECTED, "private": TokenKind.PRIVATE,
    "fun": TokenKind.FUN, "const": TokenKind.CONST,
    "let": TokenKind.LET, "var": TokenKind.VAR,
    "struct": TokenKind.STRUCT, "class": TokenKind.CLASS,
    "enum": TokenKind.ENUM, "trait": TokenKind.TRAIT,
    "impl": TokenKind.IMPL, "extends": TokenKind.EXTENDS,
    "open": TokenKind.OPEN, "sealed": TokenKind.SEALED,
    "final": TokenKind.FINAL, "override": TokenKind.OVERRIDE,
    "async": TokenKind.ASYNC, "total": TokenKind.TOTAL,
    "unsafe": TokenKind.UNSAFE, "extern": TokenKind.EXTERN,
    "actor": TokenKind.ACTOR, "move": TokenKind.MOVE,
    "spec": TokenKind.SPEC,
    "if": TokenKind.IF, "elsif": TokenKind.ELSIF, "else": TokenKind.ELSE,
    "match": TokenKind.MATCH, "case": TokenKind.CASE,
    "for": TokenKind.FOR, "in": TokenKind.IN,
    "while": TokenKind.WHILE, "repeat": TokenKind.REPEAT,
    "until": TokenKind.UNTIL,
    "return": TokenKind.RETURN, "break": TokenKind.BREAK,
    "continue": TokenKind.CONTINUE,
    "del": TokenKind.DEL, "arena": TokenKind.ARENA,
    "asm": TokenKind.ASM, "is": TokenKind.IS,
    "and": TokenKind.AND, "or": TokenKind.OR, "not": TokenKind.NOT,
    "div": TokenKind.DIV, "mod": TokenKind.MOD,
    "dyn": TokenKind.DYN, "await": TokenKind.AWAIT,
    "self": TokenKind.SELF, "Self": TokenKind.SELF_TYPE,
    "true": TokenKind.TRUE, "false": TokenKind.FALSE,
    "effects": TokenKind.EFFECTS, "effect_set": TokenKind.EFFECT_SET,
    "effect": TokenKind.EFFECT,
    "requires": TokenKind.REQUIRES, "ensures": TokenKind.ENSURES,
    "invariant": TokenKind.INVARIANT, "decreases": TokenKind.DECREASES,
    "axiom": TokenKind.AXIOM, "justification": TokenKind.JUSTIFICATION,
    "result": TokenKind.RESULT, "value": TokenKind.VALUE, "old": TokenKind.OLD,
    "modifies": TokenKind.MODIFIES, "implies": TokenKind.IMPLIES,
    "iff": TokenKind.IFF, "forall": TokenKind.FORALL, "exists": TokenKind.EXISTS,
    "Int": TokenKind.SPEC_INT, "Bool": TokenKind.SPEC_BOOL,
    "Seq": TokenKind.SPEC_SEQ, "Map": TokenKind.SPEC_MAP,
    "Set": TokenKind.SPEC_SET,
}

################# Позиция в исходнике ?###############################
@dataclass(frozen=True, slots=True)
class Span:
    file:str
    line:int
    column:int
    el:int ###сокр. от end line
    ec:int ###сокр. от end column
#################### оставляю коментарии если соберусь прочитать свой код XD ###########
@dataclass(frozen=True, slots=True)
class Token:
    kind:TokenKind
    value:Any
    span:Span
    def __repr__(self):
        return f"Token {kind} of value {value} at span {span.line}:{span.column}"







