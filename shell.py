
import os
import re
import sys
from pathlib import Path
from typing import Optional

from commands import CommandManager
from environment import Environment
from interpreter import ChefError, ChefInterpreter, StopSignal


class ChefShell:
    VERSION = "1.0.0"

    def __init__(
        self,
        base_directory: Optional[str] = None,
        command_directory: Optional[str] = None,
        plugin_directory: Optional[str] = None,
        history_file: Optional[str] = None,
    ):
        self.base_directory = Path(
            base_directory or Path.cwd()
        ).resolve()

        self.command_directory = Path(
            command_directory or self.base_directory / "ChefCommands"
        ).resolve()

        self.plugin_directory = Path(
            plugin_directory or self.base_directory / "ChefPlugins"
        ).resolve()

        self.history_file = Path(
            history_file or Path.home() / ".chef_history"
        )

        self.history = []
        self.running = False
        self.buffer = []
        self.continuation_prompt = "... "

        self.environment = Environment(name="global")

        self.commands = CommandManager(
            base_directory=self.base_directory,
            command_directory=self.command_directory,
            history=self.history,
        )

        self.interpreter = ChefInterpreter(
            environment=self.environment,
            output=self.write,
            input_function=input,
            command_handler=self.commands.execute,
            plugin_directory=self.plugin_directory,
            base_directory=self.base_directory,
        )

        self.load_history()

    def write(self, value=""):
        print(value)

    def load_history(self):
        if not self.history_file.exists():
            return

        try:
            lines = self.history_file.read_text(
                encoding="utf-8"
            ).splitlines()

            self.history.extend(lines)

        except OSError:
            pass

    def save_history(self):
        try:
            self.history_file.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            self.history_file.write_text(
                "\n".join(self.history),
                encoding="utf-8"
            )

        except OSError:
            pass

    def add_history(self, source):
        source = source.strip()

        if not source:
            return

        if self.history and self.history[-1] == source:
            return

        self.history.append(source)

    def get_prompt(self):
        try:
            directory = self.interpreter.current_directory
            directory = Path(directory).resolve()

            return f"Chef [{directory}] > "

        except Exception:
            return "Chef > "

    def is_block_start(self, line):
        line = line.strip()

        if not line or line.startswith("#"):
            return False

        patterns = [
            r"^if\s+.+$",
            r"^while\s+.+$",
            r"^def\s+[A-Za-z_]\w*\s*(?:\(.*\))?\s*:?\s*$",
            r"^repeat\s+(?:\d+|[A-Za-z_]\w*|\(.+\))\s*:?\s*$",
        ]

        return any(
            re.match(pattern, line)
            for pattern in patterns
        )

    def is_block_end(self, line):
        line = line.strip()

        return line in {
            "endif",
            "endrepeat",
            "endwhile",
            "endef",
        }

    def needs_more_input(self, source):
        depth = 0

        for line in source.splitlines():
            if self.is_block_start(line):
                depth += 1

            elif self.is_block_end(line):
                depth -= 1

        return depth > 0

    def execute_source(self, source, filename=None):
        source = source.strip()

        if not source:
            return

        self.add_history(source)

        try:
            self.interpreter.execute_source(
                source,
                filename=filename
            )

        except StopSignal:
            self.running = False

        except ChefError as error:
            self.write(error)

        except KeyboardInterrupt:
            self.write("\nExecution interrupted.")

        except Exception as error:
            self.write(f"Unexpected error: {error}")

    def execute_line(self, line):
        line = line.strip()

        if not line:
            return

        if line.startswith("#"):
            return

        if line in {"quit", ":quit", ":exit"}:
            self.running = False
            return

        if line == "clear":
            self.commands.command_clear([], self.interpreter)
            return

        if line.startswith(":"):
            self.execute_shell_command(line)
            return

        self.execute_source(line)

    def execute_shell_command(self, line):
        parts = line.split(maxsplit=1)

        command = parts[0].lower()
        arguments = parts[1] if len(parts) > 1 else ""

        if command in {":help", ":?"}:
            self.show_help()

        elif command == ":history":
            self.show_history()

        elif command == ":clear":
            self.commands.command_clear([], self.interpreter)

        elif command == ":run":
            if not arguments:
                self.write("Usage: :run <file.chef>")
                return

            self.run_file(arguments)

        elif command == ":reload":
            self.commands.load_commands()
            self.write("Commands reloaded.")

        elif command == ":version":
            self.write(f"Chef Terminal {self.VERSION}")

        else:
            self.write(f"Unknown shell command: {command}")

    def show_help(self):
        self.write(
            """
Chef Terminal

Chef language:
    print "Hello"
    name = "Elliot"
    if name == "Elliot"
        print "Welcome!"
    endif

    repeat 5
        print "Hello again"
    endrepeat

    def greet(name)
        print "Hello, {name}"
    endef

    greet "Elliot"

Terminal commands:
    ls
    cd <directory>
    pwd
    cat <file>
    mkdir <directory>
    touch <file>
    rm <file>
    help

Shell commands:
    :help
    :history
    :clear
    :run <file.chef>
    :reload
    :version
    :quit
"""
        )

    def show_history(self):
        if not self.history:
            self.write("No command history.")
            return

        for index, entry in enumerate(self.history, start=1):
            self.write(f"{index}: {entry}")

    def run_file(self, filename):
        path = Path(filename).expanduser()

        if not path.is_absolute():
            path = self.interpreter.current_directory / path

        path = path.resolve()

        if not path.exists():
            self.write(f"File not found: {path}")
            return

        if not path.is_file():
            self.write(f"Not a file: {path}")
            return

        if path.suffix.lower() != ".chef":
            self.write("Chef scripts must use the .chef extension.")
            return

        try:
            source = path.read_text(encoding="utf-8")

        except OSError as error:
            self.write(f"Could not read file: {error}")
            return

        previous_environment = self.interpreter.environment
        previous_directory = self.interpreter.current_directory
        previous_filename = self.interpreter.current_filename

        previous_opened = self.interpreter.script_opened
        previous_script_name = self.interpreter.script_name
        previous_script_path = self.interpreter.script_path

        script_environment = Environment(
            parent=previous_environment,
            name=path.stem
        )

        script_environment.assign("opened", True)
        script_environment.assign("script_name", path.stem)
        script_environment.assign("script_path", str(path))

        self.interpreter.environment = script_environment
        self.interpreter.current_directory = path.parent
        self.interpreter.current_filename = str(path)

        self.interpreter.script_opened = True
        self.interpreter.script_name = path.stem
        self.interpreter.script_path = str(path)

        try:
            self.interpreter.execute_source(
                source,
                filename=str(path)
            )

        except StopSignal:
            self.running = False

        except ChefError as error:
            self.write(error)

        except KeyboardInterrupt:
            self.write("\nScript interrupted.")

        except Exception as error:
            self.write(f"Script error: {error}")

        finally:
            self.interpreter.environment = previous_environment
            self.interpreter.current_directory = previous_directory
            self.interpreter.current_filename = previous_filename

            self.interpreter.script_opened = previous_opened
            self.interpreter.script_name = previous_script_name
            self.interpreter.script_path = previous_script_path

    def process_input(self, line):
        if not self.buffer:
            if not line.strip():
                return

            if line.strip().startswith(":"):
                self.execute_shell_command(line.strip())
                return

            if line.strip() in {"quit", ":quit", ":exit"}:
                self.running = False
                return

        self.buffer.append(line)

        source = "\n".join(self.buffer)

        if self.needs_more_input(source):
            return

        self.buffer.clear()
        self.execute_line(source)

    def run(self):
        self.running = True

        self.write(f"Chef Terminal {self.VERSION}")
        self.write("Type :help for help.\n")

        while self.running:
            try:
                prompt = (
                    self.continuation_prompt
                    if self.buffer
                    else self.get_prompt()
                )

                line = input(prompt)

                self.process_input(line)

            except KeyboardInterrupt:
                if self.buffer:
                    self.buffer.clear()
                    self.write("\nInput cancelled.")
                else:
                    self.write("\nUse :quit to exit.")

            except EOFError:
                self.write("")
                self.running = False

        self.save_history()
        self.write("Chef Terminal closed.")

    def run_file_and_exit(self, filename):
        self.run_file(filename)
        self.save_history()
