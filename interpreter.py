
import ast
import asyncio
import base64
import difflib
import hashlib
import json
import math
import os
import socket
import ssl
import urllib.request
import contextvars
import collections
import datetime
import decimal
import enum
import fractions
import functools
import itertools
import operator
import uuid
import importlib.util
import re
import shutil
import sys
import typing
import threading

from pathlib import Path
from types import ModuleType

from lexer import Lexer
from parser import Parser, ParserError
from environment import Environment, EnvironmentError
from plugins import PluginManager, PluginError
from runtime.conversions import convert as runtime_convert
from runtime.type_registry import TYPE_REGISTRY
from runtime.values import Option, Result
from runtime.structs import Struct, StructBase
from runtime.operators import apply_binary as runtime_apply_binary, compare as runtime_compare, apply_unary as runtime_apply_unary
from runtime.classes import ChefClass, ChefInstance, ChefSuper, MethodKind, PropertySpec
from runtime.interfaces import ChefInterface
from runtime.functions import ChefFunction
from runtime.generators import ChefGenerator
from runtime.coroutines import ChefCoroutine
from runtime.async_generators import ChefAsyncGenerator
from runtime.concurrency import (
    CancellationToken, Channel, ConcurrentList, cancel as cancel_task,
    join as join_task, process_spawn, thread_spawn,
)
from runtime.generics import type_namespace, matches_type, describe_type, GenericClassAlias
from runtime.stdlib import ChefModule, build_standard_modules


def _stop_iteration():
    raise StopIteration


def _stop_async_iteration():
    raise StopAsyncIteration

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
    Try,
    ClassDef,
    InterfaceDef,
    Yield,
    YieldFrom,
    Match,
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
        "async_sleep": asyncio.sleep,
        "sleep": asyncio.sleep,
        "create_task": asyncio.create_task,
        "gather": asyncio.gather,
        "thread_spawn": thread_spawn,
        "spawn": thread_spawn,
        "process_spawn": process_spawn,
        "join": join_task,
        "cancel_task": cancel_task,
        "CancellationToken": CancellationToken,
        "Channel": Channel,
        "ConcurrentList": ConcurrentList,
        "Lock": __import__("threading").Lock,
        "RLock": __import__("threading").RLock,
        "Semaphore": __import__("threading").Semaphore,
        "BoundedSemaphore": __import__("threading").BoundedSemaphore,
        "Event": __import__("threading").Event,
        "Barrier": __import__("threading").Barrier,
        "Condition": __import__("threading").Condition,
        "abs": abs,
        "all": all,
        "hasattr": hasattr,
        "getattr": getattr,
        "setattr": setattr,
        "enumerate": enumerate,
        "filter": filter,
        "iter": iter,
        "next": next,
        "StopIteration": StopIteration,
        "StopAsyncIteration": StopAsyncIteration,
        "stop_async_iteration": _stop_async_iteration,
        "stop_iteration": _stop_iteration,
        "map": map,
        "reversed": reversed,
        "sorted": sorted,
        "zip": zip,
        "chain": itertools.chain,
        "product": itertools.product,
        "combinations": itertools.combinations,
        "permutations": itertools.permutations,
        "accumulate": itertools.accumulate,
        "reduce": functools.reduce,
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
        "slice": slice,
        "type": type,
        "range": range,
        "complex": complex,
        "Enum": enum.Enum,
        "IntEnum": enum.IntEnum,
        "Flag": enum.Flag,
        "IntFlag": enum.IntFlag,
        "auto": enum.auto,
        "NamedTuple": __import__("typing").NamedTuple,
        "namedtuple": collections.namedtuple,
        "Struct": Struct,
        "Decimal": decimal.Decimal,
        "Fraction": fractions.Fraction,
        "bytes": bytes,
        "bytearray": bytearray,
        "memoryview": memoryview,
        "set": set,
        "frozenset": frozenset,
        "deque": collections.deque,
        "Counter": collections.Counter,
        "defaultdict": collections.defaultdict,
        "OrderedDict": collections.OrderedDict,
        "date": datetime.date,
        "time": datetime.time,
        "datetime": datetime.datetime,
        "timedelta": datetime.timedelta,
        "timezone": datetime.timezone,
        "UUID": uuid.UUID,
        "Path": Path,
        "Regex": re.compile,
        "Option": Option,
        "Result": Result,
        "type_of": lambda value: TYPE_REGISTRY.type_of(value).name,
        "is_type": lambda value, name: TYPE_REGISTRY.is_instance(value, name),
        "cast": runtime_convert,
        **type_namespace(),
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
        self._environment_var = contextvars.ContextVar(
            f"chef_environment_{id(self)}",
            default=environment if environment is not None else Environment(),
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

        self.standard_modules = build_standard_modules(self)

        self.current_directory = self.base_directory
        self.current_filename = None

        self.import_stack = []
        self.import_cache = {}
        self.chef_module_cache = {}

        self.function_depth = 0
        self.loop_depth = 0
        self.goto_count = 0

        self.cancelled = False
        self.output_sinks = []

        self.labels = {}

        self.script_opened = False
        self.script_name = None
        self.script_path = None

    @property
    def environment(self):
        return self._environment_var.get()

    @environment.setter
    def environment(self, value):
        self._environment_var.set(value)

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
            "file_delete": self.file_delete,
            "file_mkdir": self.file_mkdir,
            "file_list": self.file_list,
            "file_info": self.file_info,
            "file_hash": self.file_hash,
            "file_grep": self.file_grep,
            "file_append": self.file_append,
            "file_write": self.file_write,
            "file_read": self.file_read,
            "file_compare": self.file_compare,
            "file_size": self.file_size,
            "file_permissions": self.file_permissions,
            "file_hexdump": self.file_hexdump,
            "file_strings": self.file_strings,
            "file_entropy": self.file_entropy,
            "file_replace": self.file_replace,
            "data_base64": self.data_base64,
            "data_json": self.data_json,
            "net_dns": self.net_dns,
            "net_portcheck": self.net_portcheck,
            "net_tls": self.net_tls,
            "net_httphead": self.net_httphead,
        }

        return functions.get(name)

    def file_delete(self, filename, recursive=False):
        path = self.resolve_path(filename)
        if not path.exists():
            raise ChefError(f"Path does not exist: {path}")
        if path.is_dir():
            if recursive:
                shutil.rmtree(path)
            else:
                path.rmdir()
        else:
            path.unlink()
        self.emit(f"Removed: {path}")
        return True

    def file_mkdir(self, directory, parents=True):
        path = self.resolve_path(directory)
        path.mkdir(parents=bool(parents), exist_ok=True)
        self.emit(f"Directory ready: {path}")
        return str(path)

    def file_list(self, directory="."):
        path = self.resolve_path(directory)
        if not path.is_dir():
            raise ChefError(f"Directory does not exist: {path}")
        entries = sorted(path.iterdir(), key=lambda item: (not item.is_dir(), item.name.casefold()))
        result = [{"name": item.name, "type": "directory" if item.is_dir() else "file",
                   "size": item.stat().st_size if item.is_file() else 0} for item in entries]
        for item in result:
            suffix = "/" if item["type"] == "directory" else ""
            self.emit(f'{item["name"]}{suffix}  {item["size"]} bytes')
        return result

    def file_info(self, filename):
        path = self.resolve_path(filename)
        if not path.exists():
            raise ChefError(f"Path does not exist: {path}")
        stat = path.stat()
        result = {"path": str(path), "type": "directory" if path.is_dir() else "file",
                  "size": stat.st_size, "modified": datetime.datetime.fromtimestamp(stat.st_mtime).isoformat(),
                  "mode": oct(stat.st_mode), "readable": os.access(path, os.R_OK),
                  "writable": os.access(path, os.W_OK), "executable": os.access(path, os.X_OK)}
        for key, value in result.items():
            self.emit(f"{key}: {value}")
        return result

    def file_hash(self, filename, algorithm="sha256"):
        path = self.resolve_path(filename)
        if not path.is_file():
            raise ChefError(f"File does not exist: {path}")
        try:
            digest = hashlib.new(str(algorithm).lower())
        except ValueError as error:
            raise ChefError(f"Unsupported hash algorithm: {algorithm}") from error
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        result = digest.hexdigest()
        self.emit(f"{digest.name}: {result}  {path}")
        return result

    def file_grep(self, pattern, filename):
        path = self.resolve_path(filename)
        if not path.is_file():
            raise ChefError(f"File does not exist: {path}")
        try:
            regex = re.compile(str(pattern))
        except re.error as error:
            raise ChefError(f"Invalid regular expression: {error}") from error
        matches = []
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if regex.search(line):
                item = {"line": number, "text": line}
                matches.append(item)
                self.emit(f"{number}: {line}")
        if not matches:
            self.emit("No matches found.")
        return matches

    def file_append(self, filename, content):
        path = self.resolve_path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="") as stream:
            stream.write(str(content))
        self.emit(f"Appended to: {path}")
        return str(path)

    def file_write(self, filename, content):
        path = self.resolve_path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(content), encoding="utf-8")
        self.emit(f"Wrote: {path}")
        return str(path)

    def file_read(self, filename):
        path = self.resolve_path(filename)
        if not path.is_file():
            raise ChefError(f"File does not exist: {path}")
        content = path.read_text(encoding="utf-8")
        self.emit(content.rstrip("\\n"))
        return content

    def file_compare(self, first, second):
        left = self.resolve_path(first)
        right = self.resolve_path(second)
        if not left.is_file() or not right.is_file():
            raise ChefError("Both comparison paths must be files.")
        a = left.read_text(encoding="utf-8").splitlines()
        b = right.read_text(encoding="utf-8").splitlines()
        diff = list(difflib.unified_diff(a, b, fromfile=str(left), tofile=str(right), lineterm=""))
        for line in diff:
            self.emit(line)
        if not diff:
            self.emit("Files are identical.")
        return diff

    def file_size(self, filename):
        path = self.resolve_path(filename)
        if not path.exists():
            raise ChefError(f"Path does not exist: {path}")
        size = path.stat().st_size
        self.emit(f"{size} bytes ({size / 1024:.2f} KiB)")
        return size

    def file_permissions(self, filename):
        path = self.resolve_path(filename)
        if not path.exists():
            raise ChefError(f"Path does not exist: {path}")
        mode = path.stat().st_mode
        result = {"mode": oct(mode), "readable": os.access(path, os.R_OK),
                  "writable": os.access(path, os.W_OK), "executable": os.access(path, os.X_OK)}
        for key, value in result.items():
            self.emit(f"{key}: {value}")
        return result

    def file_hexdump(self, filename, limit=256):
        path = self.resolve_path(filename)
        if not path.is_file():
            raise ChefError(f"File does not exist: {path}")
        limit = int(limit)
        if not 1 <= limit <= 65536:
            raise ChefError("Byte limit must be between 1 and 65536.")
        data = path.read_bytes()[:limit]
        lines = []
        for offset in range(0, len(data), 16):
            chunk = data[offset:offset + 16]
            line = f"{offset:08x}  {' '.join(f'{byte:02x}' for byte in chunk):47}  {''.join(chr(byte) if 32 <= byte < 127 else '.' for byte in chunk)}"
            lines.append(line)
            self.emit(line)
        return lines

    def file_strings(self, filename, minimum=4):
        path = self.resolve_path(filename)
        if not path.is_file():
            raise ChefError(f"File does not exist: {path}")
        minimum = int(minimum)
        if not 1 <= minimum <= 256:
            raise ChefError("Minimum string length must be between 1 and 256.")
        data = path.read_bytes()
        matches = [match.decode("ascii", "replace") for match in re.findall(rb"[ -~]{" + str(minimum).encode() + rb",}", data)]
        for match in matches:
            self.emit(match)
        return matches

    def file_entropy(self, filename):
        path = self.resolve_path(filename)
        if not path.is_file():
            raise ChefError(f"File does not exist: {path}")
        data = path.read_bytes()
        if not data:
            entropy = 0.0
        else:
            entropy = -sum((count / len(data)) * math.log2(count / len(data)) for count in __import__("collections").Counter(data).values())
        self.emit(f"Shannon entropy: {entropy:.4f} bits/byte")
        return entropy

    def file_replace(self, filename, old, new):
        path = self.resolve_path(filename)
        if not path.is_file():
            raise ChefError(f"File does not exist: {path}")
        content = path.read_text(encoding="utf-8")
        count = content.count(str(old))
        path.write_text(content.replace(str(old), str(new)), encoding="utf-8")
        self.emit(f"Replaced {count} occurrence(s) in {path}")
        return count

    def data_base64(self, mode, value):
        mode = str(mode).lower()
        if mode == "encode":
            result = base64.b64encode(str(value).encode("utf-8")).decode("ascii")
        elif mode == "decode":
            try:
                result = base64.b64decode(str(value), validate=True).decode("utf-8")
            except Exception as error:
                raise ChefError(f"Invalid Base64 or decoded data is not UTF-8: {error}") from error
        else:
            raise ChefError("Mode must be 'encode' or 'decode'.")
        self.emit(result)
        return result

    def data_json(self, filename):
        path = self.resolve_path(filename)
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ChefError(f"Could not parse JSON: {error}") from error
        result = json.dumps(value, indent=2, ensure_ascii=False)
        self.emit(result)
        return result

    def net_dns(self, hostname):
        try:
            addresses = sorted({item[4][0] for item in socket.getaddrinfo(str(hostname), None)})
        except socket.gaierror as error:
            raise ChefError(f"DNS lookup failed: {error}") from error
        for address in addresses:
            self.emit(address)
        return addresses

    def net_portcheck(self, hostname, port, timeout=3):
        port = int(port)
        timeout = float(timeout)
        if not 1 <= port <= 65535 or not 0.1 <= timeout <= 10:
            raise ChefError("Port must be 1-65535 and timeout 0.1-10 seconds.")
        try:
            with socket.create_connection((str(hostname), port), timeout=timeout):
                result = True
        except OSError as error:
            result = False
            self.emit(f"Connection failed: {error}")
        self.emit(f"{hostname}:{port} is {'reachable' if result else 'not reachable'}")
        return result

    def net_tls(self, hostname, port=443):
        hostname = str(hostname)
        port = int(port)
        context = ssl.create_default_context()
        try:
            with socket.create_connection((hostname, port), timeout=5) as raw:
                with context.wrap_socket(raw, server_hostname=hostname) as secure:
                    cert = secure.getpeercert()
                    result = {"host": hostname, "port": port, "protocol": secure.version(),
                              "cipher": secure.cipher()[0], "issuer": cert.get("issuer"),
                              "subject": cert.get("subject"), "expires": cert.get("notAfter")}
        except OSError as error:
            raise ChefError(f"TLS inspection failed: {error}") from error
        for key, value in result.items():
            self.emit(f"{key}: {value}")
        return result

    def net_httphead(self, url):
        from urllib.parse import urlparse
        parsed = urlparse(str(url))
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ChefError("URL must be a valid http:// or https:// URL.")
        request = urllib.request.Request(str(url), method="HEAD", headers={"User-Agent": "ChefTerminal"})
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                result = {"status": response.status, "headers": dict(response.headers.items())}
        except Exception as error:
            raise ChefError(f"HTTP request failed: {error}") from error
        self.emit(f"HTTP status: {result['status']}")
        for key, value in result["headers"].items():
            self.emit(f"{key}: {value}")
        return result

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
        old_directory = self.current_directory

        try:
            parser = Parser.from_source(
                source,
                filename,
            )

            program = parser.parse()

            self.current_filename = str(Path(filename).resolve()) if filename else None
            if filename:
                self.current_directory = Path(filename).expanduser().resolve().parent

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
            self.current_directory = old_directory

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

                if "." in node.name:
                    parts = node.name.split(".")
                    target = self.environment.get(parts[0])
                    for attribute in parts[1:-1]:
                        target = getattr(target, attribute)
                    if parts[-1].startswith("_") and self.environment.get_or("self") is not target:
                        raise ChefError("Private attributes cannot be modified outside their instance methods.", self.current_filename, node.line)
                    if node.mode in ("+=", "-=", "*=", "/="):
                        current = getattr(target, parts[-1])
                        operations = {"+=": operator.add, "-=": operator.sub, "*=": operator.mul, "/=": operator.truediv}
                        value = operations[node.mode](current, value)
                    setattr(target, parts[-1], value)
                    return value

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

            if isinstance(node, For):
                return self.execute_for(node)

            if isinstance(node, Match):
                return self.execute_match(node)

            if isinstance(node, Try):
                pending_error = None
                result = None
                try:
                    result = self.execute_block(node.body)
                except (ReturnSignal, StopSignal, GoToSignal):
                    raise
                except Exception as error:
                    if node.handler is None:
                        pending_error = error
                    else:
                        previous_environment = self.environment
                        scope = previous_environment.child("catch")
                        if node.error_name:
                            scope.declare(node.error_name, str(error))
                        self.environment = scope
                        try:
                            result = self.execute_block(node.handler)
                        finally:
                            self.environment = previous_environment
                finally:
                    if node.finally_body is not None:
                        self.execute_block(node.finally_body)
                if pending_error is not None:
                    raise pending_error
                return result

            if isinstance(node, InterfaceDef):
                parents = self.evaluate(node.parent) if node.parent else ()
                if parents is None:
                    parents = ()
                elif isinstance(parents, ChefInterface):
                    parents = (parents,)
                elif not isinstance(parents, tuple):
                    parents = (parents,)
                if any(not isinstance(parent, ChefInterface) for parent in parents):
                    raise ChefError("Interface parents must be interfaces.", self.current_filename, node.line)
                signatures = {}
                for method in node.methods:
                    if method.name in signatures:
                        raise ChefError(f"Duplicate interface method '{method.name}'.", self.current_filename, method.line)
                    method.closure = self.environment
                    self.resolve_function_annotations(method)
                    signatures[method.name] = method
                try:
                    interface = ChefInterface(node.name, signatures, parents)
                except TypeError as error:
                    raise ChefError(str(error), self.current_filename, node.line) from error
                self.environment.assign(node.name, interface)
                return None

            if isinstance(node, ClassDef):
                evaluated_bases = self.evaluate(node.parent) if node.parent else ()
                if evaluated_bases is None:
                    evaluated_bases = ()
                elif isinstance(evaluated_bases, ChefClass):
                    evaluated_bases = (evaluated_bases,)
                elif not isinstance(evaluated_bases, tuple):
                    evaluated_bases = (evaluated_bases,)
                if any(not isinstance(base, (ChefClass, ChefInterface)) for base in evaluated_bases):
                    raise ChefError("Every base must be a Chef class or interface.", self.current_filename, node.line)
                implemented_interfaces = [base for base in evaluated_bases if isinstance(base, ChefInterface)]
                class_bases = tuple(base for base in evaluated_bases if isinstance(base, ChefClass))
                methods = {}
                previous_environment = self.environment
                class_environment = self.environment.child(f"class:{node.name}")
                type_variables = {}
                for parameter_name in node.type_parameters:
                    variable = typing.TypeVar(parameter_name)
                    type_variables[parameter_name] = variable
                    class_environment.declare(parameter_name, variable)
                self.environment = class_environment
                for method in node.methods:
                    method.closure = class_environment
                    method._chef_defaults = {
                        name: self.evaluate(Expression(line=method.line, source=source))
                        for name, source in method.defaults.items()
                    }
                    decorators = [item.source.strip() for item in method.decorators]
                    if any(item.endswith(".setter") for item in decorators):
                        property_name = next(item.rsplit(".", 1)[0] for item in decorators if item.endswith(".setter"))
                        existing = methods.get(property_name)
                        if not isinstance(existing, PropertySpec):
                            inherited = next((base.find_member(property_name) for base in class_bases if base.find_member(property_name) is not None), None)
                            existing = inherited if isinstance(inherited, PropertySpec) else PropertySpec()
                        existing.setter = method
                        methods[property_name] = existing
                    elif "property" in decorators:
                        methods[method.name] = PropertySpec(getter=method)
                    elif "staticmethod" in decorators:
                        methods[method.name] = MethodKind(method, "staticmethod")
                    elif "classmethod" in decorators:
                        methods[method.name] = MethodKind(method, "classmethod")
                    elif "abstractmethod" in decorators:
                        methods[method.name] = MethodKind(method, "abstract")
                    else:
                        methods[method.name] = method
                self.environment = previous_environment
                try:
                    chef_class = ChefClass(node.name, methods, self, parents=class_bases, type_parameters=node.type_parameters, interfaces=implemented_interfaces)
                    chef_class.type_variables = type_variables
                    required_signatures = {}
                    inherited_interfaces = [
                        interface
                        for base in class_bases
                        for owner in base.mro
                        for interface in owner.interfaces
                    ]
                    all_interfaces = list(dict.fromkeys(implemented_interfaces + inherited_interfaces))
                    for interface in all_interfaces:
                        required_signatures.update(interface.all_methods())
                    for method_name, signature in required_signatures.items():
                        implementation = chef_class.find_method(method_name)
                        if implementation is None:
                            raise TypeError(f"Class '{node.name}' does not implement interface method '{method_name}'.")
                        required_parameters = max(0, len(signature.parameters) - 1)
                        actual_parameters = max(0, len(implementation.parameters) - 1)
                        if actual_parameters != required_parameters:
                            raise TypeError(f"Method '{method_name}' in class '{node.name}' must accept {required_parameters} argument(s).")
                    class_environment.declare(node.name, chef_class)
                except TypeError as error:
                    raise ChefError(str(error), self.current_filename, node.line) from error
                for member in methods.values():
                    functions = []
                    if isinstance(member, MethodKind):
                        functions.append(member.function)
                    elif isinstance(member, PropertySpec):
                        functions.extend(item for item in (member.getter, member.setter) if item is not None)
                    elif hasattr(member, "parameters"):
                        functions.append(member)
                    for function in functions:
                        function._chef_owner = chef_class
                        self.resolve_function_annotations(function)
                self.environment.assign(node.name, chef_class)
                return None

            if isinstance(node, FunctionDef):
                node.closure = self.environment
                self.resolve_function_annotations(node)
                defaults = {
                    name: self.evaluate(Expression(line=node.line, source=source))
                    for name, source in node.defaults.items()
                }
                function = ChefFunction(self, node, self.environment, defaults)
                for decorator_expression in reversed(node.decorators):
                    decorator = self.evaluate(decorator_expression)
                    if not callable(decorator):
                        raise ChefError("Decorator expression must evaluate to a callable.", self.current_filename, node.line)
                    function = decorator(function)
                    if not callable(function):
                        raise ChefError("A decorator must return a callable.", self.current_filename, node.line)
                self.environment.define_function(node.name, function)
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

            if isinstance(node, (Yield, YieldFrom)):
                raise ChefError("yield can only be used inside a generator function.", self.current_filename, node.line)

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

        except (ReturnSignal, StopSignal, GoToSignal, StopIteration, StopAsyncIteration):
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


    def execute_match(self, node):
        value = self.evaluate(node.expression)
        for case in node.cases:
            bindings = {}
            if self.match_pattern(value, case.pattern.source, bindings):
                previous_environment = self.environment
                scope = previous_environment.child("match-case")
                for name, captured in bindings.items():
                    scope.declare(name, captured)
                self.environment = scope
                try:
                    return self.execute_block(case.body)
                finally:
                    self.environment = previous_environment
        return None

    def match_pattern(self, value, source, bindings):
        source = source.strip()
        if source == "_":
            return True
        alternatives = self.split_pattern_alternatives(source)
        if len(alternatives) > 1:
            for alternative in alternatives:
                candidate = {}
                if self.match_pattern(value, alternative, candidate):
                    bindings.update(candidate)
                    return True
            return False
        try:
            pattern = ast.parse(self.normalise_expression(source), mode="eval").body
        except SyntaxError as error:
            raise ChefError(f"Invalid match pattern: {error.msg}.", self.current_filename) from error
        return self.match_pattern_ast(value, pattern, bindings)

    def split_pattern_alternatives(self, source):
        parts = []
        depth = 0
        quote = None
        escaped = False
        start = 0
        for index, character in enumerate(source):
            if quote:
                if escaped:
                    escaped = False
                elif character == "\\":
                    escaped = True
                elif character == quote:
                    quote = None
                continue
            if character in ("'", '"'):
                quote = character
            elif character in "([{":
                depth += 1
            elif character in ")]}":
                depth -= 1
            elif character == "|" and depth == 0:
                parts.append(source[start:index].strip())
                start = index + 1
        if parts:
            parts.append(source[start:].strip())
        return parts

    def match_pattern_ast(self, value, pattern, bindings):
        if isinstance(pattern, ast.Name):
            if pattern.id == "_":
                return True
            existing = bindings.get(pattern.id, value)
            if pattern.id in bindings and existing != value:
                return False
            bindings[pattern.id] = value
            return True
        if isinstance(pattern, ast.Constant):
            return value == pattern.value and type(value) is type(pattern.value)
        if isinstance(pattern, (ast.List, ast.Tuple)):
            if not isinstance(value, (list, tuple)) or len(value) != len(pattern.elts):
                return False
            pending = {}
            for item, subpattern in zip(value, pattern.elts):
                if not self.match_pattern_ast(item, subpattern, pending):
                    return False
            bindings.update(pending)
            return True
        if isinstance(pattern, ast.Dict):
            if not isinstance(value, dict):
                return False
            pending = {}
            for key_node, value_pattern in zip(pattern.keys, pattern.values):
                key = self.evaluate_ast(key_node)
                if key not in value or not self.match_pattern_ast(value[key], value_pattern, pending):
                    return False
            bindings.update(pending)
            return True
        if isinstance(pattern, ast.Call) and isinstance(pattern.func, ast.Name):
            target = self.evaluate(Expression(source=pattern.func.id))
            if not self.runtime_isinstance(value, target):
                return False
            if not pattern.args:
                return True
            if len(pattern.args) == 1 and isinstance(value, (list, tuple)) and len(value) == 1:
                return self.match_pattern_ast(value[0], pattern.args[0], bindings)
            return False
        literal = self.evaluate(Expression(source=ast.unparse(pattern)))
        return value == literal

    def execute_for(self, node):
        iterable = self.evaluate(node.iterable)
        try:
            iterator = iter(iterable)
        except TypeError as error:
            raise ChefError("for loop requires an iterable value.", self.current_filename, node.line) from error
        result = None
        self.loop_depth += 1
        try:
            for index, value in enumerate(iterator):
                self.check_cancel()
                if index >= self.MAX_LOOP_ITERATIONS:
                    raise ChefError("For loop iteration limit exceeded.", self.current_filename, node.line)
                self.environment.assign(node.name, value)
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

    def resolve_function_annotations(self, function):
        previous_environment = self.environment
        self.environment = getattr(function, "closure", None) or previous_environment
        try:
            resolved = {}
            for name, expression in getattr(function, "annotations", {}).items():
                resolved[name] = self.evaluate(expression)
            return_annotation = getattr(function, "returns_annotation", None)
            function._chef_annotations = resolved
            function._chef_returns_annotation = (
                self.evaluate(return_annotation) if return_annotation is not None else None
            )
        finally:
            self.environment = previous_environment

    def validate_annotation(self, value, expected, function_name, parameter_name, type_bindings=None):
        if not matches_type(value, expected, type_bindings):
            raise ChefError(
                f"Type mismatch for '{parameter_name}' in '{function_name}': expected {describe_type(expected)}, got {self.runtime_type_of(value)}.",
                self.current_filename,
            )

    def call_function(self, name, arguments, keyword_arguments=None):
        filesystem_function = self.get_filesystem_function(name)
        if filesystem_function is not None:
            return filesystem_function(*arguments, **(keyword_arguments or {}))
        if self.environment.has_function(name):
            function = self.environment.get_function(name)
        elif name in self.SAFE_BUILTINS:
            function = self.SAFE_BUILTINS[name]
        else:
            raise ChefError(f"Function '{name}' is not defined.", self.current_filename)
        if isinstance(function, ChefFunction):
            return function(*arguments, **(keyword_arguments or {}))
        if callable(function):
            return function(*arguments, **(keyword_arguments or {}))
        return self.invoke_function(function, arguments, keyword_arguments or {}, self.environment)

    def invoke_function(self, function, arguments, keyword_arguments=None, closure=None, defaults=None, type_bindings=None):
        keyword_arguments = dict(keyword_arguments or {})
        defaults = dict(defaults or {})
        if self.function_depth >= self.MAX_RECURSION_DEPTH:
            raise ChefError("Maximum function recursion depth exceeded.", self.current_filename, getattr(function, "line", None))
        parameters = list(function.parameters)
        if len(arguments) > len(parameters) and function.vararg is None:
            raise ChefError(f"Function '{function.name}' received too many positional arguments.", self.current_filename, function.line)
        values = {}
        for name, value in zip(parameters, arguments):
            values[name] = value
        extra_positional = tuple(arguments[len(parameters):])
        for name, value in keyword_arguments.items():
            if name in values:
                raise ChefError(f"Function '{function.name}' received multiple values for '{name}'.", self.current_filename, function.line)
            if name in parameters:
                values[name] = value
            elif function.kwarg is None:
                raise ChefError(f"Function '{function.name}' got an unexpected keyword argument '{name}'.", self.current_filename, function.line)
        for name in parameters:
            if name not in values:
                if name in defaults:
                    values[name] = defaults[name]
                else:
                    raise ChefError(f"Function '{function.name}' is missing required argument '{name}'.", self.current_filename, function.line)
        inferred_type_bindings = dict(type_bindings or {})
        annotations = getattr(function, "_chef_annotations", {})
        for parameter_name, expected in annotations.items():
            if parameter_name in values:
                self.validate_annotation(values[parameter_name], expected, function.name, parameter_name, inferred_type_bindings)
        if function.vararg:
            values[function.vararg] = extra_positional
        if function.kwarg:
            values[function.kwarg] = {key: value for key, value in keyword_arguments.items() if key not in parameters}
        if getattr(function, "is_async", False):
            if self.contains_yield(function.body):
                return ChefAsyncGenerator(self.create_async_generator(function, values, closure), function.name)
            return ChefCoroutine(self.create_async_function(function, values, closure, inferred_type_bindings), function.name)

        if self.contains_yield(function.body):
            return ChefGenerator(self.create_generator(function, values, closure))

        local = (closure or self.environment).child(f"function:{function.name}")
        if isinstance(getattr(function, "_chef_owner", None), ChefClass):
            local.declare("__class__", function._chef_owner)
        for name, value in values.items():
            local.declare(name, value)
        previous_environment = self.environment
        self.environment = local
        self.function_depth += 1
        try:
            try:
                result = self.execute_block(function.body)
            except ReturnSignal as signal:
                result = signal.value
            expected_return = getattr(function, "_chef_returns_annotation", None)
            if expected_return is not None:
                self.validate_annotation(result, expected_return, function.name, "return value", inferred_type_bindings)
            return result
        finally:
            self.function_depth -= 1
            self.environment = previous_environment

    def create_async_function(self, function, values, closure, type_bindings=None):
        async def run():
            local = (closure or self.environment).child(f"async:{function.name}")
            if isinstance(getattr(function, "_chef_owner", None), ChefClass):
                local.declare("__class__", function._chef_owner)
            for name, value in values.items():
                local.declare(name, value)
            token = self._environment_var.set(local)
            self.function_depth += 1
            try:
                try:
                    result = await self.execute_async_block(function.body)
                except ReturnSignal as signal:
                    result = signal.value
                expected_return = getattr(function, "_chef_returns_annotation", None)
                if expected_return is not None:
                    self.validate_annotation(result, expected_return, function.name, "return value", dict(type_bindings or {}))
                return result
            finally:
                self.function_depth -= 1
                self._environment_var.reset(token)
        return run()

    def create_async_generator(self, function, values, closure):
        async def run():
            previous_environment = self.environment
            local = (closure or previous_environment).child(f"async-generator:{function.name}")
            if isinstance(getattr(function, "_chef_owner", None), ChefClass):
                local.declare("__class__", function._chef_owner)
            for name, value in values.items():
                local.declare(name, value)
            self.environment = local
            self.function_depth += 1
            try:
                try:
                    async for value in self.execute_async_generator_block(function.body, local):
                        self.environment = previous_environment
                        try:
                            yield value
                        finally:
                            self.environment = local
                except ReturnSignal:
                    return
            finally:
                self.function_depth -= 1
                self.environment = previous_environment
        return run()

    async def execute_async_generator_block(self, block, local):
        for statement in block.statements:
            self.check_cancel()
            if isinstance(statement, Yield):
                value = self.evaluate(statement.expression)
                yield value
            elif isinstance(statement, YieldFrom):
                iterable = self.evaluate(statement.expression)
                if hasattr(iterable, "__aiter__"):
                    async for value in iterable:
                        yield value
                else:
                    try:
                        iterator = iter(iterable)
                    except TypeError as error:
                        raise ChefError("yield from requires an iterable or async iterable.", self.current_filename, statement.line) from error
                    for value in iterator:
                        yield value
            elif isinstance(statement, AsyncFor):
                iterable = self.evaluate(statement.iterable)
                if not hasattr(iterable, "__aiter__"):
                    raise ChefError("async for requires an asynchronous iterable.", self.current_filename, statement.line)
                index = 0
                async for value in iterable:
                    if index >= self.MAX_LOOP_ITERATIONS:
                        raise ChefError("Async for loop iteration limit exceeded.", self.current_filename, statement.line)
                    local.assign(statement.name, value)
                    async for item in self.execute_async_generator_block(statement.body, local):
                        yield item
                    index += 1
            elif isinstance(statement, If):
                branch = statement.body if self.evaluate(statement.condition) else statement.else_body
                if branch is not None:
                    async for value in self.execute_async_generator_block(branch, local):
                        yield value
            elif isinstance(statement, (ExpressionStatement, Print, Assignment, Return)):
                source_expr = getattr(statement, "expression", None)
                source = source_expr.source.strip() if source_expr else ""
                if source.startswith("await "):
                    value = await self.evaluate(Expression(line=statement.line, source=source[6:].strip()))
                    if isinstance(statement, Return):
                        raise ReturnSignal(value)
                    if isinstance(statement, Print):
                        self.emit(value)
                    elif isinstance(statement, Assignment):
                        local.assign(statement.name, value)
                else:
                    self.execute_node(statement)
            else:
                self.execute_node(statement)

    async def execute_async_for(self, node):
        iterable = self.evaluate(node.iterable)
        if not hasattr(iterable, "__aiter__"):
            raise ChefError("async for requires an asynchronous iterable.", self.current_filename, node.line)
        result = None
        self.loop_depth += 1
        try:
            index = 0
            async for value in iterable:
                self.check_cancel()
                if index >= self.MAX_LOOP_ITERATIONS:
                    raise ChefError("Async for loop iteration limit exceeded.", self.current_filename, node.line)
                self.environment.assign(node.name, value)
                result = await self.execute_async_block(node.body)
                index += 1
        finally:
            self.loop_depth -= 1
        return result

    async def execute_async_with(self, node):
        manager = self.evaluate(node.expression)
        if not hasattr(manager, "__aenter__") or not hasattr(manager, "__aexit__"):
            raise ChefError("async with requires an asynchronous context manager.", self.current_filename, node.line)
        entered = await manager.__aenter__()
        if node.name:
            self.environment.assign(node.name, entered)
        error_info = (None, None, None)
        try:
            result = await self.execute_async_block(node.body)
        except (ReturnSignal, StopSignal, GoToSignal):
            await manager.__aexit__(*error_info)
            raise
        except BaseException as error:
            error_info = (type(error), error, error.__traceback__)
            suppressed = await manager.__aexit__(*error_info)
            if suppressed:
                return None
            raise
        await manager.__aexit__(*error_info)
        return result

    async def execute_async_block(self, block):
        result = None
        for statement in block.statements:
            self.check_cancel()
            if isinstance(statement, AsyncFor):
                result = await self.execute_async_for(statement)
                continue
            if isinstance(statement, AsyncWith):
                result = await self.execute_async_with(statement)
                continue
            if isinstance(statement, If):
                branch = statement.body if self.evaluate(statement.condition) else statement.else_body
                if branch is not None:
                    result = await self.execute_async_block(branch)
                continue
            if isinstance(statement, Repeat):
                count = self.evaluate(statement.count)
                if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                    raise ChefError("repeat count must be a non-negative integer.", self.current_filename, statement.line)
                for _ in range(min(count, self.MAX_LOOP_ITERATIONS)):
                    result = await self.execute_async_block(statement.body)
                if count > self.MAX_LOOP_ITERATIONS:
                    raise ChefError("Repeat loop iteration limit exceeded.", self.current_filename, statement.line)
                continue
            if isinstance(statement, While):
                iterations = 0
                while self.evaluate(statement.condition):
                    self.check_cancel()
                    iterations += 1
                    if iterations > self.MAX_LOOP_ITERATIONS:
                        raise ChefError("Maximum while loop iteration limit exceeded.", self.current_filename, statement.line)
                    result = await self.execute_async_block(statement.body)
                continue
            if isinstance(statement, For):
                iterable = self.evaluate(statement.iterable)
                try:
                    iterator = iter(iterable)
                except TypeError as error:
                    raise ChefError("for loop requires an iterable value.", self.current_filename, statement.line) from error
                for index, value in enumerate(iterator):
                    if index >= self.MAX_LOOP_ITERATIONS:
                        raise ChefError("For loop iteration limit exceeded.", self.current_filename, statement.line)
                    self.environment.assign(statement.name, value)
                    result = await self.execute_async_block(statement.body)
                continue
            if isinstance(statement, (ExpressionStatement, Return, Print, Assignment)):
                expression = getattr(statement, "expression", None)
                if expression is not None:
                    source = expression.source.strip()
                    if source.startswith("await "):
                        awaited = self.evaluate(Expression(line=statement.line, source=source[6:].strip()))
                        if not hasattr(awaited, "__await__"):
                            raise ChefError("await requires a coroutine or awaitable value.", self.current_filename, statement.line)
                        value = await awaited
                        if isinstance(statement, Return):
                            raise ReturnSignal(value)
                        if isinstance(statement, Print):
                            self.emit(value)
                            result = value
                            continue
                        if isinstance(statement, Assignment):
                            if "." in statement.name:
                                raise ChefError("Await assignment to object attributes is not supported yet.", self.current_filename, statement.line)
                            if statement.declaration:
                                self.environment.declare(statement.name, value)
                            elif statement.mode == "set":
                                self.environment.set(statement.name, value)
                            else:
                                self.environment.assign(statement.name, value)
                            result = value
                            continue
                        result = value
                        continue
            result = self.execute_node(statement)
        return result

    def contains_yield(self, node):
        if isinstance(node, (Yield, YieldFrom)):
            return True
        if isinstance(node, FunctionDef):
            return False
        if isinstance(node, (list, tuple)):
            return any(self.contains_yield(item) for item in node)
        if hasattr(node, "__dataclass_fields__"):
            return any(
                self.contains_yield(getattr(node, name))
                for name in node.__dataclass_fields__
                if name != "line"
            )
        return False

    def create_generator(self, function, values, closure):
        local = (closure or self.environment).child(f"function:{function.name}")
        for name, value in values.items():
            local.declare(name, value)

        def run():
            previous_environment = self.environment
            self.environment = local
            self.function_depth += 1
            try:
                try:
                    yield from self.execute_generator_block(function.body, local, previous_environment)
                except ReturnSignal:
                    return
            finally:
                self.function_depth -= 1
                self.environment = previous_environment

        return run()

    def execute_generator_block(self, block, local, previous_environment):
        result = None
        for statement in block.statements:
            self.check_cancel()
            if isinstance(statement, Yield):
                value = self.evaluate(statement.expression)
                self.environment = previous_environment
                self.function_depth -= 1
                try:
                    yield value
                finally:
                    self.environment = local
                    self.function_depth += 1
            elif isinstance(statement, YieldFrom):
                iterable = self.evaluate(statement.expression)
                try:
                    iterator = iter(iterable)
                except TypeError as error:
                    raise ChefError("yield from requires an iterable.", self.current_filename, statement.line) from error
                for value in iterator:
                    self.environment = previous_environment
                    self.function_depth -= 1
                    try:
                        yield value
                    finally:
                        self.environment = local
                        self.function_depth += 1
            elif isinstance(statement, If):
                branch = statement.body if self.evaluate(statement.condition) else statement.else_body
                if branch is not None:
                    yield from self.execute_generator_block(branch, local, previous_environment)
            elif isinstance(statement, Repeat):
                count = self.evaluate(statement.count)
                if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                    raise ChefError("repeat count must be a non-negative integer.", self.current_filename, statement.line)
                for _ in range(count):
                    yield from self.execute_generator_block(statement.body, local, previous_environment)
            elif isinstance(statement, While):
                iterations = 0
                while self.evaluate(statement.condition):
                    iterations += 1
                    if iterations > self.MAX_LOOP_ITERATIONS:
                        raise ChefError("Maximum while loop iteration limit exceeded.", self.current_filename, statement.line)
                    yield from self.execute_generator_block(statement.body, local, previous_environment)
            elif isinstance(statement, For):
                iterable = self.evaluate(statement.iterable)
                try:
                    iterator = iter(iterable)
                except TypeError as error:
                    raise ChefError("for loop requires an iterable value.", self.current_filename, statement.line) from error
                for index, value in enumerate(iterator):
                    if index >= self.MAX_LOOP_ITERATIONS:
                        raise ChefError("For loop iteration limit exceeded.", self.current_filename, statement.line)
                    local.assign(statement.name, value)
                    yield from self.execute_generator_block(statement.body, local, previous_environment)
            elif isinstance(statement, Match):
                match_value = self.evaluate(statement.expression)
                for case in statement.cases:
                    bindings = {}
                    if self.match_pattern(match_value, case.pattern.source, bindings):
                        previous = self.environment
                        scope = previous.child("match-case")
                        for name, captured in bindings.items():
                            scope.declare(name, captured)
                        self.environment = scope
                        try:
                            yield from self.execute_generator_block(case.body, local, previous_environment)
                        finally:
                            self.environment = previous
                        break
            elif isinstance(statement, Try):
                try:
                    yield from self.execute_generator_block(statement.body, local, previous_environment)
                except (ReturnSignal, StopSignal, GoToSignal):
                    raise
                except Exception as error:
                    if statement.handler is None:
                        raise
                    previous = self.environment
                    scope = previous.child("catch")
                    if statement.error_name:
                        scope.declare(statement.error_name, str(error))
                    self.environment = scope
                    try:
                        yield from self.execute_generator_block(statement.handler, local, previous_environment)
                    finally:
                        self.environment = previous
                finally:
                    if statement.finally_body is not None:
                        yield from self.execute_generator_block(statement.finally_body, local, previous_environment)
            else:
                result = self.execute_node(statement)
                if isinstance(statement, Return):
                    return

    def runtime_type_of(self, value):
        if isinstance(value, ChefInstance):
            return value._chef_class.name
        if isinstance(value, ChefClass):
            return "type"
        return TYPE_REGISTRY.type_of(value).name

    def runtime_is_type(self, value, name):
        if not isinstance(name, str):
            return matches_type(value, name)
        if isinstance(value, ChefInstance):
            if isinstance(name, str):
                return any(current.name == name for current in value._chef_class.mro) or any(item.name == name for item in self.runtime_interfaces_of(value))
            if isinstance(name, ChefClass):
                return name in value._chef_class.mro
            if isinstance(name, ChefInterface):
                return self.runtime_implements(value, name)
        return TYPE_REGISTRY.is_instance(value, name)

    def runtime_isinstance(self, value, target):
        if isinstance(target, ChefInterface):
            return self.runtime_implements(value, target)
        if isinstance(target, (ChefClass, GenericClassAlias)):
            return self.runtime_is_type(value, target)
        if typing.get_origin(target) is not None or target is typing.Any or isinstance(target, typing.TypeVar):
            return matches_type(value, target)
        return isinstance(value, target)

    def runtime_issubclass(self, child, parent):
        if isinstance(child, ChefClass) and isinstance(parent, ChefInterface):
            return self.runtime_implements(child, parent)
        if isinstance(child, ChefClass) and isinstance(parent, ChefClass):
            return parent in child.mro[1:]
        if isinstance(child, ChefInterface) and isinstance(parent, ChefInterface):
            return parent in child.mro[1:]
        return issubclass(child, parent)

    def runtime_implements(self, value, interface):
        chef_class = value if isinstance(value, ChefClass) else getattr(value, "_chef_class", None)
        if not isinstance(chef_class, ChefClass) or not isinstance(interface, ChefInterface):
            return False
        return any(
            interface in declared.mro
            for owner in chef_class.mro
            for declared in owner.interfaces
        )

    def runtime_interfaces_of(self, value):
        chef_class = value if isinstance(value, ChefClass) else getattr(value, "_chef_class", None)
        if not isinstance(chef_class, ChefClass):
            return []
        found = []
        for interface in chef_class.interfaces:
            for item in interface.mro:
                if item not in found:
                    found.append(item)
        return found

    def runtime_members_of(self, value):
        if isinstance(value, ChefInstance):
            names = set(value._attributes)
            for cls in value._chef_class.mro:
                names.update(cls.methods)
            return sorted(names)
        if isinstance(value, ChefClass):
            return sorted({name for cls in value.mro for name in cls.methods})
        if isinstance(value, ChefInterface):
            return sorted(value.all_methods())
        return sorted(name for name in dir(value) if not name.startswith("_"))

    def runtime_mro_of(self, value):
        chef_class = value if isinstance(value, ChefClass) else getattr(value, "_chef_class", None)
        if isinstance(chef_class, ChefClass):
            return list(chef_class.mro)
        if isinstance(value, ChefInterface):
            return list(value.mro)
        return [type(value)]

    def runtime_interface_methods(self, interface):
        if not isinstance(interface, ChefInterface):
            raise ChefError("interface_methods() expects an interface.", self.current_filename)
        return sorted(interface.all_methods())

    def runtime_methods_of(self, value):
        if isinstance(value, ChefInstance):
            chef_class = value._chef_class
        elif isinstance(value, ChefClass):
            chef_class = value
        else:
            return []
        names = set()
        for cls in chef_class.mro:
            for name, member in cls.methods.items():
                if isinstance(member, MethodKind) and member.kind in ("staticmethod", "classmethod"):
                    names.add(name)
                elif not isinstance(member, PropertySpec):
                    names.add(name)
        return sorted(names)

    def runtime_properties_of(self, value):
        chef_class = value if isinstance(value, ChefClass) else getattr(value, "_chef_class", None)
        if not isinstance(chef_class, ChefClass):
            return []
        return sorted({name for cls in chef_class.mro for name, member in cls.methods.items() if isinstance(member, PropertySpec)})

    def call_class_method(self, chef_class, function, arguments, keyword_arguments=None):
        parameters = list(function.parameters)
        if not parameters or parameters[0] not in ("cls", "class"):
            raise ChefError(f"Class method '{function.name}' must declare cls as its first parameter.", self.current_filename, function.line)
        return self.invoke_function(function, (chef_class, *arguments), keyword_arguments or {}, getattr(function, "closure", None) or self.environment, getattr(function, "_chef_defaults", {}))

    def call_method(self, instance, function, arguments, keyword_arguments=None):
        parameters = list(function.parameters)
        if not parameters or parameters[0] != "self":
            raise ChefError(f"Method '{function.name}' must declare self as its first parameter.", self.current_filename, function.line)
        return self.invoke_function(
            function,
            (instance, *arguments),
            keyword_arguments or {},
            getattr(function, "closure", None) or self.environment,
            getattr(function, "_chef_defaults", {}),
            instance._type_bindings,
        )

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

        if isinstance(target, str) and len(target) >= 2 and target[0] in ("'", '"') and target[-1] == target[0]:
            try:
                target = ast.literal_eval(target)
            except (ValueError, SyntaxError):
                pass

        if node.is_plugin:
            return self.load_plugin(target)

        target = str(target).strip()
        alias = node.alias

        # Standard modules can also be imported under an explicit alias.
        if target in self.standard_modules:
            module = self.standard_modules[target]
            self.environment.assign(alias or target, module)
            return module

        parent = Path(self.current_filename).parent if self.current_filename else Path(self.current_directory)
        module_target = target
        if "/" not in target and "\\\\" not in target and not target.lower().endswith(".chef"):
            module_target = target.replace(".", "/")
        raw_path = Path(module_target).expanduser()
        if raw_path.is_absolute():
            base = raw_path
        else:
            base = parent / raw_path

        candidates = []
        if base.suffix.lower() == ".chef":
            candidates.append(base)
        else:
            candidates.extend((base.with_suffix(".chef"), base / "__init__.chef"))

        path = next((candidate.resolve() for candidate in candidates if candidate.is_file()), None)

        # Namespaced imports are opt-in to preserve the historical flat-import behaviour.
        namespaced = alias is not None
        if path is None:
            if not namespaced:
                raise ChefError(
                    f"Imported file does not exist: {base}.",
                    self.current_filename,
                    node.line,
                )
            raise ChefError(
                f"Imported module or package does not exist: {base}.",
                self.current_filename,
                node.line,
            )

        if not namespaced:
            if path in self.import_stack or (self.current_filename and Path(self.current_filename).resolve() == path):
                raise ChefError(f"Circular import detected: {path}.", self.current_filename, node.line)
            if len(self.import_stack) >= self.MAX_IMPORT_DEPTH:
                raise ChefError("Maximum import depth exceeded.", self.current_filename, node.line)

            previous_environment = self.environment
            if path in self.import_cache:
                exported_values, exported_functions = self.import_cache[path]
                for name, value in exported_values.items():
                    previous_environment.assign(name, value)
                for name, function in exported_functions.items():
                    previous_environment.define_function(name, function)
                return None

            try:
                source = path.read_text(encoding="utf-8")
            except OSError as error:
                raise ChefError(f"Could not read imported file '{path}': {error}.", self.current_filename, node.line) from error

            imported_environment = previous_environment.child(f"import:{path.stem}")
            previous_filename, previous_directory = self.current_filename, self.current_directory
            self.environment, self.current_filename, self.current_directory = imported_environment, str(path), path.parent
            self.import_stack.append(path)
            try:
                program = Parser.from_source(source, str(path)).parse()
                result = self.execute(program)
                exported_values = imported_environment.local_snapshot()
                exported_functions = dict(imported_environment.functions)
                self.import_cache[path] = (exported_values, exported_functions)
                for name, value in exported_values.items():
                    previous_environment.assign(name, value)
                for name, function in exported_functions.items():
                    previous_environment.define_function(name, function)
                return result
            finally:
                self.import_stack.pop()
                self.environment, self.current_filename, self.current_directory = previous_environment, previous_filename, previous_directory

        # Namespaced modules execute in their own scope and publish only non-private members.
        if path in self.chef_module_cache:
            module, state = self.chef_module_cache[path]
            self.environment.assign(alias, module)
            return module

        if len(self.import_stack) >= self.MAX_IMPORT_DEPTH:
            raise ChefError("Maximum import depth exceeded.", self.current_filename, node.line)

        module = ChefModule(path.stem, {})
        self.chef_module_cache[path] = (module, "loading")
        previous_environment = self.environment
        module_environment = previous_environment.child(f"module:{path.stem}")
        previous_filename, previous_directory = self.current_filename, self.current_directory
        self.environment, self.current_filename, self.current_directory = module_environment, str(path), path.parent
        self.import_stack.append(path)
        try:
            source = path.read_text(encoding="utf-8")
            program = Parser.from_source(source, str(path)).parse()
            self.execute(program)

            exports = {
                name: value for name, value in module_environment.local_snapshot().items()
                if not name.startswith("_")
            }
            exports.update({
                name: function for name, function in module_environment.functions.items()
                if not name.startswith("_")
            })
            module._exports.update(exports)
            self.chef_module_cache[path] = (module, "loaded")
            self.environment = previous_environment
            self.environment.assign(alias, module)
            return module
        except Exception:
            self.chef_module_cache.pop(path, None)
            raise
        finally:
            self.import_stack.pop()
            self.environment, self.current_filename, self.current_directory = previous_environment, previous_filename, previous_directory

    def load_plugin(self, name):
        try:
            script_directory = (
                Path(self.current_filename).resolve().parent
                if self.current_filename
                else Path(self.current_directory).resolve()
            )

            search_paths = [
                script_directory,
                script_directory / "ChefPlugins",
                self.base_directory / "ChefPlugins",
                self.plugin_directory,
            ]

            module = self.plugin_manager.load(
                str(name),
                search_paths=search_paths,
            )

            plugin_name = Path(str(name)).stem
            self.environment.define_plugin(
                plugin_name,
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
            if node.id == "super" and self.environment.contains("self"):
                instance = self.environment.get("self")
                if isinstance(instance, ChefInstance):
                    owner = self.environment.get_or("__class__", instance._chef_class)
                    return lambda: ChefSuper(instance, owner)

            filesystem_function = self.get_filesystem_function(
                node.id
            )

            if filesystem_function is not None:
                return filesystem_function

            if node.id == "input":
                return self.input_function

            if self.environment.contains(node.id):
                return self.environment.get(node.id)

            custom_builtins = {
                "type_of": self.runtime_type_of,
                "is_type": self.runtime_is_type,
                "isinstance": self.runtime_isinstance,
                "issubclass": self.runtime_issubclass,
                "members_of": self.runtime_members_of,
                "methods_of": self.runtime_methods_of,
                "properties_of": self.runtime_properties_of,
                "interfaces_of": self.runtime_interfaces_of,
                "implements": self.runtime_implements,
                "dir": self.runtime_members_of,
                "mro_of": self.runtime_mro_of,
                "interface_methods": self.runtime_interface_methods,
                "is_interface": lambda value: isinstance(value, ChefInterface),
            }
            if node.id in custom_builtins:
                return custom_builtins[node.id]

            if node.id in self.SAFE_BUILTINS:
                return self.SAFE_BUILTINS[node.id]

            if self.environment.has_function(node.id):
                return self.environment.get_function(node.id)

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

        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            return self.evaluate_comprehension(node)

        if isinstance(node, ast.BinOp):
            symbols = {
                ast.Add: "+", ast.Sub: "-", ast.Mult: "*",
                ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%",
                ast.Pow: "**", ast.BitAnd: "&", ast.BitOr: "|",
                ast.BitXor: "^", ast.LShift: "<<", ast.RShift: ">>",
            }
            symbol = symbols.get(type(node.op))
            if symbol is None:
                raise ChefError("Unsupported binary operator.")

            left = self.evaluate_ast(node.left)
            right = self.evaluate_ast(node.right)

            if isinstance(node.op, ast.Pow):
                try:
                    if abs(right) > self.MAX_EXPONENT:
                        raise ChefError("Exponent is too large.")
                except TypeError:
                    pass

            overload_names = {
                "+": "__add__", "-": "__sub__", "*": "__mul__", "/": "__truediv__",
                "//": "__floordiv__", "%": "__mod__", "**": "__pow__", "&": "__and__",
                "|": "__or__", "^": "__xor__", "<<": "__lshift__", ">>": "__rshift__",
            }
            try:
                if isinstance(left, ChefInstance) and symbol in overload_names:
                    overloaded = left._operator(overload_names[symbol], right)
                    if overloaded is not NotImplemented:
                        return overloaded
                if isinstance(right, ChefInstance) and symbol in overload_names:
                    reverse_names = {"+": "__radd__", "-": "__rsub__", "*": "__rmul__", "/": "__rtruediv__", "//": "__rfloordiv__", "%": "__rmod__", "**": "__rpow__"}
                    reverse_name = reverse_names.get(symbol)
                    if reverse_name:
                        overloaded = right._operator(reverse_name, left)
                        if overloaded is not NotImplemented:
                            return overloaded
                return runtime_apply_binary(symbol, left, right)
            except Exception as error:
                if isinstance(error, ChefError):
                    raise
                raise ChefError(str(error)) from error

        if isinstance(node, ast.UnaryOp):
            symbols = {ast.UAdd: "+", ast.USub: "-", ast.Not: "not"}
            symbol = symbols.get(type(node.op))
            if symbol is None:
                raise ChefError("Unsupported unary operator.")
            try:
                operand = self.evaluate_ast(node.operand)
                unary_name = {"+": "__pos__", "-": "__neg__"}.get(symbol)
                if isinstance(operand, ChefInstance) and unary_name:
                    overloaded = operand._operator(unary_name)
                    if overloaded is not NotImplemented:
                        return overloaded
                return runtime_apply_unary(symbol, operand)
            except Exception as error:
                raise ChefError(str(error)) from error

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

                symbols = {
                    ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<",
                    ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=",
                    ast.In: "in", ast.NotIn: "not in",
                    ast.Is: "is", ast.IsNot: "is not",
                }
                symbol = symbols.get(type(operation_node))
                if symbol is None:
                    raise ChefError("Unsupported comparison operator.")
                comparison_names = {"==": "__eq__", "!=": "__ne__", "<": "__lt__", "<=": "__le__", ">": "__gt__", ">=": "__ge__"}
                try:
                    matched = NotImplemented
                    if isinstance(left, ChefInstance) and symbol in comparison_names:
                        matched = left._operator(comparison_names[symbol], right)
                    if matched is NotImplemented and isinstance(right, ChefInstance) and symbol in comparison_names:
                        reverse = {"<": "__gt__", "<=": "__ge__", ">": "__lt__", ">=": "__le__", "==": "__eq__", "!=": "__ne__"}[symbol]
                        matched = right._operator(reverse, left)
                    if matched is NotImplemented:
                        matched = runtime_compare(symbol, left, right)
                except Exception as error:
                    raise ChefError(str(error)) from error
                if not matched:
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
            if isinstance(value, ChefClass):
                return value[index]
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
            value = self.evaluate_ast(node.value)
            if node.attr.startswith("_"):
                current_self = self.environment.get_or("self")
                if not isinstance(value, ChefInstance) or current_self is not value:
                    raise ChefError("Private attributes are not accessible outside their instance methods.")

            if isinstance(value, dict):
                if node.attr in value:
                    return value[node.attr]

                raise ChefError(
                    f"Dictionary key '{node.attr}' does not exist."
                )

            if isinstance(value, ChefInstance):
                try:
                    return getattr(value, node.attr)
                except AttributeError as error:
                    raise ChefError(str(error)) from error

            if isinstance(value, ChefSuper):
                try:
                    return getattr(value, node.attr)
                except AttributeError as error:
                    raise ChefError(str(error)) from error

            if isinstance(value, ChefClass):
                member = value.find_member(node.attr)
                if isinstance(member, MethodKind):
                    if member.kind == "staticmethod":
                        return lambda *args, **kwargs: self.invoke_function(member.function, args, kwargs, member.function.closure, getattr(member.function, "_chef_defaults", {}))
                    if member.kind == "classmethod":
                        return lambda *args, **kwargs: self.call_class_method(value, member.function, args, kwargs)
                    raise ChefError(f"Abstract method '{node.attr}' cannot be called directly.")
                if member is not None and not isinstance(member, PropertySpec):
                    return member
                raise ChefError(f"Class attribute '{node.attr}' does not exist.")

            safe_runtime_attribute = (
                isinstance(value, ChefModule)
                or isinstance(value, enum.Enum)
                or isinstance(value, (Option, Result))
                or hasattr(type(value), "_fields")
                or isinstance(value, StructBase)
                or isinstance(value, (Channel, ConcurrentList, CancellationToken))
                or isinstance(value, (threading.Semaphore, threading.Event, threading.Barrier, threading.Condition))
                or isinstance(value, type(threading.Lock()))
                or isinstance(value, type(threading.RLock()))
                or (
                    isinstance(value, type)
                    and issubclass(value, enum.Enum)
                )
            )

            if safe_runtime_attribute:
                if not hasattr(value, node.attr):
                    raise ChefError(
                        f"Runtime attribute '{node.attr}' does not exist."
                    )
                return getattr(value, node.attr)

            if not self.is_plugin_object(value):
                raise ChefError(
                    "Attribute access is restricted to imported plugins and supported runtime values."
                )

            if not hasattr(value, node.attr):
                raise ChefError(
                    f"Plugin attribute '{node.attr}' does not exist."
                )

            return getattr(value, node.attr)

        if isinstance(node, ast.Lambda):
            parameter_names = [argument.arg for argument in node.args.args]
            if node.args.vararg or node.args.kwarg or node.args.kwonlyargs:
                raise ChefError("Advanced lambda parameters are not supported.")
            if node.args.defaults:
                raise ChefError("Lambda default arguments are not supported.")
            closure = self.environment

            def lambda_function(*arguments):
                if len(arguments) != len(parameter_names):
                    raise ChefError(
                        f"Lambda expects {len(parameter_names)} arguments, received {len(arguments)}."
                    )
                previous = self.environment
                scope = closure.child("lambda")
                self.environment = scope
                try:
                    for name, value in zip(parameter_names, arguments):
                        scope.declare(name, value)
                    return self.evaluate_ast(node.body)
                finally:
                    self.environment = previous

            return lambda_function

        if isinstance(node, ast.Call):
            function = self.evaluate_ast(node.func)

            if not callable(function):
                raise ChefError(
                    "Expression target is not callable."
                )

            arguments = []
            for argument in node.args:
                if isinstance(argument, ast.Starred):
                    expanded = self.evaluate_ast(argument.value)
                    arguments.extend(expanded)
                else:
                    arguments.append(self.evaluate_ast(argument))

            keyword_arguments = {}
            for keyword in node.keywords:
                value = self.evaluate_ast(keyword.value)
                if keyword.arg is None:
                    if not isinstance(value, dict):
                        raise ChefError("Unpacked keyword arguments must be a dictionary.")
                    for key, item in value.items():
                        if not isinstance(key, str):
                            raise ChefError("Keyword argument names must be strings.")
                        if key in keyword_arguments:
                            raise ChefError(f"Duplicate keyword argument '{key}'.")
                        keyword_arguments[key] = item
                else:
                    if keyword.arg in keyword_arguments:
                        raise ChefError(f"Duplicate keyword argument '{keyword.arg}'.")
                    keyword_arguments[keyword.arg] = value

            return function(
                *arguments,
                **keyword_arguments,
            )

        raise ChefError(
            f"Unsupported expression: {type(node).__name__}."
        )

    def evaluate_comprehension(self, node):
        outer_environment = self.environment

        def generate(index, scope):
            if index >= len(node.generators):
                for condition in node.generators[-1].ifs:
                    if not self.evaluate_ast(condition):
                        return
                if isinstance(node, ast.DictComp):
                    yield (self.evaluate_ast(node.key), self.evaluate_ast(node.value))
                else:
                    yield self.evaluate_ast(node.elt)
                return

            generator_clause = node.generators[index]
            iterable = self.evaluate_ast(generator_clause.iter)
            for item in iterable:
                child = scope.child("comprehension")
                self.environment = child
                try:
                    self.assign_comprehension_target(generator_clause.target, item)
                    accepted = all(self.evaluate_ast(condition) for condition in generator_clause.ifs)
                    if accepted:
                        if index + 1 == len(node.generators):
                            if isinstance(node, ast.DictComp):
                                result = (self.evaluate_ast(node.key), self.evaluate_ast(node.value))
                            else:
                                result = self.evaluate_ast(node.elt)
                            self.environment = scope
                            yield result
                        else:
                            yield from generate(index + 1, child)
                finally:
                    self.environment = scope

        def values():
            self.environment = outer_environment
            try:
                yield from generate(0, outer_environment)
            finally:
                self.environment = outer_environment

        if isinstance(node, ast.GeneratorExp):
            return values()
        generated = list(values())
        if isinstance(node, ast.SetComp):
            return set(generated)
        if isinstance(node, ast.DictComp):
            return dict(generated)
        return generated

    def assign_comprehension_target(self, target, value):
        if isinstance(target, ast.Name):
            self.environment.assign(target.id, value)
            return
        if isinstance(target, (ast.Tuple, ast.List)):
            try:
                values = list(value)
            except TypeError as error:
                raise ChefError("Cannot unpack non-iterable comprehension value.") from error
            if len(values) != len(target.elts):
                raise ChefError("Comprehension unpacking has the wrong number of values.")
            for child, item in zip(target.elts, values):
                self.assign_comprehension_target(child, item)
            return
        raise ChefError("Unsupported comprehension assignment target.")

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
