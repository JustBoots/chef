
from dataclasses import dataclass
from typing import Any


class LexerError(Exception):
    def __init__(self, message: str, filename: str | None, line: int, column: int):
        self.message = message
        self.filename = filename
        self.line = line
        self.column = column

        location = f"{filename}:" if filename else ""
        super().__init__(f"{location}{line}:{column}: {message}")


@dataclass(frozen=True)
class Token:
    type: str
    value: Any
    line: int
    column: int

    def __repr__(self):
        return f"Token({self.type}, {self.value!r}, {self.line}:{self.column})"


class Lexer:
    KEYWORDS = {
        "if", "else", "endif",
        "with", "as", "endasyncwith",
        "match", "case", "endmatch",
        "for", "in", "endfor",
        "repeat", "endrepeat",
        "while", "endwhile",
        "def", "endef", "async", "await",
        "class", "endclass",
        "interface", "endinterface",
        "return", "yield", "from", "import",
        "throw", "exit",
        "try", "catch", "finally", "endtry",
        "input", "print",
        "let", "set",
        "go_to",
        "true", "false", "null",
        "and", "or", "not",
    }

    OPERATORS = (
        ">>",
        "><",
        "==",
        "!=",
        "<=",
        ">=",
        "//",
        "**",
        "->",
        "+=",
        "-=",
        "*=",
        "/=",
        "%",
        "+",
        "-",
        "*",
        "/",
        "=",
        "<",
        ">",
        "!",
        "|",
    )

    PUNCTUATION = {
        "(": "LPAREN",
        ")": "RPAREN",
        "[": "LBRACKET",
        "]": "RBRACKET",
        "{": "LBRACE",
        "}": "RBRACE",
        ",": "COMMA",
        ".": "DOT",
        ":": "COLON",
        ";": "SEMICOLON",
        "@": "AT",
    }

    def __init__(self, source: str, filename: str | None = None):
        self.source = source
        self.filename = filename
        self.position = 0
        self.line = 1
        self.column = 1
        self.tokens = []

    def peek(self, offset=0):
        position = self.position + offset

        if position >= len(self.source):
            return "\0"

        return self.source[position]

    def advance(self):
        character = self.peek()

        if character == "\0":
            return character

        self.position += 1

        if character == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1

        return character

    def add(self, token_type, value, line, column):
        self.tokens.append(
            Token(token_type, value, line, column)
        )

    def error(self, message, line=None, column=None):
        raise LexerError(
            message,
            self.filename,
            line if line is not None else self.line,
            column if column is not None else self.column,
        )

    def lex_number(self):
        line = self.line
        column = self.column
        start = self.position

        while self.peek().isdigit():
            self.advance()

        is_float = False

        if self.peek() == "." and self.peek(1).isdigit():
            is_float = True
            self.advance()

            while self.peek().isdigit():
                self.advance()

        if self.peek() in ("e", "E"):
            is_float = True
            self.advance()

            if self.peek() in ("+", "-"):
                self.advance()

            if not self.peek().isdigit():
                self.error("Invalid exponent in number.", line, column)

            while self.peek().isdigit():
                self.advance()

        value = self.source[start:self.position]

        if is_float:
            self.add("FLOAT", float(value), line, column)
        else:
            self.add("INTEGER", int(value), line, column)

    def lex_identifier(self):
        line = self.line
        column = self.column
        start = self.position

        while (
            self.peek().isalnum()
            or self.peek() == "_"
        ):
            self.advance()

        value = self.source[start:self.position]

        if value == "true":
            self.add("BOOLEAN", True, line, column)
        elif value == "false":
            self.add("BOOLEAN", False, line, column)
        elif value == "null":
            self.add("NULL", None, line, column)
        elif value in self.KEYWORDS:
            self.add("KEYWORD", value, line, column)
        else:
            self.add("IDENTIFIER", value, line, column)

    def lex_string(self):
        line = self.line
        column = self.column
        quote = self.advance()
        characters = []

        while True:
            character = self.peek()

            if character == "\0":
                self.error("Unterminated string literal.", line, column)

            if character == quote:
                self.advance()
                break

            if character == "\\":
                self.advance()
                escaped = self.peek()

                if escaped == "\0":
                    self.error("Unterminated escape sequence.", line, column)

                escape_map = {
                    "n": "\n",
                    "t": "\t",
                    "r": "\r",
                    "\\": "\\",
                    "'": "'",
                    '"': '"',
                    "0": "\0",
                }

                characters.append(
                    escape_map.get(escaped, escaped)
                )

                self.advance()
                continue

            characters.append(self.advance())

        self.add(
            "STRING",
            "".join(characters),
            line,
            column
        )

    def lex_operator(self):
        line = self.line
        column = self.column

        for operator in self.OPERATORS:
            if self.source.startswith(operator, self.position):
                for _ in operator:
                    self.advance()

                self.add("OPERATOR", operator, line, column)
                return True

        return False

    def tokenize(self):
        while self.position < len(self.source):
            character = self.peek()

            if character in " \t\r":
                self.advance()
                continue

            if character == "\n":
                line = self.line
                column = self.column
                self.advance()
                self.add("NEWLINE", "\n", line, column)
                continue

            if character == "#":
                while self.peek() not in ("\n", "\0"):
                    self.advance()
                continue

            if character in ("'", '"'):
                self.lex_string()
                continue

            if character.isdigit():
                self.lex_number()
                continue

            if character.isalpha() or character == "_":
                self.lex_identifier()
                continue

            if character in self.PUNCTUATION:
                line = self.line
                column = self.column
                token_type = self.PUNCTUATION[character]
                self.advance()
                self.add(token_type, character, line, column)
                continue

            if self.lex_operator():
                continue

            self.error(f"Unexpected character: {character!r}")

        self.add("EOF", None, self.line, self.column)

        return self.tokens

    def tokenize_all(self):
        return self.tokenize()
