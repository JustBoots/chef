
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
    For,
    AsyncFor,
    AsyncWith,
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
    Try,
    ClassDef,
    InterfaceDef,
    Yield,
    YieldFrom,
    Match,
    MatchCase,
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
        "@": "AT",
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

            if keyword == "match":
                return self.parse_match()

            if keyword == "repeat":
                if self.peek().type == "STRING":
                    return self.parse_repeat(composition=True)

                return self.parse_repeat()

            if keyword == "while":
                return self.parse_while()

            if keyword == "for":
                return self.parse_for()

            if keyword == "def":
                return self.parse_function()

            if keyword == "async":
                self.advance()
                if self.match("KEYWORD", "def"):
                    return self.parse_function(is_async=True)
                if self.match("KEYWORD", "for"):
                    return self.parse_async_for()
                if self.match("KEYWORD", "with"):
                    return self.parse_async_with()
                self.error("Expected 'def', 'for', or 'with' after 'async'.")

            if keyword == "await":
                token = self.advance()
                expression = self.collect_expression({"NEWLINE", ";"})
                if not expression.source:
                    self.error("Expected an awaitable expression.", token)
                return ExpressionStatement(line=token.line, expression=Expression(line=token.line, source="await " + expression.source))

            if keyword == "class":
                return self.parse_class()

            if keyword == "interface":
                return self.parse_interface()

            if keyword == "try":
                return self.parse_try()

        if self.check_punctuation("@"):
            decorators = []
            while self.match_punctuation("@"):
                decorator = self.collect_expression({"NEWLINE", ";"})
                if not decorator.source:
                    self.error("Expected a decorator expression.")
                decorators.append(decorator)
                self.require_line_end()
            if not self.check("KEYWORD", "def"):
                self.error("Decorators must be followed by a function definition.")
            return self.parse_function(decorators)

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

            if keyword == "yield":
                return self.parse_yield()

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
                    "as",
                })

                alias = None
                if self.match("KEYWORD", "as"):
                    alias_token = self.expect("IDENTIFIER", message="Expected a module alias after 'as'.")
                    alias = alias_token.value

                if not target.source:
                    self.error(
                        "Expected an import target.",
                        token
                    )

                return Import(
                    line=token.line,
                    target=target.source,
                    is_plugin=is_plugin,
                    alias=alias,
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

    def parse_yield(self):
        token = self.expect("KEYWORD", "yield")
        is_from = self.match("KEYWORD", "from") is not None
        expression = self.collect_expression({"NEWLINE", ";"})
        if not expression.source:
            self.error("Expected an expression after yield.", token)
        node_type = YieldFrom if is_from else Yield
        return node_type(line=token.line, expression=expression)

    def parse_assignment(self, declaration=False):
        token = self.current

        name_token = self.expect(
            "IDENTIFIER",
            message="Expected a variable name."
        )
        target_name = name_token.value
        while self.match_punctuation("."):
            attribute = self.expect("IDENTIFIER", message="Expected an attribute name.")
            target_name += "." + attribute.value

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
            name=target_name,
            expression=expression,
            declaration=declaration,
            mode=mode,
        )

    def looks_like_assignment(self):
        if not self.check("IDENTIFIER"):
            return False

        offset = 1
        while self.peek(offset).type == "DOT" and self.peek(offset + 1).type == "IDENTIFIER":
            offset += 2
        next_token = self.peek(offset)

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



    def parse_match(self):
        token = self.expect("KEYWORD", "match")
        expression = self.collect_expression({"NEWLINE", ":"})
        if not expression.source:
            self.error("Expected an expression after match.", token)
        self.match_punctuation(":")
        self.require_line_end()
        cases = []
        self.skip_newlines()
        while self.check("KEYWORD", "case"):
            case_token = self.advance()
            pattern = self.collect_expression({"NEWLINE", ":"})
            if not pattern.source:
                self.error("Expected a pattern after case.", case_token)
            self.match_punctuation(":")
            self.require_line_end()
            body = self.parse_block({"case", "endmatch"})
            cases.append(MatchCase(line=case_token.line, pattern=pattern, body=Block(line=case_token.line, statements=body)))
            self.skip_newlines()
        self.expect("KEYWORD", "endmatch", "Expected 'endmatch'.")
        if not cases:
            self.error("A match statement requires at least one case.", token)
        return Match(line=token.line, expression=expression, cases=cases)

    def parse_for(self):
        token = self.expect("KEYWORD", "for")
        name = self.expect("IDENTIFIER", message="Expected an iteration variable.")
        self.expect("KEYWORD", "in", "Expected 'in' after the iteration variable.")
        iterable = self.collect_expression({"NEWLINE", ":"})
        if not iterable.source:
            self.error("Expected an iterable expression.", token)
        self.match_punctuation(":")
        self.require_line_end()
        body = self.parse_block({"endfor"})
        self.expect("KEYWORD", "endfor", "Expected 'endfor'.")
        return For(line=token.line, name=name.value, iterable=iterable, body=Block(line=token.line, statements=body))


    def parse_async_for(self):
        token = self.previous
        name = self.expect("IDENTIFIER", message="Expected an iteration variable.")
        self.expect("KEYWORD", "in", "Expected 'in' after the iteration variable.")
        iterable = self.collect_expression({"NEWLINE", ":"})
        if not iterable.source:
            self.error("Expected an asynchronous iterable expression.", token)
        self.match_punctuation(":")
        self.require_line_end()
        body = self.parse_block({"endfor"})
        self.expect("KEYWORD", "endfor", "Expected 'endfor' after async for.")
        return AsyncFor(line=token.line, name=name.value, iterable=iterable, body=Block(line=token.line, statements=body))

    def parse_async_with(self):
        token = self.previous
        expression = self.collect_expression({"as", "NEWLINE", ":"})
        if not expression.source:
            self.error("Expected an asynchronous context manager.", token)
        name = None
        if self.match("KEYWORD", "as") or self.match("IDENTIFIER", "as"):
            name = self.expect("IDENTIFIER", message="Expected a variable after 'as'.").value
        self.match_punctuation(":")
        self.require_line_end()
        body = self.parse_block({"endasyncwith"})
        self.expect("KEYWORD", "endasyncwith", "Expected 'endasyncwith'.")
        return AsyncWith(line=token.line, expression=expression, name=name, body=Block(line=token.line, statements=body))

    def parse_function(self, decorators=None, is_async=False):
        token = self.previous if is_async else self.expect("KEYWORD", "def")
        name = self.expect("IDENTIFIER", message="Expected a function name.")
        parameters = []
        defaults = {}
        annotations = {}
        returns_annotation = None
        vararg = None
        kwarg = None
        if self.match_punctuation("("):
            if not self.check_punctuation(")"):
                while True:
                    if self.check("OPERATOR", "**"):
                        self.advance()
                        if kwarg is not None:
                            self.error("Only one **kwargs parameter is allowed.")
                        kwarg = self.expect("IDENTIFIER", message="Expected a **kwargs parameter name.").value
                    elif self.check("OPERATOR", "*"):
                        self.advance()
                        if vararg is not None:
                            self.error("Only one *args parameter is allowed.")
                        vararg = self.expect("IDENTIFIER", message="Expected a *args parameter name.").value
                    else:
                        parameter = self.expect("IDENTIFIER", message="Expected a parameter name.")
                        parameters.append(parameter.value)
                        if self.match_punctuation(":"):
                            annotation = self.collect_expression({"=", ",", ")"})
                            if not annotation.source:
                                self.error("Expected a parameter type annotation.")
                            annotations[parameter.value] = annotation
                        if self.match("OPERATOR", "="):
                            default = self.collect_expression({",", ")"})
                            if not default.source:
                                self.error("Expected a default parameter value.")
                            defaults[parameter.value] = default.source
                    if not self.match_punctuation(","):
                        break
                    if self.check_punctuation(")"):
                        break
            self.expect_punctuation(")", "Expected ')' after function parameters.")
        if self.match("OPERATOR", "->"):
            returns_annotation = self.collect_expression({":", "NEWLINE"})
            if not returns_annotation.source:
                self.error("Expected a return type annotation.")
        self.match_punctuation(":")
        self.require_line_end()
        body = self.parse_block({"endef"})
        self.expect("KEYWORD", "endef", "Expected 'endef'.")
        return FunctionDef(
            line=token.line,
            name=name.value,
            parameters=parameters,
            body=Block(line=token.line, statements=body),
            defaults=defaults,
            vararg=vararg,
            kwarg=kwarg,
            decorators=list(decorators or []),
            annotations=annotations,
            returns_annotation=returns_annotation,
            is_async=is_async,
        )


    def parse_class(self):
        token = self.expect("KEYWORD", "class")
        name = self.expect("IDENTIFIER", message="Expected a class name.")
        type_parameters = []
        if self.match_punctuation("["):
            while not self.check("EOF") and not self.check_punctuation("]"):
                parameter = self.expect("IDENTIFIER", message="Expected a generic type parameter name.")
                if parameter.value in type_parameters:
                    self.error(f"Duplicate generic type parameter '{parameter.value}'.", parameter)
                type_parameters.append(parameter.value)
                if not self.match_punctuation(","):
                    break
            self.expect_punctuation("]", "Expected ']' after generic type parameters.")
        parent_sources = []

        if self.match_punctuation("("):
            parent_tokens = []
            while not self.check("EOF") and not self.check_punctuation(")"):
                parent_tokens.append(self.advance().value)
            self.expect_punctuation(")", "Expected ')' after class declaration.")
            parent_source = "".join(str(value) for value in parent_tokens).strip()
            if parent_source:
                parent_sources.append(parent_source)

        if self.match_punctuation(":"):
            if not self.check("NEWLINE") and not self.check("EOF") and not self.check_punctuation(";"):
                colon_tokens = []
                while not self.check("NEWLINE") and not self.check("EOF") and not self.check_punctuation(";"):
                    colon_tokens.append(self.advance().value)
                colon_source = "".join(str(value) for value in colon_tokens).strip()
                if colon_source:
                    parent_sources.append(colon_source)

        if len(parent_sources) == 1:
            parent_source = parent_sources[0]
        elif parent_sources:
            parent_source = ",".join(parent_sources)

        if parent_sources:
            if "," in parent_source:
                parent_source = f"({parent_source})"
            parent = Expression(line=token.line, source=parent_source)
        else:
            parent = None

        self.require_line_end()
        methods = []
        while not self.check("EOF") and not self.check("KEYWORD", "endclass"):
            self.skip_newlines()
            if self.check("KEYWORD", "endclass"):
                break
            decorators = []
            while self.match_punctuation("@"):
                decorator = self.collect_expression({"NEWLINE", ";"})
                if not decorator.source:
                    self.error("Expected a decorator expression.")
                decorators.append(decorator)
                self.require_line_end()
            if self.check("KEYWORD", "async"):
                self.advance()
                self.expect("KEYWORD", "def", "Expected 'def' after 'async' in a class.")
                methods.append(self.parse_function(decorators, is_async=True))
            elif self.check("KEYWORD", "def"):
                methods.append(self.parse_function(decorators))
            else:
                self.error("Class bodies may contain decorated method definitions only.")
        self.expect("KEYWORD", "endclass", "Expected 'endclass'.")
        return ClassDef(line=token.line, name=name.value, parent=parent, methods=methods, type_parameters=type_parameters)

    def parse_interface(self):
        token = self.expect("KEYWORD", "interface")
        name = self.expect("IDENTIFIER", message="Expected an interface name.")
        parent = None
        if self.match_punctuation(":"):
            parent = self.collect_expression({"NEWLINE", ";"})
            if not parent.source:
                self.error("Expected a parent interface.", token)
        self.require_line_end()
        methods = []
        while not self.check("EOF") and not self.check("KEYWORD", "endinterface"):
            self.skip_newlines()
            if self.check("KEYWORD", "endinterface"):
                break
            if not self.check("KEYWORD", "def"):
                self.error("Interface bodies may contain method signatures only.")
            method = self.parse_function()
            if method.body.statements:
                self.error("Interface methods cannot contain implementations.")
            methods.append(method)
        self.expect("KEYWORD", "endinterface", "Expected 'endinterface'.")
        return InterfaceDef(line=token.line, name=name.value, parent=parent, methods=methods)


    def parse_try(self):
        token = self.expect("KEYWORD", "try")
        self.match_punctuation(":")
        self.require_line_end()
        body = Block(line=token.line, statements=self.parse_block({"catch", "finally", "endtry"}))
        error_name = None
        handler = None
        finally_body = None
        if self.match("KEYWORD", "catch"):
            if self.check("IDENTIFIER"):
                error_name = self.advance().value
            self.match_punctuation(":")
            self.require_line_end()
            handler = Block(line=token.line, statements=self.parse_block({"finally", "endtry"}))
        if self.match("KEYWORD", "finally"):
            self.match_punctuation(":")
            self.require_line_end()
            finally_body = Block(line=token.line, statements=self.parse_block({"endtry"}))
        if handler is None and finally_body is None:
            self.error("A try block requires catch or finally.", token)
        self.expect("KEYWORD", "endtry", "Expected 'endtry'.")
        return Try(line=token.line, body=body, error_name=error_name, handler=handler, finally_body=finally_body)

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

            if isinstance(parsed, ast.Call) and isinstance(parsed.func, ast.Attribute):
                return ExpressionStatement(line=token.line, expression=Expression(line=token.line, source=source))

            if (
                isinstance(parsed, ast.Call)
                and isinstance(parsed.func, ast.Name)
                and not parsed.keywords
                and not any(isinstance(argument, ast.Starred) for argument in parsed.args)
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

            if isinstance(parsed, ast.Call):
                return ExpressionStatement(line=token.line, expression=Expression(line=token.line, source=source))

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
                    elif token.type in ("OPERATOR", "KEYWORD") or self.is_punctuation(token):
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
