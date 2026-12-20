
import os
import shlex
import shutil
import subprocess
import sys

from pathlib import Path, PureWindowsPath

from interpreter import ChefError, StopSignal


class CommandError(Exception):
    pass


class CommandManager:
    def __init__(
        self,
        base_directory=None,
        command_directory=None,
        history=None,
    ):
        self.base_directory = Path(
            base_directory or Path.cwd()
        ).resolve()

        self.command_directory = Path(
            command_directory or self.base_directory / "ChefCommands"
        ).resolve()

        self.base_commands_directory = (
            self.find_directory("Base")
        )

        self.custom_commands_directory = (
            self.find_directory("Custom")
        )

        self.history = history if history is not None else []

        self.commands = {}
        self.aliases = {}
        self.metadata = {}

        self.load_commands()

    def find_directory(self, name):
        if not self.command_directory.exists():
            return self.command_directory / name

        for path in self.command_directory.iterdir():
            if path.is_dir() and path.name.lower() == name.lower():
                return path

        return self.command_directory / name

    def parse_arguments(self, raw_arguments):
        try:
            return shlex.split(
                raw_arguments,
                posix=(os.name != "nt"),
            )
        except ValueError as error:
            raise CommandError(
                f"Invalid command arguments: {error}"
            ) from error

    def clean_argument(self, argument):
        if (
            len(argument) >= 2
            and argument[0] == argument[-1]
            and argument[0] in ("'", '"')
        ):
            return argument[1:-1]

        return argument

    def resolve_path(self, argument, interpreter):
        raw_path = self.clean_argument(str(argument)).strip()

        if not raw_path:
            return interpreter.current_directory.resolve()

        raw_path = os.path.expandvars(
            os.path.expanduser(raw_path)
        )

        if os.name == "nt":
            windows_path = PureWindowsPath(raw_path)

            if windows_path.drive and not windows_path.root:
                drive = windows_path.drive

                raw_path = drive + "\\"

            elif raw_path.startswith("\\\\"):
                pass

            elif len(raw_path) == 2 and raw_path[1] == ":":
                raw_path += "\\"

            raw_path = raw_path.replace("/", "\\")

            path = Path(raw_path)

            if not path.is_absolute():
                path = interpreter.current_directory / path

        else:
            path = Path(raw_path)

            if not path.is_absolute():
                path = interpreter.current_directory / path

        try:
            return path.resolve()
        except (OSError, RuntimeError):
            return path

    def emit(self, interpreter, value=""):
        interpreter.emit(value)

    def load_commands(self):
        self.commands.clear()
        self.aliases.clear()
        self.metadata.clear()

        directories = (
            self.base_commands_directory,
            self.custom_commands_directory,
        )

        for directory in directories:
            if not directory.exists():
                continue

            for path in sorted(directory.iterdir()):
                if path.suffix.lower() != ".chef":
                    continue

                if path.name.startswith("_"):
                    continue

                if not path.is_file():
                    continue

                self.register_command(path)

    def parse_metadata(self, path):
        metadata = {
            "Command": path.stem,
            "Description": "",
            "Author": "",
            "Version": "1.0",
            "Usage": "",
            "Aliases": [],
        }

        try:
            lines = path.read_text(
                encoding="utf-8"
            ).splitlines()

        except OSError:
            return metadata

        for line in lines:
            stripped = line.strip()

            if not stripped:
                continue

            if not stripped.startswith("#"):
                break

            content = stripped[1:].strip()

            if ":" not in content:
                continue

            key, value = content.split(":", 1)

            key = key.strip().lower()
            value = value.strip()

            if key == "description":
                metadata["Description"] = value

            elif key == "author":
                metadata["Author"] = value

            elif key == "version":
                metadata["Version"] = value

            elif key == "usage":
                metadata["Usage"] = value

            elif key == "aliases":
                metadata["Aliases"] = [
                    alias.strip()
                    for alias in value.split(",")
                    if alias.strip()
                ]

        return metadata

    def register_command(self, path):
        name = path.stem.lower()

        if not name.isidentifier():
            return

        metadata = self.parse_metadata(path)

        self.commands[name] = path
        self.metadata[name] = metadata

        for alias in metadata["Aliases"]:
            alias = alias.lower()

            if alias.isidentifier():
                self.aliases[alias] = name

    def resolve_command(self, name):
        name = name.lower()
        visited = set()

        while name in self.aliases:
            if name in visited:
                raise CommandError(
                    f"Circular command alias detected: {name}."
                )

            visited.add(name)
            name = self.aliases[name]

        return name

    def execute(
        self,
        name,
        raw_arguments,
        interpreter,
    ):
        name = self.resolve_command(name)

        arguments = self.parse_arguments(raw_arguments)

        arguments = [
            self.clean_argument(argument)
            for argument in arguments
        ]

        try:
            if name in self.commands:
                return self.execute_custom(
                    name,
                    arguments,
                    interpreter,
                )

            return self.execute_builtin(
                name,
                arguments,
                interpreter,
            )

        except CommandError as error:
            raise ChefError(
                str(error),
                interpreter.current_filename,
            ) from error

    def execute_builtin(
        self,
        name,
        arguments,
        interpreter,
    ):
        from native_commands import COMMANDS as NATIVE_COMMANDS, run as run_native

        if name in NATIVE_COMMANDS:
            return run_native(self, name, arguments, interpreter)

        builtins = {
            "pwd": self.command_pwd,
            "cd": self.command_cd,
            "ls": self.command_ls,
            "dir": self.command_ls,
            "tree": self.command_tree,
            "cat": self.command_cat,
            "mkdir": self.command_mkdir,
            "touch": self.command_touch,
            "rm": self.command_rm,
            "echo": self.command_echo,
            "history": self.command_history,
            "clear": self.command_clear,
            "help": self.command_help,
            "which": self.command_which,
            "commands": self.command_list,
            "plugins": self.command_plugins,
            "exit": self.command_exit,
        }

        command = builtins.get(name)

        if command is not None:
            return command(
                arguments,
                interpreter,
            )

        return self.execute_external(
            name,
            arguments,
            interpreter,
        )

    def require_arguments(
        self,
        name,
        arguments,
        minimum=1,
        maximum=None,
    ):
        if len(arguments) < minimum:
            raise CommandError(
                f"Usage: {name} requires at least {minimum} argument(s)."
            )

        if maximum is not None and len(arguments) > maximum:
            raise CommandError(
                f"Usage: {name} accepts at most {maximum} argument(s)."
            )

    def command_pwd(self, arguments, interpreter):
        self.emit(
            interpreter,
            str(interpreter.current_directory),
        )

    def command_cd(self, arguments, interpreter):
        if not arguments:
            destination = Path.home()

        elif arguments[0] == "-":
            destination = getattr(
                interpreter,
                "previous_directory",
                interpreter.base_directory,
            )

        else:
            destination = self.resolve_path(
                arguments[0],
                interpreter,
            )

        if not destination.exists():
            raise CommandError(
                f"Directory does not exist: {destination}"
            )

        if not destination.is_dir():
            raise CommandError(
                f"Not a directory: {destination}"
            )

        previous = interpreter.current_directory

        interpreter.previous_directory = previous
        interpreter.current_directory = destination

        return destination

    def command_ls(self, arguments, interpreter):
        path = (
            self.resolve_path(arguments[0], interpreter)
            if arguments
            else interpreter.current_directory
        )

        if not path.exists():
            raise CommandError(
                f"Path does not exist: {path}"
            )

        if path.is_file():
            self.emit(interpreter, path.name)
            return

        entries = sorted(
            path.iterdir(),
            key=lambda item: (
                not item.is_dir(),
                item.name.lower(),
            ),
        )

        for entry in entries:
            suffix = "/" if entry.is_dir() else ""
            self.emit(interpreter, entry.name + suffix)

    def command_tree(self, arguments, interpreter):
        root = (
            self.resolve_path(arguments[0], interpreter)
            if arguments
            else interpreter.current_directory
        )

        if not root.exists() or not root.is_dir():
            raise CommandError(
                f"Invalid directory: {root}"
            )

        self.emit(interpreter, str(root))

        def walk(directory, prefix="", depth=0):
            if depth >= 30:
                return

            try:
                entries = sorted(
                    directory.iterdir(),
                    key=lambda item: (
                        not item.is_dir(),
                        item.name.lower(),
                    ),
                )

            except PermissionError:
                return

            for index, entry in enumerate(entries):
                last = index == len(entries) - 1

                branch = "`-- " if last else "|-- "

                self.emit(
                    interpreter,
                    prefix + branch + entry.name,
                )

                if entry.is_dir():
                    extension = "    " if last else "|   "

                    walk(
                        entry,
                        prefix + extension,
                        depth + 1,
                    )

        walk(root)

    def command_cat(self, arguments, interpreter):
        self.require_arguments("cat", arguments)

        for argument in arguments:
            path = self.resolve_path(
                argument,
                interpreter,
            )

            if not path.is_file():
                raise CommandError(
                    f"File does not exist: {path}"
                )

            try:
                content = path.read_text(
                    encoding="utf-8"
                )

            except UnicodeDecodeError:
                raise CommandError(
                    f"Cannot display binary file: {path}"
                )

            self.emit(
                interpreter,
                content.rstrip("\n"),
            )

    def command_mkdir(self, arguments, interpreter):
        self.require_arguments("mkdir", arguments)

        for argument in arguments:
            path = self.resolve_path(
                argument,
                interpreter,
            )

            path.mkdir(
                parents=True,
                exist_ok=True,
            )

    def command_touch(self, arguments, interpreter):
        self.require_arguments("touch", arguments)

        for argument in arguments:
            path = self.resolve_path(
                argument,
                interpreter,
            )

            path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            path.touch(exist_ok=True)

    def command_rm(self, arguments, interpreter):
        self.require_arguments("rm", arguments)

        recursive = False
        force = False
        paths = []

        for argument in arguments:
            if argument in ("-r", "-R", "--recursive"):
                recursive = True

            elif argument in ("-f", "--force"):
                force = True

            elif argument in ("-rf", "-fr"):
                recursive = True
                force = True

            else:
                paths.append(argument)

        self.require_arguments("rm", paths)

        for argument in paths:
            path = self.resolve_path(
                argument,
                interpreter,
            )

            if not path.exists():
                if force:
                    continue

                raise CommandError(
                    f"Path does not exist: {path}"
                )

            if path.is_dir():
                if not recursive:
                    raise CommandError(
                        f"Cannot remove directory without -r: {path}"
                    )

                shutil.rmtree(path)

            else:
                path.unlink()

    def command_echo(self, arguments, interpreter):
        self.emit(
            interpreter,
            " ".join(arguments),
        )

    def command_history(self, arguments, interpreter):
        for index, entry in enumerate(self.history, 1):
            self.emit(
                interpreter,
                f"{index}  {entry}",
            )

    def command_clear(self, arguments, interpreter):
        if sys.stdout.isatty():
            os.system(
                "cls" if os.name == "nt" else "clear"
            )

    def command_help(self, arguments, interpreter):
        if arguments:
            name = self.resolve_command(arguments[0])

            if name in self.metadata:
                metadata = self.metadata[name]

                self.emit(
                    interpreter,
                    f"{name} - {metadata['Description']}",
                )

                if metadata["Author"]:
                    self.emit(
                        interpreter,
                        f"Author: {metadata['Author']}",
                    )

                self.emit(
                    interpreter,
                    f"Version: {metadata['Version']}",
                )

                if metadata["Usage"]:
                    self.emit(
                        interpreter,
                        f"Usage: {metadata['Usage']}",
                    )

                if metadata["Aliases"]:
                    self.emit(
                        interpreter,
                        "Aliases: " + ", ".join(metadata["Aliases"]),
                    )

                return

            if name in self.commands:
                self.emit(
                    interpreter,
                    f"Custom command: {name}",
                )
                return

            self.emit(
                interpreter,
                f"Built-in or external command: {name}",
            )

            return

        self.emit(interpreter, "Chef commands:")
        self.emit(
            interpreter,
            "pwd cd ls dir tree cat mkdir touch rm cp mv rmdir ln readlink realpath",
        )
        self.emit(interpreter, "file stat du df findfiles grep head tail wc sort uniq cut tr")
        self.emit(interpreter, "env printenv whoami hostname uname date uptime ps kill where")
        self.emit(interpreter, "ipconfig netinfo dns portcheck ports tlsinfo httphead")
        self.emit(interpreter, "hash verifyhash strings hexdump base64 urlencode urldecode uuid json calc diff")
        self.emit(
            interpreter,
            "echo history clear help which commands plugins exit",
        )

        if self.commands:
            self.emit(interpreter, "")
            self.emit(interpreter, "Chef script commands:")

            for name in sorted(self.commands):
                description = self.metadata[name]["Description"]

                if description:
                    self.emit(
                        interpreter,
                        f"{name} - {description}",
                    )

                else:
                    self.emit(interpreter, name)

    def command_which(self, arguments, interpreter):
        self.require_arguments(
            "which",
            arguments,
            maximum=1,
        )

        name = self.resolve_command(arguments[0])

        if name in self.commands:
            self.emit(
                interpreter,
                str(self.commands[name]),
            )

            return

        if name in (
            "pwd", "cd", "ls", "dir", "tree", "cat",
            "mkdir", "touch", "rm", "echo", "history",
            "clear", "help", "which", "commands", "plugins",
            "exit",
        ) or name in __import__("native_commands").COMMANDS:
            self.emit(
                interpreter,
                f"Chef built-in: {name}",
            )

            return

        location = shutil.which(name)

        if location:
            self.emit(interpreter, location)

        else:
            self.emit(
                interpreter,
                f"Command not found: {name}",
            )

    def command_list(self, arguments, interpreter):
        for name in sorted(self.commands):
            self.emit(interpreter, name)

    def command_plugins(self, arguments, interpreter):
        manager = getattr(
            interpreter,
            "plugin_manager",
            None,
        )

        if manager is None:
            self.emit(
                interpreter,
                "Plugin manager unavailable.",
            )

            return

        self.emit(
            interpreter,
            "Available plugins:",
        )

        for name in manager.list_plugins():
            status = (
                "loaded"
                if manager.has(name)
                else "not loaded"
            )

            self.emit(
                interpreter,
                f"{name} ({status})",
            )

    def command_exit(self, arguments, interpreter):
        raise StopSignal()

    def execute_external(self, name, arguments, interpreter):
        executable = shutil.which(name)

        if executable is None:
            raise CommandError(
                f"Unknown command: {name}"
            )

        interactive_shells = (
            "cmd",
            "cmd.exe",
            "powershell",
            "powershell.exe",
            "pwsh",
            "pwsh.exe",
        )

        try:
            if (
                os.name == "nt"
                and name.lower() in interactive_shells
                and not arguments
            ):
                result = subprocess.run(
                    [executable],
                    cwd=interpreter.current_directory,
                    shell=False,
                )

                return result.returncode

            result = subprocess.run(
                [executable, *arguments],
                cwd=interpreter.current_directory,
                capture_output=True,
                text=True,
                shell=False,
            )

        except OSError as error:
            raise CommandError(
                f"Could not execute '{name}': {error}"
            ) from error

        if result.stdout:
            self.emit(
                interpreter,
                result.stdout.rstrip("\n"),
            )

        if result.stderr:
            self.emit(
                interpreter,
                result.stderr.rstrip("\n"),
            )

        if result.returncode != 0:
            raise CommandError(
                f"Command '{name}' exited with code {result.returncode}."
            )

        return result.returncode

    def execute_custom(self, name, arguments, interpreter):
        path = self.commands[name]

        return self.execute_chef_command(
            path,
            arguments,
            interpreter,
        )

    def execute_chef_command(self, path, arguments, interpreter):
        from parser import Parser
        from ast_nodes import FunctionDef

        source = path.read_text(
            encoding="utf-8"
        )

        program = Parser.from_source(
            source,
            str(path),
        ).parse()

        previous_environment = interpreter.environment
        previous_filename = interpreter.current_filename
        previous_directory = interpreter.current_directory

        local = previous_environment.child(
            f"command:{path.stem}"
        )

        local.declare("args", arguments)
        local.declare("argc", len(arguments))

        for index, argument in enumerate(arguments, 1):
            local.declare(
                f"arg{index}",
                argument,
            )

        interpreter.environment = local
        interpreter.current_filename = str(path)
        interpreter.current_directory = path.parent

        try:
            for statement in program.statements:
                if isinstance(statement, FunctionDef):
                    interpreter.execute_node(statement)

            function_name = path.stem

            if local.has_function(function_name):
                return interpreter.call_function(
                    function_name,
                    arguments,
                )

            if local.has_function("main"):
                return interpreter.call_function(
                    "main",
                    arguments,
                )

            if local.has_function("run"):
                return interpreter.call_function(
                    "run",
                    arguments,
                )

            return interpreter.execute(program)

        finally:
            interpreter.environment = previous_environment
            interpreter.current_filename = previous_filename
            interpreter.current_directory = previous_directory

    def reload_commands(self):
        self.load_commands()
