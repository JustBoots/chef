"""Safe, interpreter-aware standard library modules for Chef."""

import os as _os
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

    def __getattr__(self, name):
        if name.startswith("_") or name not in self._exports:
            raise AttributeError(
                f"Module '{self.name}' has no exported member '{name}'."
            )
        return self._exports[name]

    def __dir__(self):
        return sorted(self._exports)

    def __repr__(self):
        return f"<ChefModule {self.name}>"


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

    return {
        "fs": fs,
        "process": process,
        "env": env,
        "os": os_module,
        "time": time_module,
        "net": net,
    }
