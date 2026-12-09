
import ast
import operator
import importlib.util
import re
import shutil
import sys

from pathlib import Path
from types import ModuleType

from lexer import Lexer
from parser import Parser, ParserError
from environment import Environment, EnvironmentError
from plugins import PluginManager, PluginError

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
)


class ChefError(Exception):
    def __init__(self, message, filename=None, line=None):
        self.message = message
        self.filename = filename
        self.line = line

        location = ""

        if filename:
            location += str(filename)

        if line is not None:
            location += f":{line}"

        super().__init__(
            f"{location}: {message}" if location else message
        )


class ReturnSignal(Exception):
    def __init__(self, value=None):
        self.value = value


class StopSignal(Exception):
    pass


class GoToSignal(Exception):
    def __init__(self, target):
        self.target = target


class ChefInterpreter:
    MAX_LOOP_ITERATIONS = 100000
    MAX_RECURSION_DEPTH = 100
    MAX_IMPORT_DEPTH = 50
    MAX_EXPONENT = 1000

    BINARY_OPERATORS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }

    UNARY_OPERATORS = {
        ast.UAdd: operator.pos,
        ast.USub: operator.neg,
        ast.Not: operator.not_,
    }

    COMPARISON_OPERATORS = {
        ast.Eq: operator.eq,
        ast.NotEq: operator.ne,
        ast.Lt: operator.lt,
        ast.LtE: operator.le,
        ast.Gt: operator.gt,
        ast.GtE: operator.ge,
        ast.In: lambda a, b: a in b,
        ast.NotIn: lambda a, b: a not in b,
        ast.Is: operator.is_,
        ast.IsNot: operator.is_not,
    }

    SAFE_BUILTINS = {
        "abs": abs,
        "all": all,
        "any": any,
        "bool": bool,
        "dict": dict,
        "float": float,
        "int": int,
        "len": len,
        "list": list,
        "max": max,
        "min": min,
        "round": round,
        "str": str,
        "sum": sum,
        "tuple": tuple,
        "type": type,
        "range": range,
    }

    def __init__(
        self,
        environment=None,
        output=None,
        input_function=None,
        command_handler=None,
        plugin_directory=None,
        base_directory=None,
    ):
        self.environment = (
            environment if environment is not None
            else Environment()
        )

        self.output = output or self.default_output
        self.input_function = input_function or input
        self.command_handler = command_handler

        self.base_directory = Path(
            base_directory or Path.cwd()
        ).resolve()

        self.plugin_directory = Path(
            plugin_directory or self.base_directory / "ChefPlugins"
        ).resolve()

        self.plugin_manager = PluginManager(
            self.plugin_directory
        )

        self.current_directory = self.base_directory
        self.current_filename = None

        self.import_stack = []
        self.import_cache = {}

        self.function_depth = 0
        self.loop_depth = 0
        self.goto_count = 0

        self.cancelled = False
        self.output_sinks = []

        self.labels = {}

        self.script_opened = False
        self.script_name = None
        self.script_path = None

    def default_output(self, value=""):
        print(value)

    def emit(self, value=""):
        value = self.format_value(value)

        if self.output_sinks:
            self.output_sinks[-1].append(value)
        else:
            self.output(value)

    def format_value(self, value):
        if value is True:
            return "true"

        if value is False:
            return "false"

        if value is None:
            return "null"

        if isinstance(value, list):
            return "[" + ", ".join(
                self.format_value(item)
                for item in value
            ) + "]"

        if isinstance(value, tuple):
            return "(" + ", ".join(
                self.format_value(item)
                for item in value
            ) + ")"

        if isinstance(value, dict):
            return "{" + ", ".join(
                f"{self.format_value(key)}: {self.format_value(item)}"
                for key, item in value.items()
            ) + "}"

        return str(value)

    def get_filesystem_function(self, name):
        functions = {
            "file_copy": self.file_copy,
            "file_move": self.file_move,
            "file_find": self.file_find,
            "file_head": self.file_head,
            "file_tail": self.file_tail,
            "file_count": self.file_count,
        }

        return functions.get(name)

    def file_copy(self, source, destination):
        source = self.resolve_path(source)
        destination = self.resolve_path(destination)

        if not source.is_file():
            raise ChefError(
                f"Source file does not exist: {source}"
            )

        if destination.is_dir():
            destination = destination / source.name

        destination.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        shutil.copy2(
            source,
            destination,
        )

        self.emit(
            f"Copied '{source}' to '{destination}'."
        )

        return str(destination)

    def file_move(self, source, destination):
        source = self.resolve_path(source)
        destination = self.resolve_path(destination)

        if not source.exists():
            raise ChefError(
                f"Source does not exist: {source}"
            )

        if destination.is_dir():
            destination = destination / source.name

        destination.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        result = shutil.move(
            str(source),
            str(destination),
        )

        self.emit(
            f"Moved '{source}' to '{result}'."
        )

        return str(result)

    def file_find(self, pattern, directory="."):
        directory = self.resolve_path(directory)

        if not directory.is_dir():
            raise ChefError(
                f"Directory does not exist: {directory}"
            )

        matches = sorted(
            directory.rglob(str(pattern)),
            key=lambda path: str(path).lower(),
        )

        results = []

        for path in matches:
            try:
                result = str(
                    path.relative_to(self.current_directory)
                )
            except ValueError:
                result = str(path)

            results.append(result)

        if not results:
            self.emit("No matches found.")

        else:
            for result in results:
                self.emit(result)

        return results

    def file_head(self, filename, amount=10):
        path = self.resolve_path(filename)

        if not path.is_file():
            raise ChefError(
                f"File does not exist: {path}"
            )

        amount = int(amount)

        if amount < 0:
            raise ChefError(
                "Line count cannot be negative."
            )

        lines = path.read_text(
            encoding="utf-8"
        ).splitlines()

        result = lines[:amount]

        for line in result:
            self.emit(line)

        return result

    def file_tail(self, filename, amount=10):
        path = self.resolve_path(filename)

        if not path.is_file():
            raise ChefError(
                f"File does not exist: {path}"
            )

        amount = int(amount)

        if amount < 0:
            raise ChefError(
                "Line count cannot be negative."
            )

        lines = path.read_text(
            encoding="utf-8"
        ).splitlines()

        result = lines[-amount:] if amount else []

        for line in result:
            self.emit(line)

        return result

    def file_count(self, filename):
        path = self.resolve_path(filename)

        if not path.is_file():
            raise ChefError(
                f"File does not exist: {path}"
            )

        content = path.read_text(
            encoding="utf-8"
        )

        result = {
            "lines": len(content.splitlines()),
            "words": len(content.split()),
            "characters": len(content),
        }

        self.emit(
            f"Lines: {result['lines']}"
        )

        self.emit(
            f"Words: {result['words']}"
        )

        self.emit(
            f"Characters: {result['characters']}"
        )

        return result

    def check_cancel(self):
        if self.cancelled:
            raise ChefError(
                "Execution cancelled.",
                self.current_filename,
            )

    def execute_source(self, source, filename=None):
        old_filename = self.current_filename

        try:
            parser = Parser.from_source(
                source,
                filename,
            )

            program = parser.parse()

            self.current_filename = filename

            return self.execute(program)

        except ParserError as error:
            raise ChefError(
                str(error),
                filename,
            ) from error

        except EnvironmentError as error:
            raise ChefError(
                str(error),
                filename,
            ) from error

        finally:
            self.current_filename = old_filename

    def execute(self, program):
        if not isinstance(program, Program):
            raise ChefError("Expected a Chef program.")

        return self.execute_block(
            Block(
                line=program.line,
                statements=program.statements,
            )
        )

    def execute_block(self, block):
        statements = block.statements
        result = None
        index = 0

        local_labels = {}

        for position, statement in enumerate(statements):
            if isinstance(statement, Label):
                local_labels[statement.name] = position

        previous_labels = self.labels

        self.labels = {
            **previous_labels,
            **local_labels,
        }

        try:
            while index < len(statements):
                self.check_cancel()

                statement = statements[index]

                try:
                    result = self.execute_node(statement)

                except GoToSignal as signal:
                    self.goto_count += 1

                    if self.goto_count > self.MAX_LOOP_ITERATIONS:
                        raise ChefError(
                            "Maximum go_to execution limit exceeded.",
                            self.current_filename,
                            getattr(statement, "line", None),
                        )

                    target = signal.target

                    if isinstance(target, str):
                        if target not in local_labels:
                            raise ChefError(
                                f"Label '{target}' does not exist in this block.",
                                self.current_filename,
                                getattr(statement, "line", None),
                            )

                        index = local_labels[target]
                        continue

                    if isinstance(target, bool) or not isinstance(target, int):
                        raise ChefError(
                            "go_to target must be a line number or label.",
                            self.current_filename,
                            getattr(statement, "line", None),
                        )

                    target_index = next(
                        (
                            position
                            for position, item in enumerate(statements)
                            if getattr(item, "line", None) == target
                        ),
                        None,
                    )

                    if target_index is None:
                        raise ChefError(
                            f"Line {target} does not exist in this block.",
                            self.current_filename,
                            getattr(statement, "line", None),
                        )

                    index = target_index
                    continue

                index += 1

            return result

        finally:
            self.labels = previous_labels

    def execute_node(self, node):
        self.check_cancel()

        try:
            if isinstance(node, Print):
                value = (
                    self.evaluate(node.expression)
                    if node.expression
                    else ""
                )

                self.emit(value)
                return value

            if isinstance(node, Input):
                value = self.input_function(
                    f"{node.name}: "
                )

                self.environment.assign(
                    node.name,
                    value,
                )

                return value

            if isinstance(node, Assignment):
                value = self.evaluate(node.expression)

                if node.declaration:
                    self.environment.declare(
                        node.name,
                        value,
                    )

                elif node.mode == "set":
                    self.environment.set(
                        node.name,
                        value,
                    )

                elif node.mode in ("+=", "-=", "*=", "/="):
                    operations = {
                        "+=": operator.add,
                        "-=": operator.sub,
                        "*=": operator.mul,
                        "/=": operator.truediv,
                    }

                    current_value = self.environment.get(
                        node.name
                    )

                    value = operations[node.mode](
                        current_value,
                        value,
                    )

                    self.environment.assign(
                        node.name,
                        value,
                    )

                else:
                    self.environment.assign(
                        node.name,
                        value,
                    )

                return value

            if isinstance(node, If):
                condition = self.evaluate(node.condition)

                if condition:
                    return self.execute_block(node.body)

                if node.else_body:
                    return self.execute_block(node.else_body)

                return None

            if isinstance(node, Repeat):
                return self.execute_repeat(node)

            if isinstance(node, While):
                return self.execute_while(node)

            if isinstance(node, FunctionDef):
                self.environment.define_function(
                    node.name,
                    node,
                )

                return None

            if isinstance(node, FunctionCall):
                arguments = [
                    self.evaluate(argument)
                    for argument in node.arguments
                ]

                return self.call_function(
                    node.name,
                    arguments,
                )

            if isinstance(node, Return):
                value = (
                    self.evaluate(node.expression)
                    if node.expression
                    else None
                )

                raise ReturnSignal(value)

            if isinstance(node, Import):
                return self.execute_import(node)

            if isinstance(node, Command):
                return self.execute_command(node)

            if isinstance(node, GoTo):
                target = self.evaluate(node.target)
                raise GoToSignal(target)

            if isinstance(node, Label):
                return None

            if isinstance(node, Throw):
                value = self.evaluate(node.expression)

                raise ChefError(
                    str(value),
                    self.current_filename,
                    node.line,
                )

            if isinstance(node, Exit):
                raise StopSignal()

            if isinstance(node, Composition):
                return self.execute_composition(node)

            if isinstance(node, AppendRedirection):
                return self.execute_redirection(node)

            if isinstance(node, ExpressionStatement):
                return self.evaluate(node.expression)

            if isinstance(node, Block):
                return self.execute_block(node)

            raise ChefError(
                f"Unsupported statement type: {type(node).__name__}.",
                self.current_filename,
                getattr(node, "line", None),
            )

        except ChefError:
            raise

        except (ReturnSignal, StopSignal, GoToSignal):
            raise

        except Exception as error:
            raise ChefError(
                str(error),
                self.current_filename,
                getattr(node, "line", None),
            ) from error

    def execute_repeat(self, node):
        count = self.evaluate(node.count)

        if isinstance(count, bool) or not isinstance(count, int):
            raise ChefError(
                "Repeat count must be an integer.",
                self.current_filename,
                node.line,
            )

        if count < 0:
            raise ChefError(
                "Repeat count cannot be negative.",
                self.current_filename,
                node.line,
            )

        if count > self.MAX_LOOP_ITERATIONS:
            raise ChefError(
                "Repeat iteration limit exceeded.",
                self.current_filename,
                node.line,
            )

        result = None

        self.loop_depth += 1

        try:
            for _ in range(count):
                self.check_cancel()
                result = self.execute_block(node.body)

        finally:
            self.loop_depth -= 1

        return result

    def execute_while(self, node):
        iterations = 0
        result = None

        self.loop_depth += 1

        try:
            while self.evaluate(node.condition):
                self.check_cancel()

                iterations += 1

                if iterations > self.MAX_LOOP_ITERATIONS:
                    raise ChefError(
                        "While loop iteration limit exceeded.",
                        self.current_filename,
                        node.line,
                    )

                result = self.execute_block(node.body)

        finally:
            self.loop_depth -= 1

        return result

    def execute_composition(self, node):
        if node.operator == "><":
            self.execute_node(node.right)
            return self.execute_node(node.left)

        if node.operator != ">>":
            raise ChefError(
                f"Unknown composition operator: {node.operator}.",
                self.current_filename,
                node.line,
            )

        operations = []
        current = node

        while (
            isinstance(current, Composition)
            and current.operator == ">>"
        ):
            operations.append(current.left)
            current = current.right

        if (
            isinstance(current, Repeat)
            and not current.body.statements
        ):
            count = self.evaluate(current.count)

            if isinstance(count, bool) or not isinstance(count, int):
                raise ChefError(
                    "Composition repeat count must be an integer.",
                    self.current_filename,
                    current.line,
                )

            if count < 0 or count > self.MAX_LOOP_ITERATIONS:
                raise ChefError(
                    "Composition repeat count is outside the allowed range.",
                    self.current_filename,
                    current.line,
                )

            result = None

            self.loop_depth += 1

            try:
                for _ in range(count):
                    self.check_cancel()

                    for operation in reversed(operations):
                        result = self.execute_node(operation)

            finally:
                self.loop_depth -= 1

            return result

        result = self.execute_node(current)

        for operation in reversed(operations):
            result = self.execute_node(operation)

        return result

    def execute_redirection(self, node):
        destination = self.evaluate(node.destination)

        if not isinstance(destination, str):
            raise ChefError(
                "Redirection destination must be a string.",
                self.current_filename,
                node.line,
            )

        path = self.resolve_path(destination)

        captured = []

        self.output_sinks.append(captured)

        try:
            self.execute_node(node.statement)

        finally:
            self.output_sinks.pop()

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with path.open(
            "a",
            encoding="utf-8",
        ) as file:
            for value in captured:
                file.write(value + "\n")

        return None

    def call_function(self, name, arguments):
        filesystem_function = self.get_filesystem_function(name)

        if filesystem_function is not None:
            return filesystem_function(*arguments)

        function = self.environment.get_function(name)

        if self.function_depth >= self.MAX_RECURSION_DEPTH:
            raise ChefError(
                "Maximum function recursion depth exceeded.",
                self.current_filename,
            )

        if len(arguments) != len(function.parameters):
            raise ChefError(
                f"Function '{name}' expects "
                f"{len(function.parameters)} arguments, "
                f"but received {len(arguments)}.",
                self.current_filename,
                function.line,
            )

        local = self.environment.child(
            f"function:{name}"
        )

        for parameter, value in zip(
            function.parameters,
            arguments,
        ):
            local.declare(parameter, value)

        previous_environment = self.environment

        self.environment = local
        self.function_depth += 1

        try:
            try:
                return self.execute_block(function.body)

            except ReturnSignal as signal:
                return signal.value

        finally:
            self.function_depth -= 1
            self.environment = previous_environment

    def execute_command(self, node):
        if self.command_handler is None:
            raise ChefError(
                f"Unknown command: {node.name}.",
                self.current_filename,
                node.line,
            )

        return self.command_handler(
            node.name,
            node.raw_arguments,
            self,
        )

    def execute_import(self, node):
        target = node.target

        if (
            isinstance(target, str)
            and len(target) >= 2
            and target[0] in ("'", '"')
            and target[-1] == target[0]
        ):
            try:
                target = ast.literal_eval(target)
            except (ValueError, SyntaxError):
                pass

        if node.is_plugin:
            return self.load_plugin(target)

        path = Path(target)

        if path.suffix.lower() != ".chef":
            path = path.with_suffix(".chef")

        if not path.is_absolute():
            parent = (
                Path(self.current_filename).parent
                if self.current_filename
                else self.current_directory
            )

            path = parent / path

        path = path.resolve()

        if (
            self.current_filename
            and Path(self.current_filename).resolve() == path
        ):
            raise ChefError(
                f"Circular import detected: {path}.",
                self.current_filename,
                node.line,
            )

        if path in self.import_stack:
            raise ChefError(
                f"Circular import detected: {path}.",
                self.current_filename,
                node.line,
            )

        if len(self.import_stack) >= self.MAX_IMPORT_DEPTH:
            raise ChefError(
                "Maximum import depth exceeded.",
                self.current_filename,
                node.line,
            )

        if not path.is_file():
            raise ChefError(
                f"Imported file does not exist: {path}.",
                self.current_filename,
                node.line,
            )

        previous_environment = self.environment

        if path in self.import_cache:
            exported_values, exported_functions = self.import_cache[path]

            for name, value in exported_values.items():
                previous_environment.assign(name, value)

            for name, function in exported_functions.items():
                previous_environment.define_function(name, function)

            return None

        try:
            source = path.read_text(
                encoding="utf-8"
            )

        except OSError as error:
            raise ChefError(
                f"Could not read imported file '{path}': {error}.",
                self.current_filename,
                node.line,
            ) from error

        imported_environment = previous_environment.child(
            f"import:{path.stem}"
        )

        previous_filename = self.current_filename
        previous_directory = self.current_directory

        self.environment = imported_environment
        self.current_filename = str(path)
        self.current_directory = path.parent

        self.import_stack.append(path)

        try:
            program = Parser.from_source(
                source,
                str(path),
            ).parse()

            result = self.execute(program)

            exported_values = imported_environment.local_snapshot()
            exported_functions = dict(imported_environment.functions)

            self.import_cache[path] = (
                exported_values,
                exported_functions,
            )

            for name, value in exported_values.items():
                previous_environment.assign(name, value)

            for name, function in exported_functions.items():
                previous_environment.define_function(name, function)

            return result

        finally:
            self.import_stack.pop()

            self.environment = previous_environment
            self.current_filename = previous_filename
            self.current_directory = previous_directory

    def load_plugin(self, name):
        try:
            module = self.plugin_manager.load(name)

            self.environment.define_plugin(
                name,
                module,
            )

            return module

        except PluginError as error:
            raise ChefError(
                str(error),
                self.current_filename,
            ) from error

    def resolve_path(self, path):
        path = Path(path)

        if not path.is_absolute():
            path = self.current_directory / path

        return path.resolve()

    def evaluate(self, expression):
        if expression is None:
            return None

        source = (
            expression.source
            if isinstance(expression, Expression)
            else str(expression)
        )

        source = self.normalise_expression(source)

        try:
            tree = ast.parse(
                source,
                mode="eval",
            )

        except SyntaxError as error:
            raise ChefError(
                f"Invalid expression: {error.msg}.",
                self.current_filename,
                getattr(expression, "line", None),
            ) from error

        return self.evaluate_ast(tree.body)

    def normalise_expression(self, source):
        result = []

        quote = None
        escaped = False
        index = 0

        while index < len(source):
            character = source[index]

            if quote:
                result.append(character)

                if escaped:
                    escaped = False

                elif character == "\\":
                    escaped = True

                elif character == quote:
                    quote = None

                index += 1
                continue

            if character in ("'", '"'):
                quote = character
                result.append(character)
                index += 1
                continue

            if character.isalpha() or character == "_":
                end = index + 1

                while end < len(source) and (
                    source[end].isalnum()
                    or source[end] == "_"
                ):
                    end += 1

                word = source[index:end]

                replacements = {
                    "true": "True",
                    "false": "False",
                    "null": "None",
                }

                result.append(
                    replacements.get(word, word)
                )

                index = end
                continue

            result.append(character)
            index += 1

        return "".join(result)

    def evaluate_ast(self, node):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str):
                return self.interpolate(node.value)

            return node.value

        if isinstance(node, ast.Name):
            filesystem_function = self.get_filesystem_function(
                node.id
            )

            if filesystem_function is not None:
                return filesystem_function

            if node.id in self.SAFE_BUILTINS:
                return self.SAFE_BUILTINS[node.id]

            if self.environment.has_function(node.id):
                return lambda *args: self.call_function(
                    node.id,
                    list(args),
                )

            if self.environment.has_plugin(node.id):
                return self.environment.get_plugin(node.id)

            return self.environment.get(node.id)

        if isinstance(node, ast.List):
            return [
                self.evaluate_ast(item)
                for item in node.elts
            ]

        if isinstance(node, ast.Tuple):
            return tuple(
                self.evaluate_ast(item)
                for item in node.elts
            )

        if isinstance(node, ast.Set):
            return {
                self.evaluate_ast(item)
                for item in node.elts
            }

        if isinstance(node, ast.Dict):
            return {
                self.evaluate_ast(key): self.evaluate_ast(value)
                for key, value in zip(node.keys, node.values)
            }

        if isinstance(node, ast.BinOp):
            operation = self.BINARY_OPERATORS.get(
                type(node.op)
            )

            if operation is None:
                raise ChefError(
                    "Unsupported binary operator."
                )

            left = self.evaluate_ast(node.left)
            right = self.evaluate_ast(node.right)

            if isinstance(node.op, ast.Pow):
                if abs(right) > self.MAX_EXPONENT:
                    raise ChefError(
                        "Exponent is too large."
                    )

            return operation(left, right)

        if isinstance(node, ast.UnaryOp):
            operation = self.UNARY_OPERATORS.get(
                type(node.op)
            )

            if operation is None:
                raise ChefError(
                    "Unsupported unary operator."
                )

            return operation(
                self.evaluate_ast(node.operand)
            )

        if isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                result = True

                for value in node.values:
                    result = self.evaluate_ast(value)

                    if not result:
                        return result

                return result

            if isinstance(node.op, ast.Or):
                result = False

                for value in node.values:
                    result = self.evaluate_ast(value)

                    if result:
                        return result

                return result

        if isinstance(node, ast.Compare):
            left = self.evaluate_ast(node.left)

            for operation_node, comparator in zip(
                node.ops,
                node.comparators,
            ):
                right = self.evaluate_ast(comparator)

                operation = self.COMPARISON_OPERATORS.get(
                    type(operation_node)
                )

                if operation is None:
                    raise ChefError(
                        "Unsupported comparison operator."
                    )

                if not operation(left, right):
                    return False

                left = right

            return True

        if isinstance(node, ast.IfExp):
            if self.evaluate_ast(node.test):
                return self.evaluate_ast(node.body)

            return self.evaluate_ast(node.orelse)

        if isinstance(node, ast.Subscript):
            value = self.evaluate_ast(node.value)
            index = self.evaluate_ast(node.slice)

            return value[index]

        if isinstance(node, ast.Slice):
            lower = (
                self.evaluate_ast(node.lower)
                if node.lower else None
            )

            upper = (
                self.evaluate_ast(node.upper)
                if node.upper else None
            )

            step = (
                self.evaluate_ast(node.step)
                if node.step else None
            )

            return slice(lower, upper, step)

        if isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                raise ChefError(
                    "Private attributes are not accessible."
                )

            value = self.evaluate_ast(node.value)

            if isinstance(value, dict):
                if node.attr in value:
                    return value[node.attr]

                raise ChefError(
                    f"Dictionary key '{node.attr}' does not exist."
                )

            if not self.is_plugin_object(value):
                raise ChefError(
                    "Attribute access is restricted to imported plugins."
                )

            if not hasattr(value, node.attr):
                raise ChefError(
                    f"Plugin attribute '{node.attr}' does not exist."
                )

            return getattr(value, node.attr)

        if isinstance(node, ast.Call):
            function = self.evaluate_ast(node.func)

            if not callable(function):
                raise ChefError(
                    "Expression target is not callable."
                )

            arguments = [
                self.evaluate_ast(argument)
                for argument in node.args
            ]

            keyword_arguments = {}

            for keyword in node.keywords:
                if keyword.arg is None:
                    raise ChefError(
                        "Unpacking keyword arguments is not supported."
                    )

                keyword_arguments[keyword.arg] = (
                    self.evaluate_ast(keyword.value)
                )

            return function(
                *arguments,
                **keyword_arguments,
            )

        raise ChefError(
            f"Unsupported expression: {type(node).__name__}."
        )

    def is_plugin_object(self, value):
        if not isinstance(value, ModuleType):
            return False

        environment = self.environment

        while environment is not None:
            if any(
                plugin is value
                for plugin in environment.plugins.values()
            ):
                return True

            environment = environment.parent

        return False

    def interpolate(self, value):
        pattern = re.compile(
            r"\{([^{}]+)\}"
        )

        def replace(match):
            expression = match.group(1)

            try:
                result = self.evaluate(
                    Expression(source=expression)
                )

                return self.format_value(result)

            except ChefError:
                return match.group(0)

        return pattern.sub(replace, value)

    @property
    def current_directory(self):
        return self._current_directory

    @current_directory.setter
    def current_directory(self, value):
        self._current_directory = Path(value).resolve()
