### Лексер(далее Леха) ###
#мои любимые аннотации
from __future__ import annotations 
from dataclasses import dataclass, field
from typing import Iterator

from .tokens import Token, TokenKind ,Span, KEYWORDS

from .unicode_profile import (
    is_xid_start, is_xid_continue, check_nfc, check_script,
    check_confusables, check_bidi,
)

@dataclass
class LexerError:
    code: str
    message: str
    span: Span

class Lexer:
    def __init__(self, source: str, filename: str = "<input>"):
        self.source = source
        self.filename = filename
        self.pos = 0
        self.line = 1
        self.column = 1
        self.indent_stack: list[int] = [0]
        self.pending_tokens: list[Token] = []
        self.errors: list[LexerError] = []
        self.at_line_start = True
    
    def peek(self, offset: int = 0) -> str:
        idx = self.pos + offset
        return self.source[idx] if idx < len(self.source) else ""
    
    def advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return ch
    
    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        while True:
            tok = self._next_token()
            tokens.append(tok)
            if tok.kind == TokenKind.EOF:
                break
        while len(self.indent_stack) > 1:
            self.indent_stack.pop()
            tokens.append(Token(TokenKind.DEDENT, None, self._span()))
        if tokens[-1].kind != TokenKind.EOF:
            tokens.append(Token(TokenKind.EOF, None, self._span()))
        return tokens
    def _handle_line_start(self) -> list[Token]:
        if not self.at_line_start:
            return []
        self.at_line_start = False

        indent = 0
        while self.pos < len(self.source) and self.source[self.pos] == " ":
            indent += 1
            self.pos += 1
            self.column += 1
        if self.pos < len(self.source) and self.source[self.pos] == "\t":
            self.errors.append(LexerError(
                "E_TAB", "табуляция в отступе запрещена", self._span()
            ))
        if self.pos >= len(self.source) or self.source[self.pos] in ("\n", "#", "/"):
            return []
        tokens = []
        current_indent = self.indent_stack[-1]
        if indent > current_indent:
            self.indent_stack.append(indent)
            tokens.append(Token(TokenKind.INDENT, None, self._span()))
        elif indent < current_indent:
            while self.indent_stack[-1] > indent:
                self.indent_stack.pop()
                tokens.append(Token(TokenKind.DEDENT, None, self._span()))
            if self.indent_stack[-1] != indent:
                self.errors.append(LexerError(
                    "E_INCONSISTENT_INDENT",
                    "непоследовательный отступ",
                    self._span(),
                ))

        return tokens
    def _next_token(self) -> Token:
        while True:
            if self.pending_tokens:
                return self.pending_tokens.pop(0)
            if self.pos >= len(self.source):
                return Token(TokenKind.EOF, None, self._span())
            if self.at_line_start:
                indent_tokens = self._handle_line_start()
                if indent_tokens:
                    self.pending_tokens.extend(indent_tokens)
                    continue 

            if self.peek() in " \t\r":
                self.advance()
                continue

            if self.peek() == "\n":
                self.advance()
                self.at_line_start = True
                continue

            start_line = self.line
            start_col = self.column
            start_pos = self.pos
            if self.peek() == "/" and self.peek(1) == "/":
                self.advance()  # /
                self.advance()  # /
                while self.pos < len(self.source) and self.peek() != "\n":
                    self.advance()
                text = self.source[start_pos:self.pos]
                return Token(TokenKind.COMMENT, text, self._span(start_line, start_col))

            if self.peek() == "/" and self.peek(1) == "*":
                self.advance()  # /
                self.advance()  # *
                depth = 1
                while self.pos < len(self.source) and depth > 0:
                    if self.peek() == "*" and self.peek(1) == "/":
                        depth -= 1
                        self.advance()
                        self.advance()
                    elif self.peek() == "/" and self.peek(1) == "*":
                        depth += 1
                        self.advance()
                        self.advance()
                    else:
                        self.advance()
                
                if depth > 0:
                    self.errors.append(LexerError(
                        "E_UNCLOSED_BLOCK_COMMENT", 
                        "Незакрытый блочный комментарий /*", 
                        self._span(start_line, start_col)
                    ))
                text = self.source[start_pos:self.pos]
                return Token(TokenKind.COMMENT, text, self._span(start_line, start_col))
            if self.peek() == "'":
                if self.pos + 1 < len(self.source) and is_xid_start(self.peek(1)):
                    self.advance() 
                    name_start = self.pos
                    while self.pos < len(self.source) and is_xid_continue(self.peek()):
                        self.advance()
                    name = self.source[name_start:self.pos]
                    return Token(TokenKind.LIFETIME, name, self._span(start_line, start_col))
                else:
                    self.advance()
                    if self.pos >= len(self.source):
                        self.errors.append(LexerError("E_UNCLOSED_CHAR", "Незакрытый char-литерал", self._span(start_line, start_col)))
                        return Token(TokenKind.ERROR, "", self._span(start_line, start_col))
                    
                    if self.peek() == "\\":
                        self.advance()
                        if self.peek() in "nt0\\'\"xuU":
                            self.advance()

                            if self.peek(-1) == "u" and self.peek() == "{":
                                while self.pos < len(self.source) and self.peek() != "}":
                                    self.advance()
                                if self.peek() == "}":
                                    self.advance()
                        else:
                            self.errors.append(LexerError("E_INVALID_ESCAPE", "Неверная экранированная последовательность", self._span(start_line, start_col)))
                            self.advance()
                    else:
                        self.advance() 
                    
                    if self.peek() == "'":
                        self.advance()
                    else:
                        self.errors.append(LexerError("E_UNCLOSED_CHAR", "Незакрытый char-литерал", self._span(start_line, start_col)))
                    
                    text = self.source[start_pos:self.pos]
                    return Token(TokenKind.CHAR, text, self._span(start_line, start_col))

            if self.peek() == '"' or (self.peek() in 'rf' and self.peek(1) == '"'):
                return self._read_string(start_line, start_col, start_pos)

            # 8. Числовые литералы
            if self.peek().isdigit() or (self.peek() == '.' and self.pos + 1 < len(self.source) and self.peek(1).isdigit()):
                return self._read_number(start_line, start_col, start_pos)

            if is_xid_start(self.peek()):
                name_start = self.pos
                while self.pos < len(self.source) and is_xid_continue(self.peek()):
                    self.advance()
                text = self.source[name_start:self.pos]

                try:
                    check_nfc(text)
                    check_script(text)
                    check_confusables(text)
                    check_bidi(text)
                except Exception as e:
                    self.errors.append(LexerError("E_UNICODE", f"Ошибка Unicode в идентификаторе: {e}", self._span(start_line, start_col)))
                
                kind = KEYWORDS.get(text, TokenKind.IDENT)
                return Token(kind, text, self._span(start_line, start_col))
            multi_char_ops = ["..=", "->", "|>", "**", "..", "==", "!=", "<=", ">=", "&&", "||", "<<", ">>", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "=>"]
            for op in multi_char_ops:
                if self.source[self.pos:self.pos+len(op)] == op:
                    for _ in range(len(op)):
                        self.advance()
                    return Token(self._op_to_kind(op), op, self._span(start_line, start_col))
            ch = self.advance()
            if ch in "()+[]{};,":
                return Token(self._delim_to_kind(ch), ch, self._span(start_line, start_col))
            if ch in "+-*/%=<>!&|^~?@":
                return Token(self._op_to_kind(ch), ch, self._span(start_line, start_col))
            self.errors.append(LexerError("E_UNKNOWN_CHAR", f"Неожиданный символ: {repr(ch)}", self._span(start_line, start_col)))
            return Token(TokenKind.ERROR, ch, self._span(start_line, start_col))

    def _read_string(self, start_line: int, start_col: int, start_pos: int) -> Token:
        prefix = ""
        if self.peek() in 'rf':
            if self.source[self.pos:self.pos+2] in ('rf', 'fr'):
                prefix = self.source[self.pos:self.pos+2]
                self.advance(); self.advance()
            else:
                prefix = self.peek()
                self.advance()
        
        is_raw = 'r' in prefix
        is_interpolated = 'f' in prefix
        is_multiline = self.peek() == '"' and self.peek(1) == '"' and self.peek(2) == '"'
        if is_multiline:
            self.advance(); self.advance(); self.advance()
            quote = '"""'
        else:
            self.advance() 
            quote = '"'
            
        while self.pos < len(self.source):
            if is_interpolated and self.peek() == "{" and not is_raw:
                pass

            if self.source[self.pos:self.pos+len(quote)] == quote:
                for _ in range(len(quote)):
                    self.advance()
                break
                
            if self.peek() == "\\" and not is_raw:
                self.advance()
                if self.pos < len(self.source):
                    self.advance()
            else:
                self.advance()
        else:
            self.errors.append(LexerError("E_UNCLOSED_STRING", "Незакрытый строковый литерал", self._span(start_line, start_col)))
        text = self.source[start_pos:self.pos]
        return Token(TokenKind.STRING, text, self._span(start_line, start_col))
    def _read_number(self, start_line: int, start_col: int, start_pos: int) -> Token:
        is_float = False
        if self.peek() == '0' and self.peek(1).lower() in 'xbo':
            base = self.peek(1).lower()
            self.advance()
            self.advance() 
            valid_digits = {'x': "0123456789abcdefABCDEF_", 'b': "01_", 'o': "0123456789_"}
            allowed = valid_digits[base]
            while self.pos < len(self.source) and self.peek() in allowed:
                self.advance()
        else:
            while self.pos < len(self.source) and (self.peek().isdigit() or self.peek() == '_'):
                self.advance()
                
            if self.peek() == '.':
                if self.peek(1).isdigit():
                    is_float = True
                    self.advance()
                    while self.pos < len(self.source) and (self.peek().isdigit() or self.peek() == '_'):
                        self.advance()
            if self.peek().lower() in 'e':
                is_float = True
                self.advance()
                if self.peek() in '+-':
                    self.advance()
                while self.pos < len(self.source) and (self.peek().isdigit() or self.peek() == '_'):
                    self.advance()
        suffix_start = self.pos
        while self.pos < len(self.source) and self.peek().isalpha():
            self.advance()
            
        text = self.source[start_pos:self.pos]
        kind = TokenKind.FLOAT if is_float else TokenKind.INT
        return Token(kind, text, self._span(start_line, start_col))

    def _op_to_kind(self, op: str) -> TokenKind:
        mapping = {
            "+": TokenKind.PLUS, "-": TokenKind.MINUS, "*": TokenKind.STAR, "/": TokenKind.SLASH,
            "%": TokenKind.PERCENT, "=": TokenKind.EQ, "<": TokenKind.LT, ">": TokenKind.GT,
            "!": TokenKind.BANG, "&": TokenKind.AMP, "|": TokenKind.PIPE, "^": TokenKind.CARET,
            "~": TokenKind.TILDE, "?": TokenKind.QUESTION, "@": TokenKind.AT,
            "==": TokenKind.EQEQ, "!=": TokenKind.NEQ, "<=": TokenKind.LTEQ, ">=": TokenKind.GTEQ,
            "&&": TokenKind.AMPAMP, "||": TokenKind.PIPEPIPE, "<<": TokenKind.LTLT, ">>": TokenKind.GTGT,
            "+=": TokenKind.PLUSEQ, "-=": TokenKind.MINUSEQ, "*=": TokenKind.STAREQ, "/=": TokenKind.SLASHEQ,
            "%=": TokenKind.PERCENTEQ, "&=": TokenKind.AMPEQ, "|=": TokenKind.PIPEEQ, "^=": TokenKind.CARETEQ,
            "->": TokenKind.ARROW, "=>": TokenKind.FAT_ARROW, "..": TokenKind.DOTDOT, "..=": TokenKind.DOTDOTEQ,
            "**": TokenKind.STARSTAR, "|>": TokenKind.PIPE_GT,
        }
        return mapping.get(op, TokenKind.UNKNOWN)

    def _delim_to_kind(self, ch: str) -> TokenKind:
        mapping = {
            "(": TokenKind.LPAREN, ")": TokenKind.RPAREN,
            "[": TokenKind.LBRACK, "]": TokenKind.RBRACK,
            "{": TokenKind.LBRACE, "}": TokenKind.RBRACE,
            ",": TokenKind.COMMA, ";": TokenKind.SEMICOLON, ":": TokenKind.COLON,
        }
        return mapping.get(ch, TokenKind.UNKNOWN)
    
    def _span(self, start_line: int | None = None, start_col: int | None = None) -> Span:
        return Span(
            file=self.filename,
            line=start_line or self.line,
            column=start_col or self.column,
            el=self.line,
            ec=self.column,
        )