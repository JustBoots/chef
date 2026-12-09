
import sys
import winreg
import ctypes

from pathlib import Path


def install_association():

    if sys.platform != "win32":
        print("Windows is required.")
        return

    chef_path = Path(__file__).resolve().parent
    interpreter = Path(sys.executable).resolve()

    extension = ".chef"
    prog_id = "ChefTerminal.Script"

    command = (
        f'"{interpreter}" '
        f'"{chef_path / "chef.py"}" '
        f'--pause "%1"'
    )

    try:

        # Register the .chef extension
        with winreg.CreateKey(
            winreg.HKEY_CURRENT_USER,
            rf"Software\Classes\{extension}"
        ) as key:

            winreg.SetValueEx(
                key, "", 0, winreg.REG_SZ, prog_id
            )

        # Register the application
        with winreg.CreateKey(
            winreg.HKEY_CURRENT_USER,
            rf"Software\Classes\{prog_id}"
        ) as key:

            winreg.SetValueEx(
                key, "", 0, winreg.REG_SZ,
                "Chef Script"
            )

        # Register the open command
        with winreg.CreateKey(
            winreg.HKEY_CURRENT_USER,
            rf"Software\Classes\{prog_id}\shell\open\command"
        ) as key:

            winreg.SetValueEx(
                key, "", 0, winreg.REG_SZ, command
            )

        # Notify Windows
        ctypes.windll.shell32.SHChangeNotify(
            0x08000000, 0, None, None
        )

        print("Chef file association installed!")
        print("Double-click any .chef file to execute it.")

    except PermissionError:
        print("Permission denied while registering Chef.")

    except OSError as error:
        print(f"Installation failed: {error}")


if __name__ == "__main__":
    install_association()
