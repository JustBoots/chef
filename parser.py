
import ast

from lexer import Lexer, Token, LexerError

from ast_nodes import (
    Program,
    Block,
    Expression,
    Print,
    Input,
    Assignment,
    If,
    Repeat,
    While,
    FunctionDef,
    FunctionCall,
    Return,
    Import,
    Command,
    GoTo,
    Label,
    Throw,
    Exit,
    Composition,
    AppendRedirection,
    ExpressionStatement,
    Empty,
)


class ParserError(Exception):
    def __init__(self, message, line=None, column=None):
        self.message = message
        self.line = line
        self.column = column

        location = ""

        if line is not None:
            location = f" at line {line}"

            if column is not None:
                location += f", column {column}"

        super().__init__(f"{message}{location}")


class Parser:
    PUNCTUATION = {
        "(": "LPAREN",
        ")": "RPAREN",
        "[": "LBRACKET",
        "]": "RBRACKET",
        "{": "LBRACE",
        "}": "RBRACE",
        ",": "COMMA",
        ":": "COLON",
        ";": "SEMICOLON",
        ".": "DOT",
    }

    def __init__(self, tokens, filename=None):
        self.tokens = tokens
        self.position = 0
        self.filename = filename

    @classmethod
    def from_source(cls, source, filename=None):
        try:
            tokens = Lexer(source).tokenize()
        except LexerError:
            raise

        return cls(tokens, filename)

    @property
    def current(self):
        if self.position >= len(self.tokens):
            return self.tokens[-1]

        return self.tokens[self.position]

    @property
    def previous(self):
        return self.tokens[max(0, self.position - 1)]

    def peek(self, offset=1):
        position = self.position + offset

        if position >= len(self.tokens):
            return self.tokens[-1]

        return self.tokens[position]

    def advance(self):
        token = self.current

        if token.type != "EOF":
            self.position += 1

        return token

    def check(self, token_type, value=None):
        token = self.current

        if token.type != token_type:
            return False

        if value is not None and token.value != value:
            return False

        return True

    def match(self, token_type, value=None):
        if self.check(token_type, value):
            return self.advance()

        return None

    def expect(self, token_type, value=None, message=None):
        if self.check(token_type, value):
            return self.advance()

        expected = value if value is not None else token_type

        message = message or (
            f"Expected {expected}, got {self.current.value!r}"
        )

        self.error(message)

    def punctuation_type(self, value):
        return self.PUNCTUATION.get(value)

    def check_punctuation(self, value):
        expected_type = self.punctuation_type(value)

        return (
            expected_type is not None
            and self.current.type == expected_type
            and self.current.value == value
        ) or (
            self.current.type == "PUNCTUATION"
            and self.current.value == value
        )

    def match_punctuation(self, value):
        if self.check_punctuation(value):
            return self.advance()

        return None

    def expect_punctuation(self, value, message=None):
        if self.check_punctuation(value):
            return self.advance()

        self.error(message or f"Expected {value!r}.")

    def is_punctuation(self, token):
        return (
            token.type in self.PUNCTUATION.values()
            or token.type == "PUNCTUATION"
        )

    def error(self, message, token=None):
        token = token or self.current

        raise ParserError(
            message,
            token.line,
            token.column
        )

    def skip_newlines(self):
        while self.match("NEWLINE"):
            pass

    def require_line_end(self):
        if self.check("NEWLINE"):
            self.skip_newlines()
            return

        if self.check("EOF"):
            return

        if self.match_punctuation(";"):
            self.skip_newlines()
            return

        self.error("Unexpected content at the end of the statement.")

    def parse(self):
        statements = []

        self.skip_newlines()

        while not self.check("EOF"):
            statement = self.parse_statement()

            if statement is not None:
                statements.append(statement)

            if self.check("NEWLINE"):
                self.skip_newlines()

            elif self.match_punctuation(";"):
                self.skip_newlines()

            elif not self.check("EOF"):
                self.error("Expected the end of a statement.")

        return Program(
            line=1,
            statements=statements
        )

    def parse_block(self, terminators):
        statements = []

        self.skip_newlines()

        while not self.check("EOF"):
            if (
                self.current.type == "KEYWORD"
                and self.current.value in terminators
            ):
                break

            statement = self.parse_statement()

            if statement is not None:
                statements.append(statement)

            if self.check("NEWLINE"):
                self.skip_newlines()

            elif self.match_punctuation(";"):
                self.skip_newlines()

            elif not self.check("EOF"):
                self.error("Expected the end of a statement.")

        return statements

    def parse_statement(self):
        self.skip_newlines()

        if self.check("EOF"):
            return Empty(line=self.current.line)

        if self.current.type == "KEYWORD":
            keyword = self.current.value

            if keyword == "if":
                return self.parse_if()

            if keyword == "repeat":
                if self.peek().type == "STRING":
                    return self.parse_repeat(composition=True)

                return self.parse_repeat()

            if keyword == "while":
                return self.parse_while()

            if keyword == "def":
                return self.parse_function()

        return self.parse_composition()

    def parse_composition(self):
        left = self.parse_atom()

        if self.check("OPERATOR", ">"):
            token = self.advance()

            destination = self.collect_expression({
                "NEWLINE",
                ";",
            })

            if not destination.source:
                self.error(
                    "Expected a file path after '>'.",
                    token
                )

            return AppendRedirection(
                line=left.line,
                statement=left,
                destination=destination,
            )

        if (
            self.check("OPERATOR")
            and self.current.value in (">>", "><")
        ):
            token = self.advance()
            right = self.parse_composition()

            return Composition(
                line=token.line,
                operator=token.value,
                left=left,
                right=right,
            )

        return left

    def parse_atom(self):
        token = self.current

        if token.type == "EOF":
            return Empty(line=token.line)

        if token.type == "KEYWORD":
            keyword = token.value

            if keyword == "repeat":
                return self.parse_repeat(composition=True)

            if keyword == "print":
                self.advance()

                expression = self.collect_expression({
                    "NEWLINE",
                    ">>",
                    "><",
                    ">",
                    ";",
                })

                if not expression.source:
                    self.error(
                        "Expected an expression after print.",
                        token
                    )

                return Print(
                    line=token.line,
                    expression=expression
                )

            if keyword == "input":
                self.advance()

                name = self.expect(
                    "IDENTIFIER",
                    message="Expected a variable name after input."
                )

                return Input(
                    line=token.line,
                    name=name.value
                )

            if keyword in ("let", "set"):
                self.advance()

                return self.parse_assignment(
                    declaration=(keyword == "let")
                )

            if keyword == "return":
                self.advance()

                expression = self.collect_expression({
                    "NEWLINE",
                    ">>",
                    "><",
                    ";",
                })

                return Return(
                    line=token.line,
                    expression=expression if expression.source else None
                )


            if keyword == "import":
                self.advance()

                is_plugin = (
                    self.check("IDENTIFIER", "plugin")
                    or self.check("KEYWORD", "plugin")
                )

                if is_plugin:
                    self.advance()

                target = self.collect_expression({
                    "NEWLINE",
                    ">>",
                    "><",
                    ";",
                })

                if not target.source:
                    self.error(
                        "Expected an import target.",
                        token
                    )

                return Import(
                    line=token.line,
                    target=target.source,
                    is_plugin=is_plugin,
                )


            if keyword == "go_to":
                self.advance()

                target = self.collect_expression({
                    "NEWLINE",
                    ">>",
                    "><",
                    ";",
                })

                if not target.source:
                    self.error(
                        "Expected a label name.",
                        token
                    )

                return GoTo(
                    line=token.line,
                    target=target
                )

            if keyword == "throw":
                self.advance()

                expression = self.collect_expression({
                    "NEWLINE",
                    ">>",
                    "><",
                    ";",
                })

                if not expression.source:
                    self.error(
                        "Expected an expression after throw.",
                        token
                    )

                return Throw(
                    line=token.line,
                    expression=expression
                )

            if keyword == "exit":
                self.advance()

                return Exit(line=token.line)

        if self.looks_like_assignment():
            return self.parse_assignment()

        return self.parse_general_statement()

    def parse_assignment(self, declaration=False):
        token = self.current

        name_token = self.expect(
            "IDENTIFIER",
            message="Expected a variable name."
        )

        mode = "="

        if (
            self.check("OPERATOR")
            and self.current.value in (
                "=",
                "+=",
                "-=",
                "*=",
                "/=",
            )
        ):
            mode = self.advance().value
        else:
            self.error("Expected an assignment operator.")

        expression = self.collect_expression({
            "NEWLINE",
            ">>",
            "><",
            ">",
            ";",
        })

        if not expression.source:
            self.error("Expected a value after the assignment operator.")

        return Assignment(
            line=token.line,
            name=name_token.value,
            expression=expression,
            declaration=declaration,
            mode=mode,
        )

    def looks_like_assignment(self):
        if not self.check("IDENTIFIER"):
            return False

        next_token = self.peek()

        return (
            next_token.type == "OPERATOR"
            and next_token.value in (
                "=",
                "+=",
                "-=",
                "*=",
                "/=",
            )
        )

    def parse_if(self):
        token = self.expect("KEYWORD", "if")

        condition = self.collect_expression({
            "NEWLINE",
            ":",
        })

        if not condition.source:
            self.error("Expected a condition after if.", token)

        self.match_punctuation(":")
        self.require_line_end()

        body = self.parse_block({
            "else",
            "endif",
        })

        else_body = None

        if self.match("KEYWORD", "else"):
            self.match_punctuation(":")
            self.require_line_end()

            else_body = Block(
                line=token.line,
                statements=self.parse_block({
                    "endif",
                })
            )

        self.expect(
            "KEYWORD",
            "endif",
            "Expected 'endif'."
        )

        return If(
            line=token.line,
            condition=condition,
            body=Block(
                line=token.line,
                statements=body
            ),
            else_body=else_body,
        )

    def parse_repeat(self, composition=False):
        token = self.expect("KEYWORD", "repeat")

        if composition:
            message = None

            if self.check("STRING"):
                message_token = self.advance()

                message = Expression(
                    line=message_token.line,
                    source=repr(message_token.value)
                )

            count = self.collect_expression({
                "NEWLINE",
                ">>",
                "><",
                ">",
                ";",
            })

            if not count.source:
                self.error("Expected a repeat count.", token)

            body = Block(
                line=token.line,
                statements=(
                    [
                        Print(
                            line=token.line,
                            expression=message
                        )
                    ]
                    if message is not None
                    else []
                )
            )

            return Repeat(
                line=token.line,
                count=count,
                body=body
            )

        count = self.collect_expression({
            "NEWLINE",
            ":",
        })

        if not count.source:
            self.error("Expected a repeat count.", token)

        self.match_punctuation(":")
        self.require_line_end()

        body = self.parse_block({
            "endrepeat",
        })

        self.expect(
            "KEYWORD",
            "endrepeat",
            "Expected 'endrepeat'."
        )

        return Repeat(
            line=token.line,
            count=count,
            body=Block(
                line=token.line,
                statements=body
            )
        )

    def parse_while(self):
        token = self.expect("KEYWORD", "while")

        condition = self.collect_expression({
            "NEWLINE",
            ":",
        })

        if not condition.source:
            self.error("Expected a condition after while.", token)

        self.match_punctuation(":")
        self.require_line_end()

        body = self.parse_block({
            "endwhile",
        })

        self.expect(
            "KEYWORD",
            "endwhile",
            "Expected 'endwhile'."
        )

        return While(
            line=token.line,
            condition=condition,
            body=Block(
                line=token.line,
                statements=body
            )
        )

    def parse_function(self):
        token = self.expect("KEYWORD", "def")

        name = self.expect(
            "IDENTIFIER",
            message="Expected a function name."
        )

        parameters = []

        if self.match_punctuation("("):
            if not self.check_punctuation(")"):
                while True:
                    parameter = self.expect(
                        "IDENTIFIER",
                        message="Expected a parameter name."
                    )

                    parameters.append(parameter.value)

                    if not self.match_punctuation(","):
                        break

            self.expect_punctuation(
                ")",
                "Expected ')' after function parameters."
            )

        self.match_punctuation(":")
        self.require_line_end()

        body = self.parse_block({
            "endef",
        })

        self.expect(
            "KEYWORD",
            "endef",
            "Expected 'endef'."
        )

        return FunctionDef(
            line=token.line,
            name=name.value,
            parameters=parameters,
            body=Block(
                line=token.line,
                statements=body
            )
        )

    def parse_general_statement(self):
        token = self.current
        start_position = self.position

        expression = self.collect_expression({
            "NEWLINE",
            ">>",
            "><",
            ">",
            ";",
        })

        if not expression.source:
            self.error("Expected a statement.")

        source = expression.source.strip()
        consumed_tokens = self.tokens[start_position:self.position]

        try:
            parsed = ast.parse(
                source,
                mode="eval"
            ).body

            if (
                isinstance(parsed, ast.Call)
                and isinstance(parsed.func, ast.Name)
            ):
                arguments = [
                    ast.unparse(argument)
                    for argument in parsed.args
                ]

                return FunctionCall(
                    line=token.line,
                    name=parsed.func.id,
                    arguments=[
                        Expression(
                            line=token.line,
                            source=argument
                        )
                        for argument in arguments
                    ]
                )

            if isinstance(parsed, ast.Name):
                return Command(
                    line=token.line,
                    name=parsed.id,
                    arguments=[],
                    raw_arguments=""
                )

        except (SyntaxError, ValueError):
            pass

        first_token = consumed_tokens[0]
        name = str(first_token.value)

        remaining_tokens = consumed_tokens[1:]
        raw_arguments = self.join_command_arguments(remaining_tokens)

        return Command(
            line=token.line,
            name=name,
            arguments=[],
            raw_arguments=raw_arguments
        )

    def join_command_arguments(self, tokens):
        result = ""

        for token in tokens:
            value = self.token_to_source(token)

            if not result:
                result = value
                continue

            if token.type == "OPERATOR" and token.value in ("-", "/"):
                result += value
            elif result.endswith(("-", "/")):
                result += value
            else:
                result += " " + value

        return result.strip()

    def collect_expression(self, stop_values):
        tokens = []
        depth = 0
        closing_brackets = {
            "(": ")",
            "[": "]",
            "{": "}",
        }
        expected_closings = []

        while not self.check("EOF"):
            token = self.current

            
            if depth == 0:
                if token.type == "NEWLINE":
                    break

                if token.value in stop_values:
                    if token.value == ">":
                        if self.is_redirection_ahead():
                            break
                    elif token.type == "OPERATOR" or self.is_punctuation(token):
                        break


            if self.is_punctuation(token):
                value = str(token.value)

                if value in closing_brackets:
                    expected_closings.append(closing_brackets[value])
                    depth += 1

                elif value in (")", "]", "}"):
                    if not expected_closings or expected_closings[-1] != value:
                        self.error("Unexpected closing bracket.", token)

                    expected_closings.pop()
                    depth -= 1

            tokens.append(self.advance())

        if expected_closings:
            self.error("Unclosed bracket in expression.", tokens[-1])

        return Expression(
            line=tokens[0].line if tokens else self.current.line,
            source=self.join_expression(tokens)
        )

    def join_expression(self, tokens):
        result = ""

        for index, token in enumerate(tokens):
            value = self.token_to_source(token)

            if index == 0:
                result = value
                continue

            previous = tokens[index - 1]

            if (
                self.is_punctuation(token)
                and token.value in (")", "]", "}", ",", ".")
            ):
                result += value

            elif (
                self.is_punctuation(previous)
                and previous.value in ("(", "[", "{", ".")
            ):
                result += value

            elif (
                self.is_punctuation(previous)
                and previous.value == ","
            ):
                result += " " + value

            else:
                result += " " + value

        return result

    def token_to_source(self, token):
        if token.type == "STRING":
            return repr(token.value)

        if token.type == "BOOLEAN":
            return "True" if token.value else "False"

        if token.type == "NULL":
            return "None"

        return str(token.value)

    def is_redirection_ahead(self):
        if not self.check("OPERATOR", ">"):
            return False

        next_token = self.peek()

        if next_token.type == "STRING":
            return True

        if (
            next_token.type == "IDENTIFIER"
            and self.peek(2).type == "DOT"
        ):
            return True

        return False
