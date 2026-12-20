"""Safe, interpreter-aware standard library modules for Chef."""

import os as _os
import math as _math
import random as _random
import json as _json
import textwrap as _textwrap
import csv as _csv
import io as _io
import base64 as _base64
from urllib.parse import quote as _url_quote, unquote as _url_unquote
import collections as _collections
import statistics as _statistics
import platform as _platform
import shutil as _shutil
import socket as _socket
import subprocess as _subprocess
import time as _time
from datetime import datetime as _datetime
from pathlib import Path as _Path
from urllib.parse import urlparse as _urlparse


class ChefModule:
    """A restricted namespace exposing explicitly exported functions."""

    __slots__ = ("name", "_exports")

    def __init__(self, name, exports):
        self.name = name
        self._exports = dict(exports)

    def __getattribute__(self, name):
        if name.startswith("_") and name not in ("__class__", "__repr__"):
            raise AttributeError("Private module internals are not accessible.")
        return object.__getattribute__(self, name)

    def __getattr__(self, name):
        exports = object.__getattribute__(self, "_exports")
        if name.startswith("_") or name not in exports:
            module_name = object.__getattribute__(self, "name")
            raise AttributeError(
                f"Module '{module_name}' has no exported member '{name}'."
            )
        return exports[name]

    def __dir__(self):
        return sorted(object.__getattribute__(self, "_exports"))

    def __repr__(self):
        return f"<ChefModule {object.__getattribute__(self, 'name')}>"


def _path_resolver(interpreter):
    def resolve(value):
        path = _Path(value).expanduser()
        if not path.is_absolute():
            path = _Path(interpreter.current_directory) / path
        return path.resolve()
    return resolve


def build_standard_modules(interpreter):
    resolve = _path_resolver(interpreter)

    def fs_exists(path):
        return resolve(path).exists()

    def fs_is_file(path):
        return resolve(path).is_file()

    def fs_is_dir(path):
        return resolve(path).is_dir()

    def fs_read_text(path, encoding="utf-8"):
        return resolve(path).read_text(encoding=encoding)

    def fs_write_text(path, content, encoding="utf-8"):
        target = resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        return target.write_text(str(content), encoding=encoding)

    def fs_append_text(path, content, encoding="utf-8"):
        target = resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding=encoding) as stream:
            return stream.write(str(content))

    def fs_mkdir(path, parents=True, exist_ok=True):
        target = resolve(path)
        target.mkdir(parents=bool(parents), exist_ok=bool(exist_ok))
        return str(target)

    def fs_listdir(path="."):
        target = resolve(path)
        if not target.is_dir():
            raise NotADirectoryError(str(target))
        return [
            {
                "name": item.name,
                "path": str(item),
                "type": "directory" if item.is_dir() else "file",
                "size": item.stat().st_size if item.is_file() else 0,
            }
            for item in sorted(target.iterdir(), key=lambda item: item.name.casefold())
        ]

    def fs_remove(path, recursive=False):
        target = resolve(path)
        if not target.exists():
            return False
        if target.is_dir():
            if recursive:
                _shutil.rmtree(target)
            else:
                target.rmdir()
        else:
            target.unlink()
        return True

    def fs_copy(source, destination):
        source_path = resolve(source)
        destination_path = resolve(destination)
        if source_path.is_dir():
            return str(_shutil.copytree(source_path, destination_path, dirs_exist_ok=True))
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        return str(_Path(_shutil.copy2(source_path, destination_path)))

    def fs_move(source, destination):
        destination_path = resolve(destination)
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        return str(_shutil.move(str(resolve(source)), str(destination_path)))

    def fs_size(path):
        return resolve(path).stat().st_size

    def fs_absolute(path="."):
        return str(resolve(path))

    fs = ChefModule("fs", {
        "cwd": lambda: str(_Path(interpreter.current_directory).resolve()),
        "exists": fs_exists,
        "is_file": fs_is_file,
        "is_dir": fs_is_dir,
        "read_text": fs_read_text,
        "write_text": fs_write_text,
        "append_text": fs_append_text,
        "mkdir": fs_mkdir,
        "listdir": fs_listdir,
        "remove": fs_remove,
        "copy": fs_copy,
        "move": fs_move,
        "size": fs_size,
        "absolute": fs_absolute,
    })

    def process_run(command, args=None, cwd=None, timeout=30, capture_output=True, check=False):
        if isinstance(command, (list, tuple)):
            if args is not None:
                raise ValueError("Pass either a command list or command plus args, not both.")
            argv = [str(item) for item in command]
        else:
            argv = [str(command)] + [str(item) for item in (args or [])]
        if not argv or not argv[0]:
            raise ValueError("A process command is required.")
        timeout = float(timeout)
        if not 0 < timeout <= 3600:
            raise ValueError("Process timeout must be greater than 0 and at most 3600 seconds.")
        working_directory = str(resolve(cwd)) if cwd is not None else str(_Path(interpreter.current_directory).resolve())
        completed = _subprocess.run(
            argv,
            cwd=working_directory,
            capture_output=bool(capture_output),
            text=True,
            timeout=timeout,
            shell=False,
            check=False,
        )
        result = {
            "args": argv,
            "returncode": completed.returncode,
            "exit_code": completed.returncode,
            "stdout": completed.stdout or "",
            "stderr": completed.stderr or "",
        }
        if check and completed.returncode != 0:
            error = RuntimeError(
                f"Process exited with code {completed.returncode}: {argv[0]}"
            )
            error.result = result
            raise error
        return result

    process = ChefModule("process", {
        "run": process_run,
        "which": lambda name: _shutil.which(str(name)),
    })

    def env_get(name, default=None):
        return _os.environ.get(str(name), default)

    def env_set(name, value):
        _os.environ[str(name)] = str(value)
        return str(value)

    def env_delete(name):
        return _os.environ.pop(str(name), None) is not None

    env = ChefModule("env", {
        "get": env_get,
        "set": env_set,
        "delete": env_delete,
        "all": lambda: dict(_os.environ),
        "expand": lambda value: _os.path.expandvars(str(value)),
    })

    def os_chdir(path):
        target = resolve(path)
        if not target.is_dir():
            raise NotADirectoryError(str(target))
        interpreter.current_directory = target
        return str(target)

    os_module = ChefModule("os", {
        "name": _os.name,
        "platform": _platform.system(),
        "platform_release": _platform.release(),
        "architecture": _platform.machine(),
        "python_version": _platform.python_version(),
        "cpu_count": _os.cpu_count() or 1,
        "pid": _os.getpid(),
        "ppid": _os.getppid(),
        "home": str(_Path.home()),
        "separator": _os.sep,
        "cwd": lambda: str(_Path(interpreter.current_directory).resolve()),
        "chdir": os_chdir,
        "join": lambda *parts: str(_Path(*[str(part) for part in parts])),
        "absolute": lambda path: str(resolve(path)),
    })

    time_module = ChefModule("time", {
        "now": lambda: _datetime.now().astimezone().isoformat(),
        "timestamp": _time.time,
        "monotonic": _time.monotonic,
        "sleep": lambda seconds: _time.sleep(max(0, min(float(seconds), 86400))),
        "format": lambda timestamp, pattern="%Y-%m-%d %H:%M:%S": _datetime.fromtimestamp(float(timestamp)).strftime(pattern),
    })

    def net_dns(hostname):
        return sorted({
            item[4][0]
            for item in _socket.getaddrinfo(str(hostname), None)
        })

    def net_port_open(hostname, port, timeout=3):
        port = int(port)
        timeout = float(timeout)
        if not 1 <= port <= 65535:
            raise ValueError("Port must be between 1 and 65535.")
        if not 0.1 <= timeout <= 15:
            raise ValueError("Timeout must be between 0.1 and 15 seconds.")
        try:
            with _socket.create_connection((str(hostname), port), timeout=timeout):
                return True
        except (OSError, _socket.timeout):
            return False

    def net_url_parts(url):
        parsed = _urlparse(str(url))
        return {
            "scheme": parsed.scheme,
            "host": parsed.hostname,
            "port": parsed.port,
            "path": parsed.path or "/",
            "query": parsed.query,
        }

    net = ChefModule("net", {
        "dns": net_dns,
        "port_open": net_port_open,
        "url_parts": net_url_parts,
    })


    math_module = ChefModule("math", {
        "pi": _math.pi,
        "e": _math.e,
        "tau": _math.tau,
        "inf": _math.inf,
        "nan": _math.nan,
        "abs": abs,
        "ceil": _math.ceil,
        "floor": _math.floor,
        "trunc": _math.trunc,
        "sqrt": _math.sqrt,
        "cbrt": getattr(_math, "cbrt", lambda value: float(value) ** (1 / 3)),
        "pow": _math.pow,
        "exp": _math.exp,
        "log": _math.log,
        "log10": _math.log10,
        "log2": _math.log2,
        "sin": _math.sin,
        "cos": _math.cos,
        "tan": _math.tan,
        "asin": _math.asin,
        "acos": _math.acos,
        "atan": _math.atan,
        "atan2": _math.atan2,
        "degrees": _math.degrees,
        "radians": _math.radians,
        "factorial": _math.factorial,
        "gcd": _math.gcd,
        "lcm": _math.lcm,
        "is_finite": _math.isfinite,
        "is_nan": _math.isnan,
        "clamp": lambda value, low, high: max(low, min(value, high)),
        "lerp": lambda start, end, amount: start + (end - start) * amount,
        "map_range": lambda value, in_min, in_max, out_min, out_max: out_min if in_max == in_min else out_min + ((value - in_min) / (in_max - in_min)) * (out_max - out_min),
        "distance": lambda x1, y1, x2, y2: _math.hypot(x2 - x1, y2 - y1),
        "average": lambda values: _math.fsum(values) / len(values) if len(values) else 0,
        "median": _statistics.median,
    })

    strings_module = ChefModule("strings", {
        "lower": lambda value: str(value).lower(),
        "upper": lambda value: str(value).upper(),
        "title": lambda value: str(value).title(),
        "capitalize": lambda value: str(value).capitalize(),
        "casefold": lambda value: str(value).casefold(),
        "trim": lambda value, chars=None: str(value).strip(chars),
        "ltrim": lambda value, chars=None: str(value).lstrip(chars),
        "rtrim": lambda value, chars=None: str(value).rstrip(chars),
        "split": lambda value, separator=None, maxsplit=-1: str(value).split(separator, maxsplit),
        "rsplit": lambda value, separator=None, maxsplit=-1: str(value).rsplit(separator, maxsplit),
        "join": lambda separator, values: str(separator).join(str(item) for item in values),
        "replace": lambda value, old, new, count=-1: str(value).replace(str(old), str(new), int(count)),
        "starts_with": lambda value, prefix: str(value).startswith(str(prefix)),
        "ends_with": lambda value, suffix: str(value).endswith(str(suffix)),
        "contains": lambda value, part: str(part) in str(value),
        "count": lambda value, part: str(value).count(str(part)),
        "find": lambda value, part: str(value).find(str(part)),
        "rfind": lambda value, part: str(value).rfind(str(part)),
        "is_alpha": lambda value: str(value).isalpha(),
        "is_digit": lambda value: str(value).isdigit(),
        "is_numeric": lambda value: str(value).isnumeric(),
        "is_alnum": lambda value: str(value).isalnum(),
        "is_space": lambda value: str(value).isspace(),
        "pad_left": lambda value, width, fill=" ": str(value).rjust(int(width), str(fill)[:1] or " "),
        "pad_right": lambda value, width, fill=" ": str(value).ljust(int(width), str(fill)[:1] or " "),
        "center": lambda value, width, fill=" ": str(value).center(int(width), str(fill)[:1] or " "),
        "repeat": lambda value, count: str(value) * max(0, min(int(count), 1000000)),
        "reverse": lambda value: str(value)[::-1],
        "lines": lambda value: str(value).splitlines(),
        "word_count": lambda value: len(str(value).split()),
        "truncate": lambda value, length, suffix="...": str(value) if len(str(value)) <= int(length) else str(value)[:max(0, int(length) - len(str(suffix)))] + str(suffix),
        "wrap": lambda value, width=80: _textwrap.fill(str(value), width=max(1, min(int(width), 10000))),
    })

    def collections_unique(values):
        result = []
        for value in values:
            if value not in result:
                result.append(value)
        return result

    def collections_flatten(values, depth=1):
        result = []
        for value in values:
            if isinstance(value, (list, tuple)) and depth > 0:
                result.extend(collections_flatten(value, depth - 1))
            else:
                result.append(value)
        return result

    def collections_chunk(values, size):
        size = int(size)
        if size <= 0:
            raise ValueError("Chunk size must be greater than zero.")
        values = list(values)
        return [values[index:index + size] for index in range(0, len(values), size)]

    def collections_group_by(values, key):
        grouped = {}
        for value in values:
            group = key(value) if callable(key) else (value.get(key) if isinstance(value, dict) else getattr(value, str(key)))
            grouped.setdefault(group, []).append(value)
        return grouped

    collections_module = ChefModule("collections", {
        "unique": collections_unique,
        "flatten": collections_flatten,
        "chunk": collections_chunk,
        "group_by": collections_group_by,
        "count": lambda values, target: sum(1 for value in values if value == target),
        "frequencies": lambda values: dict(_collections.Counter(values)),
        "first": lambda values, default=None: next(iter(values), default),
        "last": lambda values, default=None: next(reversed(values), default) if hasattr(values, "__reversed__") else (list(values)[-1] if values else default),
        "take": lambda values, count: list(values)[:max(0, int(count))],
        "drop": lambda values, count: list(values)[max(0, int(count)):],
        "partition": lambda values, predicate: ([value for value in values if predicate(value)], [value for value in values if not predicate(value)]),
        "sum": sum,
        "min": min,
        "max": max,
        "sorted": sorted,
        "reversed": lambda values: list(reversed(values)),
        "enumerate": lambda values, start=0: list(enumerate(values, int(start))),
        "zip": lambda *values: list(zip(*values)),
    })

    def json_read(path, encoding="utf-8"):
        return _json.loads(resolve(path).read_text(encoding=encoding))

    def json_write(path, value, indent=2, encoding="utf-8", sort_keys=False):
        target = resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(_json.dumps(value, ensure_ascii=False, indent=indent, sort_keys=bool(sort_keys)), encoding=encoding)
        return str(target)

    json_module = ChefModule("json", {
        "parse": _json.loads,
        "stringify": lambda value, indent=None, sort_keys=False: _json.dumps(value, ensure_ascii=False, indent=indent, sort_keys=bool(sort_keys)),
        "read": json_read,
        "write": json_write,
    })

    random_module = ChefModule("random", {
        "seed": _random.seed,
        "random": _random.random,
        "uniform": _random.uniform,
        "integer": _random.randint,
        "range": _random.randrange,
        "choice": _random.choice,
        "sample": _random.sample,
        "shuffle": lambda values: _random.sample(list(values), k=len(values)),
        "chance": lambda probability: _random.random() < max(0.0, min(1.0, float(probability))),
    })


    def csv_parse(text, headers=True, delimiter=","):
        stream = _io.StringIO(str(text), newline="")
        if headers:
            return list(_csv.DictReader(stream, delimiter=str(delimiter)))
        return [list(row) for row in _csv.reader(stream, delimiter=str(delimiter))]

    def csv_stringify(rows, headers=None, delimiter=","):
        rows = list(rows)
        stream = _io.StringIO(newline="")
        if rows and isinstance(rows[0], dict):
            fieldnames = list(headers) if headers is not None else list(rows[0].keys())
            writer = _csv.DictWriter(stream, fieldnames=fieldnames, delimiter=str(delimiter))
            writer.writeheader()
            writer.writerows(rows)
        else:
            writer = _csv.writer(stream, delimiter=str(delimiter))
            writer.writerows(rows)
        return stream.getvalue()

    def csv_read(path, headers=True, delimiter=",", encoding="utf-8"):
        with resolve(path).open("r", encoding=encoding, newline="") as stream:
            if headers:
                return list(_csv.DictReader(stream, delimiter=str(delimiter)))
            return [list(row) for row in _csv.reader(stream, delimiter=str(delimiter))]

    def csv_write(path, rows, headers=None, delimiter=",", encoding="utf-8"):
        target = resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        text = csv_stringify(rows, headers=headers, delimiter=delimiter)
        target.write_text(text, encoding=encoding, newline="")
        return str(target)

    csv_module = ChefModule("csv", {
        "parse": csv_parse,
        "stringify": csv_stringify,
        "read": csv_read,
        "write": csv_write,
    })

    def path_parts(value):
        return _Path(str(value)).parts

    path_module = ChefModule("path", {
        "join": lambda *parts: str(_Path(*[str(part) for part in parts])),
        "absolute": lambda value: str(resolve(value)),
        "name": lambda value: _Path(str(value)).name,
        "stem": lambda value: _Path(str(value)).stem,
        "suffix": lambda value: _Path(str(value)).suffix,
        "parent": lambda value: str(_Path(str(value)).parent),
        "parts": path_parts,
        "exists": lambda value: resolve(value).exists(),
        "is_file": lambda value: resolve(value).is_file(),
        "is_dir": lambda value: resolve(value).is_dir(),
        "with_suffix": lambda value, suffix: str(_Path(str(value)).with_suffix(str(suffix))),
        "relative_to": lambda value, base: str(resolve(value).relative_to(resolve(base))),
    })


    encoding_module = ChefModule("encoding", {
        "base64_encode": lambda value: _base64.b64encode(value if isinstance(value, bytes) else str(value).encode("utf-8")).decode("ascii"),
        "base64_decode": lambda value: _base64.b64decode(str(value), validate=True).decode("utf-8"),
        "hex_encode": lambda value: (value if isinstance(value, bytes) else str(value).encode("utf-8")).hex(),
        "hex_decode": lambda value: bytes.fromhex(str(value)).decode("utf-8"),
        "url_encode": lambda value: _url_quote(str(value), safe=""),
        "url_decode": lambda value: _url_unquote(str(value)),
        "utf8_encode": lambda value: list(str(value).encode("utf-8")),
        "utf8_decode": lambda values: bytes(int(value) for value in values).decode("utf-8"),
    })

    from runtime.gui import build_ui_module
    ui_module = build_ui_module(interpreter, ChefModule)

    return {
        "ui": ui_module,
        "encoding": encoding_module,
        "csv": csv_module,
        "path": path_module,
        "math": math_module,
        "strings": strings_module,
        "collections": collections_module,
        "json": json_module,
        "random": random_module,
        "fs": fs,
        "process": process,
        "env": env,
        "os": os_module,
        "time": time_module,
        "net": net,
    }
