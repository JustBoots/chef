
import os
import sys
import re
import ast
import shlex
import shutil
import subprocess
import operator
import argparse
import importlib.util
import threading
import traceback

from pathlib import Path
from typing import Dict, List, Any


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

        super().__init__(f"{location}: {message}" if location else message)


class ReturnSignal(Exception):
    def __init__(self, value=None):
        self.value = value


class GotoSignal(Exception):
    def __init__(self, line):
        self.line = line


class StopSignal(Exception):
    pass


class ChefTerminal:

    VERSION = "4.0.0"
    MAX_COMMAND_DEPTH = 50
    MAX_LOOP_ITERATIONS = 100000
    MAX_GOTO_ITERATIONS = 100000
    MAX_RECURSION_DEPTH = 100

    METADATA_FIELDS = (
        "Description",
        "Author",
        "Version",
        "Usage",
        "Aliases"
    )

    def __init__(self):

        self.current_dir = Path.cwd()
        self.previous_dir = self.current_dir
        self.home_dir = Path.home()
        self.base_dir = Path(__file__).resolve().parent

        self.command_dir = self.base_dir / "ChefCommands"
        self.plugin_dir = self.base_dir / "ChefPlugins"

        self.history = []

        self.commands: Dict[str, dict] = {}
        self.aliases: Dict[str, str] = {}

        self.variables: Dict[str, Any] = {}
        self.functions: Dict[str, dict] = {}
        self.plugins: Dict[str, Any] = {}

        self.running = True
        self.script_running = False

        self.script_filename = None
        self.script_lines = []
        self.script_opened = False

        self.function_depth = 0
        self.command_depth = 0
        self.goto_count = 0

        self.cancelled = False

    # =========================================================
    # GENERAL UTILITIES
    # =========================================================

    def parse_arguments(self, command):
        try:
            return shlex.split(command, posix=False)
        except ValueError as error:
            raise ValueError(f"Invalid command syntax: {error}")

    def clean_argument(self, value):

        if len(value) >= 2:
            if value[0] == value[-1] and value[0] in ("'", '"'):
                return value[1:-1]

        return value

    def parse_command_argument(self, value):
        value = str(value).strip()

        if len(value) >= 2 and value[0] == value[-1]:
            if value[0] in ("'", '"'):
                return value[1:-1]

        if re.fullmatch(r"[+-]?\d+", value):
            return int(value)

        if re.fullmatch(r"[+-]?(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?", value):
            return float(value)

        return value

    def resolve_path(self, path):

        path = str(path)

        if path == "~":
            return self.home_dir

        if path.startswith("~/") or path.startswith("~\\"):
            path = str(self.home_dir / path[2:])

        result = Path(path)

        if not result.is_absolute():
            result = self.current_dir / result

        return result.resolve()

    def format_value(self, value):

        if isinstance(value, bool):
            return "true" if value else "false"

        if value is None:
            return "null"

        if isinstance(value, list):
            return "[" + ", ".join(
                self.format_value(item) for item in value
            ) + "]"

        if isinstance(value, tuple):
            return "(" + ", ".join(
                self.format_value(item) for item in value
            ) + ")"

        return str(value)

    def check_cancel(self):

        if self.cancelled:
            raise StopSignal()

        if not self.script_running:
            return

        if os.name == "nt":

            try:
                import msvcrt

                while msvcrt.kbhit():

                    character = msvcrt.getch()

                    if character == b"\x1b":
                        self.cancelled = True
                        raise StopSignal()

            except ImportError:
                pass

    def interpolate(self, text):

        def replace(match):

            expression = match.group(1).strip()

            try:
                value = self.evaluate(expression)
                return self.format_value(value)

            except Exception:
                return match.group(0)

        return re.sub(
            r"\{([^{}]+)\}",
            replace,
            str(text)
        )

    # =========================================================
    # CHEF FILE PARSER
    # =========================================================

    def parse_file(self, source, filename=None):

        lines = source.splitlines()

        metadata = {
            "Description": "",
            "Author": "",
            "Version": "",
            "Usage": "",
            "Aliases": []
        }

        functions = {}
        clean_lines = list(lines)

        index = 0

        while index < len(lines):

            stripped = lines[index].strip()

            if not stripped or stripped.startswith("#"):
                index += 1
                continue

            matched_metadata = False

            for field in self.METADATA_FIELDS:

                if stripped.lower().startswith(field.lower() + ":"):

                    value = stripped.split(":", 1)[1].strip()

                    if field == "Aliases":

                        value = value.strip().strip("[]")

                        metadata[field] = [
                            item.strip().strip('"').strip("'")
                            for item in value.split(",")
                            if item.strip()
                        ]

                    else:
                        metadata[field] = value.strip('"').strip("'")

                    clean_lines[index] = ""
                    matched_metadata = True
                    break

            if matched_metadata:
                index += 1
                continue

            if stripped.startswith("def "):

                match = re.match(
                    r"def\s+([A-Za-z_][A-Za-z0-9_]*)"
                    r"(?:\s*\((.*?)\))?\s*:?\s*$",
                    stripped
                )

                if not match:
                    raise ChefError(
                        "Invalid function definition.",
                        filename,
                        index + 1
                    )

                name = match.group(1)

                if name in functions:
                    raise ChefError(
                        f"Duplicate function: {name}",
                        filename,
                        index + 1
                    )

                parameters = []

                if match.group(2):
                    parameters = [
                        item.strip()
                        for item in match.group(2).split(",")
                        if item.strip()
                    ]

                for parameter in parameters:

                    if not re.match(
                        r"^[A-Za-z_][A-Za-z0-9_]*$",
                        parameter
                    ):
                        raise ChefError(
                            f"Invalid parameter: {parameter}",
                            filename,
                            index + 1
                        )

                function_end = self.find_block(
                    lines,
                    index + 1,
                    len(lines),
                    {"endef"}
                )

                functions[name] = {
                    "parameters": parameters,
                    "body": lines[index + 1:function_end],
                    "line": index + 1
                }

                for position in range(index, function_end + 1):
                    clean_lines[position] = ""

                index = function_end + 1
                continue

            index += 1

        return {
            "metadata": metadata,
            "functions": functions,
            "lines": clean_lines,
            "filename": filename
        }

    def find_block(self, lines, start, end, terminators):

        depth = 0

        for index in range(start, end):

            stripped = lines[index].strip()

            if not stripped or stripped.startswith("#"):
                continue

            if re.match(
                r"^(if|repeat|while|def)\b",
                stripped
            ):
                depth += 1

            elif stripped in (
                "endif",
                "endrepeat",
                "endwhile",
                "endef"
            ):

                if depth == 0:

                    if stripped in terminators:
                        return index

                else:
                    depth -= 1

            elif stripped == "else" and depth == 0:

                if "else" in terminators:
                    return index

        raise ChefError(
            f"Missing block terminator: {', '.join(terminators)}",
            self.script_filename
        )

    # =========================================================
    # EXPRESSION ENGINE
    # =========================================================

    def evaluate(self, expression, filename=None, line=None):

        expression = str(expression).strip()

        expression = re.sub(
            r"\btrue\b",
            "True",
            expression,
            flags=re.IGNORECASE
        )

        expression = re.sub(
            r"\bfalse\b",
            "False",
            expression,
            flags=re.IGNORECASE
        )

        expression = re.sub(
            r"\bnull\b",
            "None",
            expression,
            flags=re.IGNORECASE
        )

        operators = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.FloorDiv: operator.floordiv,
            ast.Mod: operator.mod,
            ast.Pow: operator.pow,
            ast.Eq: operator.eq,
            ast.NotEq: operator.ne,
            ast.Lt: operator.lt,
            ast.LtE: operator.le,
            ast.Gt: operator.gt,
            ast.GtE: operator.ge
        }

        def evaluate_node(node):

            if isinstance(node, ast.Constant):
                return node.value

            if isinstance(node, ast.Name):

                if node.id in self.variables:
                    return self.variables[node.id]

                if node.id in ("True", "False", "None"):
                    return {
                        "True": True,
                        "False": False,
                        "None": None
                    }[node.id]

                if node.id in self.plugins:
                    return self.plugins[node.id]

                raise ValueError(
                    f"Undefined variable: {node.id}"
                )

            if isinstance(node, ast.List):
                return [
                    evaluate_node(item) for item in node.elts
                ]

            if isinstance(node, ast.Tuple):
                return tuple(
                    evaluate_node(item) for item in node.elts
                )

            if isinstance(node, ast.Dict):
                return {
                    evaluate_node(key): evaluate_node(value)
                    for key, value in zip(node.keys, node.values)
                }

            if isinstance(node, ast.BinOp):

                operation = operators.get(type(node.op))

                if operation is None:
                    raise ValueError("Unsupported operator.")

                return operation(
                    evaluate_node(node.left),
                    evaluate_node(node.right)
                )

            if isinstance(node, ast.UnaryOp):

                value = evaluate_node(node.operand)

                if isinstance(node.op, ast.USub):
                    return -value

                if isinstance(node.op, ast.UAdd):
                    return +value

                if isinstance(node.op, ast.Not):
                    return not value

                raise ValueError("Unsupported unary operator.")

            if isinstance(node, ast.BoolOp):

                if isinstance(node.op, ast.And):

                    for item in node.values:
                        value = evaluate_node(item)

                        if not value:
                            return value

                    return True

                if isinstance(node.op, ast.Or):

                    for item in node.values:
                        value = evaluate_node(item)

                        if value:
                            return value

                    return False

            if isinstance(node, ast.Compare):

                left = evaluate_node(node.left)

                for operation, comparator in zip(
                    node.ops,
                    node.comparators
                ):

                    right = evaluate_node(comparator)

                    function = operators.get(type(operation))

                    if function is None:
                        raise ValueError(
                            "Unsupported comparison."
                        )

                    if not function(left, right):
                        return False

                    left = right

                return True

            if isinstance(node, ast.Attribute):

                parent = evaluate_node(node.value)

                if node.attr.startswith("_"):
                    raise ValueError(
                        "Private attributes cannot be accessed."
                    )

                if not (
                    parent in self.plugins.values()
                    or parent in self.functions.values()
                ):
                    raise ValueError(
                        "Attribute access is only allowed on imported plugins."
                    )

                return getattr(parent, node.attr)

            if isinstance(node, ast.Call):

                arguments = [
                    evaluate_node(item)
                    for item in node.args
                ]

                if isinstance(node.func, ast.Name):

                    name = node.func.id

                    if name in self.functions:
                        return self.call_function(name, arguments)

                    raise ValueError(
                        f"Unknown function: {name}"
                    )

                if isinstance(node.func, ast.Attribute):

                    parent = evaluate_node(node.func.value)
                    function = getattr(parent, node.func.attr)

                    if not callable(function):
                        raise ValueError(
                            f"{node.func.attr} is not callable."
                        )

                    return function(*arguments)

                raise ValueError("Unsupported function call.")

            raise ValueError(
                f"Unsupported expression: {type(node).__name__}"
            )

        try:

            tree = ast.parse(expression, mode="eval")

            return evaluate_node(tree.body)

        except ChefError:
            raise

        except Exception as error:

            raise ChefError(
                str(error),
                filename or self.script_filename,
                line
            )

    # =========================================================
    # PYTHON PLUGINS
    # =========================================================

    def load_plugin(self, name):

        if name in self.plugins:
            return self.plugins[name]

        if not re.match(
            r"^[A-Za-z_][A-Za-z0-9_]*$",
            name
        ):
            raise ChefError(f"Invalid plugin name: {name}")

        plugin_file = self.plugin_dir / f"{name}.py"

        if not plugin_file.is_file():
            raise ChefError(
                f"Python plugin not found: {name}"
            )

        try:

            specification = importlib.util.spec_from_file_location(
                f"chef_plugin_{name}",
                plugin_file
            )

            if specification is None or specification.loader is None:
                raise ImportError("Unable to create plugin loader.")

            module = importlib.util.module_from_spec(specification)

            specification.loader.exec_module(module)

            self.plugins[name] = module

            return module

        except Exception as error:

            raise ChefError(
                f"Failed to load plugin '{name}': {error}"
            )

    def import_chef_file(self, filename):

        path = self.resolve_path(filename)

        if not path.is_file():
            raise ChefError(f"Import not found: {filename}")

        if path.suffix.lower() != ".chef":
            raise ChefError("Chef imports must use .chef files.")

        source = path.read_text(encoding="utf-8")

        previous_filename = self.script_filename
        previous_lines = self.script_lines
        previous_dir = self.current_dir

        self.script_filename = path
        self.current_dir = path.parent

        try:

            parsed = self.parse_file(source, path)

            self.functions.update(parsed["functions"])

            self.execute_range(
                parsed["lines"],
                0,
                len(parsed["lines"])
            )

        finally:

            self.script_filename = previous_filename
            self.script_lines = previous_lines
            self.current_dir = previous_dir

    # =========================================================
    # FUNCTION EXECUTION
    # =========================================================

    def call_function(self, name, arguments):

        if name not in self.functions:
            raise ChefError(f"Unknown function: {name}")

        if self.function_depth >= self.MAX_RECURSION_DEPTH:
            raise ChefError("Maximum function recursion exceeded.")

        function = self.functions[name]
        parameters = function["parameters"]

        if len(arguments) != len(parameters):
            raise ChefError(
                f"Function '{name}' expects "
                f"{len(parameters)} arguments, "
                f"received {len(arguments)}."
            )

        previous_variables = self.variables.copy()
        previous_arguments = getattr(self, "function_arguments", [])

        self.function_depth += 1
        self.function_arguments = arguments

        try:

            for parameter, argument in zip(parameters, arguments):
                self.variables[parameter] = argument

            try:

                self.execute_range(
                    function["body"],
                    0,
                    len(function["body"])
                )

            except ReturnSignal as result:
                return result.value

            return None

        finally:

            self.variables = previous_variables
            self.function_arguments = previous_arguments
            self.function_depth -= 1

    # =========================================================
    # SCRIPT EXECUTION
    # =========================================================

    def run_file(self, file_path, opened=False):

        file_path = Path(file_path).resolve()

        if not file_path.is_file():
            raise ChefError(f"Script not found: {file_path}")

        if file_path.suffix.lower() != ".chef":
            raise ChefError("Only .chef files can be executed.")

        source = file_path.read_text(encoding="utf-8")

        old_dir = self.current_dir
        old_filename = self.script_filename
        old_opened = self.script_opened

        self.current_dir = file_path.parent
        self.script_filename = file_path
        self.script_opened = bool(opened)

        self.script_running = True
        self.cancelled = False
        self.goto_count = 0

        self.variables = {}
        self.functions = {}
        self.plugins = {}

        self.variables["opened"] = self.script_opened
        self.variables["script_name"] = file_path.name
        self.variables["script_path"] = str(file_path)

        print("=" * 50)
        print("             CHEF SCRIPT RUNNER")
        print("=" * 50)
        print(f"File: {file_path.name}")
        print("Press Ctrl+C or Escape to stop the script.\n")

        try:

            self.execute_script(source)

            if not self.cancelled:
                print("\nScript completed successfully.")

        except StopSignal:
            print("\n[SCRIPT CANCELLED] Execution stopped.")

        except KeyboardInterrupt:
            print("\n[SCRIPT CANCELLED] Execution stopped.")

        except ChefError as error:
            print(f"\n[CHEF ERROR] {error}")
            raise

        except Exception as error:
            print(f"\n[RUNTIME ERROR] {error}")
            raise

        finally:

            self.current_dir = old_dir
            self.script_filename = old_filename
            self.script_opened = old_opened
            self.script_running = False

    def execute_script(self, source):

        parsed = self.parse_file(
            source,
            self.script_filename
        )

        self.functions.update(parsed["functions"])

        lines = parsed["lines"]
        self.script_lines = lines

        start = 0

        while start < len(lines):

            self.check_cancel()

            try:

                self.execute_range(
                    lines,
                    start,
                    len(lines)
                )

                break

            except GotoSignal as jump:

                self.goto_count += 1

                if self.goto_count > self.MAX_GOTO_ITERATIONS:
                    raise ChefError(
                        "Maximum go_to jump limit exceeded.",
                        self.script_filename,
                        jump.line
                    )

                if jump.line < 1 or jump.line > len(lines):
                    raise ChefError(
                        f"go_to target out of range: {jump.line}",
                        self.script_filename
                    )

                start = jump.line - 1

    def execute_range(self, lines, start, end, depth=0):

        if depth > self.MAX_COMMAND_DEPTH:
            raise ChefError(
                "Maximum execution depth exceeded.",
                self.script_filename
            )

        index = start

        while index < end:

            self.check_cancel()

            raw = lines[index]
            line_number = index + 1
            line = raw.strip()

            if not line or line.startswith("#"):
                index += 1
                continue

            try:

                # -------------------------------------------------
                # VARIABLES
                # -------------------------------------------------

                if line.startswith("let "):

                    match = re.match(
                        r"let\s+([A-Za-z_]\w*)\s*=\s*(.+)",
                        line
                    )

                    if not match:
                        raise ValueError(
                            "Invalid variable declaration."
                        )

                    name, expression = match.groups()

                    if name in (
                        "opened",
                        "script_name",
                        "script_path"
                    ):
                        raise ValueError(
                            f"'{name}' is a reserved variable."
                        )

                    self.variables[name] = self.evaluate(
                        expression,
                        self.script_filename,
                        line_number
                    )

                elif line.startswith("set "):

                    match = re.match(
                        r"set\s+([A-Za-z_]\w*)\s*=\s*(.+)",
                        line
                    )

                    if not match:
                        raise ValueError(
                            "Invalid variable assignment."
                        )

                    name, expression = match.groups()

                    if name not in self.variables:
                        raise ValueError(
                            f"Undefined variable: {name}"
                        )

                    if name in (
                        "opened",
                        "script_name",
                        "script_path"
                    ):
                        raise ValueError(
                            f"'{name}' is read-only."
                        )

                    self.variables[name] = self.evaluate(
                        expression,
                        self.script_filename,
                        line_number
                    )

                # -------------------------------------------------
                # OUTPUT
                # -------------------------------------------------

                elif line.startswith("print ") or line == "print":

                    expression = line[5:].strip()

                    if not expression:
                        print()
                    elif (
                        expression.startswith('"')
                        and expression.endswith('"')
                    ) or (
                        expression.startswith("'")
                        and expression.endswith("'")
                    ):

                        value = expression[1:-1]
                        print(self.interpolate(value))

                    else:

                        value = self.evaluate(
                            expression,
                            self.script_filename,
                            line_number
                        )

                        print(self.format_value(value))

                # -------------------------------------------------
                # INPUT
                # -------------------------------------------------

                elif line.startswith("input "):

                    name = line[6:].strip()

                    if not re.match(r"^[A-Za-z_]\w*$", name):
                        raise ValueError(
                            "Invalid input variable name."
                        )

                    self.variables[name] = input()

                # -------------------------------------------------
                # CONDITIONALS
                # -------------------------------------------------

                elif line.startswith("if "):

                    block_end = self.find_block(
                        lines,
                        index + 1,
                        end,
                        {"else", "endif"}
                    )

                    condition = self.evaluate(
                        line[3:],
                        self.script_filename,
                        line_number
                    )

                    else_index = None

                    if lines[block_end].strip() == "else":

                        else_index = self.find_block(
                            lines,
                            block_end + 1,
                            end,
                            {"endif"}
                        )

                        endif_index = else_index

                    else:
                        endif_index = block_end

                    if condition:

                        true_end = (
                            block_end
                            if else_index is not None
                            else endif_index
                        )

                        self.execute_range(
                            lines,
                            index + 1,
                            true_end,
                            depth + 1
                        )

                    elif else_index is not None:

                        self.execute_range(
                            lines,
                            block_end + 1,
                            endif_index,
                            depth + 1
                        )

                    index = endif_index

                # -------------------------------------------------
                # REPEAT
                # -------------------------------------------------

                elif line.startswith("repeat "):

                    block_end = self.find_block(
                        lines,
                        index + 1,
                        end,
                        {"endrepeat"}
                    )

                    count = self.evaluate(
                        line[7:],
                        self.script_filename,
                        line_number
                    )

                    if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                        raise ValueError(
                            "Repeat count must be a non-negative integer."
                        )

                    if count > self.MAX_LOOP_ITERATIONS:
                        raise ValueError(
                            "Loop iteration limit exceeded."
                        )

                    for _ in range(count):

                        self.check_cancel()

                        self.execute_range(
                            lines,
                            index + 1,
                            block_end,
                            depth + 1
                        )

                    index = block_end

                # -------------------------------------------------
                # WHILE
                # -------------------------------------------------

                elif line.startswith("while "):

                    block_end = self.find_block(
                        lines,
                        index + 1,
                        end,
                        {"endwhile"}
                    )

                    iterations = 0

                    while self.evaluate(
                        line[6:],
                        self.script_filename,
                        line_number
                    ):

                        self.check_cancel()

                        iterations += 1

                        if iterations > self.MAX_LOOP_ITERATIONS:
                            raise ValueError(
                                "Loop iteration limit exceeded."
                            )

                        self.execute_range(
                            lines,
                            index + 1,
                            block_end,
                            depth + 1
                        )

                    index = block_end

                # -------------------------------------------------
                # FUNCTION DEFINITIONS
                # -------------------------------------------------

                elif line.startswith("def "):

                    function_end = self.find_block(
                        lines,
                        index + 1,
                        end,
                        {"endef"}
                    )

                    index = function_end

                # -------------------------------------------------
                # FUNCTION CALLS
                # -------------------------------------------------

                elif re.match(
                    r"^[A-Za-z_]\w*\s*\(.*\)$",
                    line
                ):

                    self.evaluate(
                        line,
                        self.script_filename,
                        line_number
                    )

                # -------------------------------------------------
                # IMPORTS
                # -------------------------------------------------

                elif line.startswith("import "):

                    module = line[7:].strip()

                    if (
                        module.startswith('"')
                        or module.startswith("'")
                    ):

                        filename = module[1:-1]

                        self.import_chef_file(filename)

                    else:

                        if not re.match(
                            r"^[A-Za-z_][A-Za-z0-9_]*$",
                            module
                        ):
                            raise ValueError(
                                "Invalid import name."
                            )

                        self.load_plugin(module)

                # -------------------------------------------------
                # GO_TO
                # -------------------------------------------------

                elif line.startswith("go_to "):

                    target = self.evaluate(
                        line[6:].strip(),
                        self.script_filename,
                        line_number
                    )

                    if not isinstance(target, int) or isinstance(target, bool):
                        raise ValueError(
                            "go_to requires an integer line number."
                        )

                    raise GotoSignal(target)

                # -------------------------------------------------
                # RETURN
                # -------------------------------------------------

                elif line == "return":

                    raise ReturnSignal()

                elif line.startswith("return "):

                    value = self.evaluate(
                        line[7:].strip(),
                        self.script_filename,
                        line_number
                    )

                    raise ReturnSignal(value)

                # -------------------------------------------------
                # THROW
                # -------------------------------------------------

                elif line.startswith("throw "):

                    message = line[6:].strip()

                    if (
                        message.startswith('"')
                        or message.startswith("'")
                    ):
                        message = message[1:-1]
                    else:
                        message = self.evaluate(
                            message,
                            self.script_filename,
                            line_number
                        )

                    raise ValueError(str(message))

                # -------------------------------------------------
                # EXIT
                # -------------------------------------------------

                elif line == "exit":

                    raise StopSignal()

                # -------------------------------------------------
                # LABELS
                # -------------------------------------------------

                elif line.endswith(":"):

                    label = line[:-1].strip()

                    if not re.match(
                        r"^[A-Za-z_][A-Za-z0-9_]*$",
                        label
                    ):
                        raise ValueError("Invalid label.")

                # -------------------------------------------------
                # BUILT-IN / CUSTOM COMMANDS
                # -------------------------------------------------

                else:

                    formatted = line

                    arguments = getattr(
                        self,
                        "function_arguments",
                        []
                    )

                    formatted = formatted.replace(
                        "$*",
                        " ".join(str(item) for item in arguments)
                    )

                    for argument_index, argument in enumerate(arguments, 1):
                        formatted = formatted.replace(
                            f"${argument_index}",
                            str(argument)
                        )

                    formatted = self.interpolate(formatted)

                    result = self.run_command(formatted)

                    if result:
                        print(result)

            except (
                ReturnSignal,
                GotoSignal,
                StopSignal,
                StopIteration
            ):
                raise

            except ChefError:
                raise

            except Exception as error:

                raise ChefError(
                    str(error),
                    self.script_filename,
                    line_number
                )

            index += 1

    # =========================================================
    # BUILT-IN COMMANDS
    # =========================================================

    def command_ls(self, args):

        target = (
            self.resolve_path(args[0])
            if args else self.current_dir
        )

        if not target.exists():
            return f"[ERROR] Path not found: {target}"

        if target.is_file():
            return target.name

        try:

            entries = sorted(
                target.iterdir(),
                key=lambda item: (
                    not item.is_dir(),
                    item.name.lower()
                )
            )

            output = []

            for entry in entries:

                if entry.is_dir():
                    output.append(f"<DIR>  {entry.name}")
                else:
                    output.append(
                        f"       {entry.name:<30} "
                        f"{entry.stat().st_size:>10} bytes"
                    )

            return "\n".join(output) if output else "Directory is empty."

        except OSError as error:
            return f"[ERROR] {error}"

    def command_tree(self, args):

        target = (
            self.resolve_path(args[0])
            if args else self.current_dir
        )

        if not target.is_dir():
            return "[ERROR] Not a directory."

        output = [target.name]

        def walk(directory, prefix="", depth=0):

            if depth >= 5:
                return

            try:
                entries = sorted(
                    directory.iterdir(),
                    key=lambda item: (
                        not item.is_dir(),
                        item.name.lower()
                    )
                )
            except OSError:
                return

            for index, entry in enumerate(entries):

                last = index == len(entries) - 1

                output.append(
                    prefix
                    + ("└── " if last else "├── ")
                    + entry.name
                )

                if entry.is_dir():

                    walk(
                        entry,
                        prefix + ("    " if last else "│   "),
                        depth + 1
                    )

        walk(target)

        return "\n".join(output)

    def command_cat(self, args):

        if not args:
            return "[ERROR] Usage: cat <file>"

        output = []

        for filename in args:

            target = self.resolve_path(
                self.clean_argument(filename)
            )

            try:
                output.append(
                    target.read_text(encoding="utf-8")
                )

            except OSError as error:
                output.append(f"[ERROR] {error}")

        return "\n".join(output)

    def command_mkdir(self, args):

        if not args:
            return "[ERROR] Usage: mkdir <directory>"

        for item in args:

            try:
                self.resolve_path(
                    self.clean_argument(item)
                ).mkdir(parents=True, exist_ok=True)

            except OSError as error:
                return f"[ERROR] {error}"

        return ""

    def command_touch(self, args):

        if not args:
            return "[ERROR] Usage: touch <file>"

        for item in args:

            try:

                target = self.resolve_path(
                    self.clean_argument(item)
                )

                target.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                target.touch(exist_ok=True)

            except OSError as error:
                return f"[ERROR] {error}"

        return ""

    def command_rm(self, args):

        if not args:
            return "[ERROR] Usage: rm [-r] <file>"

        recursive = "-r" in args

        targets = [
            item for item in args
            if item != "-r"
        ]

        for item in targets:

            target = self.resolve_path(
                self.clean_argument(item)
            )

            try:

                if target.is_dir():

                    if not recursive:
                        return "[ERROR] Use rm -r for directories."

                    shutil.rmtree(target)

                elif target.exists():
                    target.unlink()

                else:
                    return f"[ERROR] Not found: {item}"

            except OSError as error:
                return f"[ERROR] {error}"

        return ""

    def command_help(self, args):

        if args:

            name = self.resolve_command(args[0])

            if name in self.commands:

                command = self.commands[name]

                return (
                    f"Command: {name}\n"
                    f"Description: {command.get('Description', '')}\n"
                    f"Author: {command.get('Author', '')}\n"
                    f"Version: {command.get('Version', '')}\n"
                    f"Usage: {command.get('Usage', '')}\n"
                    f"Aliases: {', '.join(command.get('Aliases', []))}"
                )

            return f"Unknown command: {name}"

        print("\nCHEF TERMINAL COMMANDS")
        print("=" * 50)

        commands = {
            "help": "Display command help",
            "cd": "Change directory",
            "pwd": "Display current directory",
            "ls": "List directory contents",
            "dir": "List directory contents",
            "tree": "Display directory tree",
            "cat": "Display file contents",
            "mkdir": "Create directory",
            "touch": "Create file",
            "rm": "Remove file or directory",
            "echo": "Display text",
            "history": "Display command history",
            "clear": "Clear terminal",
            "exit": "Exit Chef Terminal"
        }

        for name, description in commands.items():
            print(f"  {name:<14} {description}")

        print("\nCUSTOM COMMANDS")

        for name, command in sorted(self.commands.items()):

            aliases = command.get("Aliases", [])

            print(
                f"  {name:<14} "
                f"{command.get('Description', '')}"
                f"{' [' + ', '.join(aliases) + ']' if aliases else ''}"
            )

        print()

        return ""

    # =========================================================
    # CUSTOM COMMAND LOADING
    # =========================================================

    def resolve_command(self, name):
        return self.aliases.get(name, name)

    def load_commands_from_directory(self, directory):

        path = Path(directory)

        if not path.is_absolute():
            path = self.base_dir / path

        commands = {}

        if not path.is_dir():
            print(f"[WARNING] Directory not found: {path}")
            return commands

        for file in sorted(path.glob("*.chef")):

            try:

                source = file.read_text(encoding="utf-8")
                parsed = self.parse_file(source, file)

                for name, function in parsed["functions"].items():

                    if name in commands:
                        print(
                            f"[WARNING] Duplicate command: {name}"
                        )
                        continue

                    commands[name] = {
                        **parsed["metadata"],
                        **function,
                        "func": name,
                        "file": file
                    }

                    print(f"  Loaded {name} ({file.name})")

            except Exception as error:
                print(
                    f"[ERROR] Failed to load {file.name}: {error}"
                )

        return commands

    def register_commands(self, commands):

        self.commands.update(commands)
        self.aliases.clear()

        for name, command in self.commands.items():

            for alias in command.get("Aliases", []):

                if alias in self.commands:
                    print(f"[WARNING] Alias conflict: {alias}")
                    continue

                if alias in self.aliases:
                    print(f"[WARNING] Duplicate alias: {alias}")
                    continue

                self.aliases[alias] = name

    def load_all_commands(self):

        print("\nLoading Chef commands...")

        base = self.load_commands_from_directory(
            self.command_dir / "Base"
        )

        custom = self.load_commands_from_directory(
            self.command_dir / "Custom"
        )

        commands = {}
        commands.update(base)
        commands.update(custom)

        self.register_commands(commands)

        print(f"\nLoaded {len(self.commands)} commands.")
        print(f"Registered {len(self.aliases)} aliases.\n")

    # =========================================================
    # COMMAND EXECUTION
    # =========================================================
    def execute_command(self, name, args, depth=0):

        if depth > self.MAX_COMMAND_DEPTH:
            return "[ERROR] Maximum command depth exceeded."

        name = self.resolve_command(name)

        if name not in self.commands:
            return None

        command = self.commands[name]

        function = {
            "parameters": command.get("parameters", []),
            "body": command.get("body", [])
        }

        self.functions[name] = function

        arguments = [
            self.parse_command_argument(argument)
            for argument in args
        ]

        return_value = self.call_function(name, arguments)

        if return_value is None:
            return ""

        return self.format_value(return_value)
    def execute_external(self, name, args):

        try:

            result = subprocess.run(
                [name, *args],
                cwd=str(self.current_dir),
                capture_output=True,
                text=True,
                shell=False
            )

            output = result.stdout or ""

            if result.stderr:
                output += result.stderr

            return output.rstrip()

        except FileNotFoundError:
            return f"[ERROR] Unknown command: {name}"

        except OSError as error:
            return f"[ERROR] {error}"

    def run_command(self, user_input, depth=0):

        if depth > self.MAX_COMMAND_DEPTH:
            return "[ERROR] Maximum command depth exceeded."

        try:
            parts = self.parse_arguments(user_input)
        except ValueError as error:
            return f"[ERROR] {error}"

        if not parts:
            return ""

        name = self.resolve_command(parts[0])
        args = parts[1:]

        args = [
            self.clean_argument(argument)
            for argument in args
        ]

        if name == "help":
            return self.command_help(args)

        if name in ("exit", "quit"):
            self.running = False
            return "Goodbye!"

        if name == "pwd":
            return str(self.current_dir)

        if name == "cd":

            target = args[0] if args else str(self.home_dir)

            if target == "-":
                target = str(self.previous_dir)

            new_dir = self.resolve_path(target)

            if not new_dir.is_dir():
                return f"[ERROR] Directory not found: {target}"

            self.previous_dir = self.current_dir
            self.current_dir = new_dir

            return ""

        if name in ("ls", "dir"):
            return self.command_ls(args)

        if name == "tree":
            return self.command_tree(args)

        if name == "cat":
            return self.command_cat(args)

        if name == "mkdir":
            return self.command_mkdir(args)

        if name == "touch":
            return self.command_touch(args)

        if name == "rm":
            return self.command_rm(args)

        if name == "echo":
            return " ".join(args)

        if name == "history":

            return "\n".join(
                f"{index + 1:>4}  {item}"
                for index, item in enumerate(self.history)
            )

        if name == "clear":
            os.system("cls" if os.name == "nt" else "clear")
            return ""

        if name in self.commands:
            return self.execute_command(name, parts[1:], depth)

        return self.execute_external(name, args)

    # =========================================================
    # INTERACTIVE TERMINAL
    # =========================================================

    def run(self):

        print("=" * 50)
        print(f"             CHEF TERMINAL v{self.VERSION}")
        print("=" * 50)

        print(f"Working directory: {self.current_dir}")

        self.load_all_commands()

        print("Type 'help' for available commands.")
        print("Type 'exit' to quit.\n")

        self.running = True

        while self.running:

            try:

                directory = (
                    self.current_dir.name
                    or str(self.current_dir)
                )

                user_input = input(
                    f"chef@{directory}$ "
                ).strip()

                if not user_input:
                    continue

                self.history.append(user_input)

                if user_input.lower().endswith(".chef"):

                    target = self.resolve_path(user_input)

                    if target.is_file():
                        self.run_file(target, opened=False)
                        continue

                output = self.run_command(user_input)

                if output:
                    print(output)

            except KeyboardInterrupt:
                print("\nUse 'exit' to close Chef Terminal.")

            except EOFError:
                break

            except ChefError as error:
                print(f"[CHEF ERROR] {error}")

            except Exception as error:
                print(f"[ERROR] {error}")

        print("Goodbye!")


# =============================================================
# APPLICATION ENTRY POINT
# =============================================================

def main():

    parser = argparse.ArgumentParser(
        description="Chef Terminal and Chef Script Interpreter"
    )

    parser.add_argument(
        "file",
        nargs="?",
        help="Chef script to execute"
    )

    parser.add_argument(
        "--opened",
        action="store_true",
        help="Mark the script as directly opened"
    )

    parser.add_argument(
        "--pause",
        action="store_true",
        help="Pause before closing after execution"
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"Chef Terminal {ChefTerminal.VERSION}"
    )

    args = parser.parse_args()

    terminal = ChefTerminal()

    if args.file:

        try:

            script = Path(args.file).resolve()

            terminal.run_file(
                script,
                opened=args.opened
            )

        except (ChefError, OSError) as error:
            print(f"\n[ERROR] {error}")
            sys.exit(1)

        except KeyboardInterrupt:
            print("\n[SCRIPT CANCELLED]")
            sys.exit(130)

        finally:

            if args.pause:
                try:
                    input("\nPress Enter to close...")
                except EOFError:
                    pass

    else:

        terminal.run()


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("\nChef Terminal closed.")
        sys.exit(0)
