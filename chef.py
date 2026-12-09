
import argparse
import sys
from pathlib import Path

from shell import ChefShell


VERSION = "1.0.0"


def create_argument_parser():
    parser = argparse.ArgumentParser(
        prog="chef",
        description="Chef Terminal - a programmable command-line environment."
    )

    parser.add_argument(
        "file",
        nargs="?",
        help="Chef script to execute."
    )

    parser.add_argument(
        "arguments",
        nargs="*",
        help="Arguments passed to the Chef script."
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"Chef Terminal {VERSION}"
    )

    parser.add_argument(
        "--opened",
        action="store_true",
        help="Set the opened script variable."
    )

    parser.add_argument(
        "--pause",
        action="store_true",
        help="Pause after script execution."
    )

    parser.add_argument(
        "--no-history",
        action="store_true",
        help="Disable persistent command history."
    )

    parser.add_argument(
        "--commands",
        help="Custom command directory."
    )

    parser.add_argument(
        "--plugins",
        help="Python plugin directory."
    )

    parser.add_argument(
        "--directory",
        help="Set the initial working directory."
    )

    return parser


def main(argv=None):
    parser = create_argument_parser()
    args = parser.parse_args(argv)

    base_directory = Path(__file__).resolve().parent

    initial_directory = (
        Path(args.directory).expanduser().resolve()
        if args.directory
        else Path.cwd().resolve()
    )

    history_file = (
        None
        if args.no_history
        else Path.home() / ".chef_history"
    )

    shell = ChefShell(
        base_directory=base_directory,
        command_directory=args.commands,
        plugin_directory=args.plugins,
        history_file=history_file,
    )

    shell.interpreter.current_directory = initial_directory

    if args.file:
        script_path = Path(args.file).expanduser()

        if not script_path.is_absolute():
            script_path = initial_directory / script_path

        script_path = script_path.resolve()

        if not script_path.exists():
            print(f"Chef: File not found: {script_path}", file=sys.stderr)
            return 1

        if not script_path.is_file():
            print(f"Chef: Not a file: {script_path}", file=sys.stderr)
            return 1

        if script_path.suffix.lower() != ".chef":
            print("Chef: Script files must use the .chef extension.", file=sys.stderr)
            return 1

        shell.environment.assign("args", args.arguments)
        shell.environment.assign("argc", len(args.arguments))

        for index, value in enumerate(args.arguments):
            shell.environment.assign(f"arg{index}", value)

        shell.interpreter.script_opened = args.opened

        shell.run_file_and_exit(str(script_path))

        if args.pause:
            try:
                input("Press Enter to continue...")
            except (EOFError, KeyboardInterrupt):
                pass

        return 0

    shell.run()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())

    except KeyboardInterrupt:
        print("\nChef interrupted.")
        raise SystemExit(130)
