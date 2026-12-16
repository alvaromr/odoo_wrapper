r"""What only Windows needs: the bundle that installs the commands there without uv, and failures that say why.

The bundle
- On Windows each release carries ASSET, a zip scripts/bundle.py builds: python.org's embeddable Python, whose
  python.exe and pythonw.exe bear the Python Software Foundation's signature, with the package's folder beside
  them, where the embeddable's ._pth file already puts it on sys.path. No uv, no virtual environment and no git:
  security software may block an interpreter without a signed publisher, such as the one uv brings, and git may not
  be there (docs/decisions/0004-windows-bundle.md).
- install.ps1, at the repo's root, downloads it, unpacks it into the temp folder and runs
  `python -m odoo_wrapper.windows install` from there. That copies the folder to <root>\<version> (install_root(),
  under LocalAppData, as per-user programs go), writes the launchers bin\odoo.cmd and bin\odoo-dashboard.cmd, adds bin
  to the user's PATH and turns the start at login on with the installed copy, as `odoo-dashboard --autostart on`.
- Each version has its own folder, and the launchers name it relative to themselves: cmd reads a batch file in the
  console's code page, which may not hold every letter of the user's folder, while a version is ASCII. Each ends in
  `& call exit /b %%errorlevel%%`, so that cmd, which reads a running batch file again after each command, never
  reads a launcher rewritten by an update while it ran, and hands on the command's exit code: a bare `exit /b` there
  ends with 0, and `%errorlevel%` alone is read before the command runs; `call` reads it again after.
- A folder is copied or unpacked under a temporary name, then renamed (settle), and removed on a failure, so a
  version folder that exists is complete: installing the version that is there again keeps it, and so leaves
  alone a dashboard running from it, whose files Windows would not let go.
- «Actualizar ahora» (updates.py) unpacks the latest release's zip the same way, points the launchers at it and
  restarts the dashboard into it, so the folder running is never touched while it runs. Older version folders are
  removed then (prune), all but the new one and the one running; one that cannot be removed is logged and left
  for the next update.
- bundle_folder() tells a bundle by its layout, the package's folder beside the interpreter, which neither a copy
  of the repo nor a uv install has.

Failures that say why
- A program started from a packaged (MSIX) app, such as Claude's desktop app, runs in the app's container: Windows
  keeps what it writes under AppData, and in the Run key, in the app's private copy, so nothing outside the app
  sees it. packaged_app() finds out by writing a mark into LocalAppData and looking for it in each app's copy,
  Packages\<app>\LocalCache\Local, which is where Windows redirects that write. Installing, `--autostart` and
  «Actualizar ahora» refuse there and say to repeat it from a PowerShell opened from the Start menu.
- WinError 5, access denied, is how Windows answers both that container and security software that blocks a
  program: explain() says which may have done it and what to do, wherever an OSError reaches the user.
- winreg and ctypes.windll exist only on Windows, so they are imported where they are used, as autostart.py does.
"""

from __future__ import annotations

import importlib
import logging
import os
import re
import shutil
import subprocess
import sys
import uuid
import zipfile
from collections.abc import Callable, Iterable

from odoo_wrapper import process

ASSET = "odoo_wrapper-windows-x64.zip"
PROGRAMS = ("Programs", "odoo_wrapper")
BIN = "bin"
LAUNCHERS = {"odoo": "odoo_wrapper.cli", "odoo-dashboard": "odoo_wrapper.dashboard"}
VERSION = re.compile(r'^__version__ = "(\d+\.\d+\.\d+)"$', re.MULTILINE)
VERSION_FOLDER = re.compile(r"^\d+\.\d+\.\d+$")
STAGING = ".staging-"
MARK = ".odoo_wrapper-"
ACCESS_DENIED = 5
ENVIRONMENT = "Environment"
HWND_BROADCAST = 0xFFFF
WM_SETTINGCHANGE = 0x001A
SMTO_ABORTIFHUNG = 0x0002
BROADCAST_TIMEOUT_MS = 5000
PACKAGED = (
    "Windows guarda lo que escribe este programa en la copia privada de {app}, la app empaquetada desde la que lo "
    "ejecutas (como la app de escritorio de Claude), y fuera de ella no existiría. No se ha cambiado nada: repítelo "
    "en una PowerShell abierta desde el menú Inicio."
)
DENIED = (
    "Windows ha denegado el acceso. Si lo has ejecutado desde dentro de otra app, como la app de escritorio de "
    "Claude, repítelo en una PowerShell abierta desde el menú Inicio; si ya era ahí, lo ha bloqueado un programa de "
    "seguridad del equipo, como un antivirus, cuyo aviso dice qué programa: pide a quien lo gestiona que lo permita."
)
INSTALLED = "Instalado en {folder}. Abre una terminal nueva para usar odoo y odoo-dashboard."
USAGE = "Uso: python -m odoo_wrapper.windows install (lo ejecuta install.ps1)"
log = logging.getLogger(__name__)


class PackagedAppError(OSError):
    """Raised instead of writing where a packaged app's container would keep it to itself."""


def local_app_data() -> str:
    """Return the user's LocalAppData folder."""
    return os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")


def install_root() -> str:
    """Return the folder the bundle installs into."""
    return os.path.join(local_app_data(), *PROGRAMS)


def packaged_app() -> str | None:
    """Return the packaged app whose container this process runs in, or None outside one."""
    base = local_app_data()
    mark = os.path.join(base, MARK + uuid.uuid4().hex)
    open(mark, "x").close()  # noqa: SIM115 - an empty file, closed at once
    try:
        packages = os.path.join(base, "Packages")
        apps = sorted(os.listdir(packages)) if os.path.isdir(packages) else []
        copy = os.path.join("LocalCache", "Local", os.path.basename(mark))
        return next((app for app in apps if os.path.exists(os.path.join(packages, app, copy))), None)
    finally:
        os.remove(mark)


def refuse_packaged() -> None:
    """Raise PackagedAppError inside a packaged app's container, where what is written would stay in it."""
    app = packaged_app()
    if app:
        raise PackagedAppError(PACKAGED.format(app=app))


def explain(error: Exception) -> str:
    """Return an error as the user reads it, saying what may have blocked an access Windows denied."""
    if getattr(error, "winerror", None) == ACCESS_DENIED:
        return f"{error}. {DENIED}"
    return str(error)


def bundle_folder() -> str | None:
    """Return the bundle's folder when this runs from one, else None."""
    here = os.path.dirname(process.HERE)
    beside = os.path.normcase(os.path.dirname(sys.executable)) == os.path.normcase(here)
    return here if sys.platform == "win32" and beside else None


def version_of(folder: str) -> str:
    """Return the version of the package a bundle's folder holds."""
    with open(os.path.join(folder, "odoo_wrapper", "__init__.py"), encoding="utf-8") as f:
        found = VERSION.search(f.read())
    if not found:
        raise ValueError(f"{folder} no dice su versión")
    return found.group(1)


def staging(root: str) -> str:
    """Return a new temporary folder's path under root, for a bundle on its way in."""
    os.makedirs(root, exist_ok=True)
    return os.path.join(root, STAGING + uuid.uuid4().hex)


def settle(fill: Callable[[str], object], root: str) -> str:
    """Fill a new folder under root with a bundle and rename it to its version's, unless that is there; return it."""
    staged = staging(root)
    try:
        fill(staged)
        folder = os.path.join(root, version_of(staged))
        if os.path.isdir(folder):
            shutil.rmtree(staged)
        else:
            os.rename(staged, folder)
    except BaseException:
        shutil.rmtree(staged, ignore_errors=True)
        raise
    return folder


def copy_in(source: str, root: str) -> str:
    """Copy the bundle in source to its version's folder under root, and return that folder."""
    return settle(lambda staged: shutil.copytree(source, staged, ignore=shutil.ignore_patterns("__pycache__")), root)


def extract(archive: str, folder: str) -> None:
    """Unpack a zip into a folder."""
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(folder)


def unpack(archive: str, root: str) -> str:
    """Unpack a bundle's zip to its version's folder under root, and return that folder."""
    return settle(lambda staged: extract(archive, staged), root)


def write_launchers(root: str, folder: str) -> None:
    """Point the commands in root's bin folder at the bundle in folder."""
    commands = os.path.join(root, BIN)
    os.makedirs(commands, exist_ok=True)
    for name, module in LAUNCHERS.items():
        line = f'@"%~dp0..\\{os.path.basename(folder)}\\python.exe" -m {module} %* & call exit /b %%errorlevel%%\n'
        with open(os.path.join(commands, f"{name}.cmd"), "w", encoding="ascii", newline="\r\n") as f:
            f.write(line)


def add_to_path(folder: str) -> bool:
    """Add a folder to the user's PATH unless it is there, telling running programs; return whether it was added."""
    winreg = importlib.import_module("winreg")
    access = winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ENVIRONMENT, 0, access) as key:
        try:
            current, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            current, kind = "", winreg.REG_EXPAND_SZ
        entries = [entry for entry in current.split(";") if entry]
        if folder.casefold() in {entry.casefold() for entry in entries}:
            return False
        winreg.SetValueEx(key, "Path", 0, kind, ";".join([*entries, folder]))
    user32 = importlib.import_module("ctypes").windll.user32
    user32.SendMessageTimeoutW(
        HWND_BROADCAST, WM_SETTINGCHANGE, 0, ENVIRONMENT, SMTO_ABORTIFHUNG, BROADCAST_TIMEOUT_MS, None
    )
    return True


def prune(root: str, keep: Iterable[str]) -> None:
    """Remove the version folders under root but those named in keep, logging any that cannot go."""
    kept = {os.path.basename(folder) for folder in keep}
    for name in sorted(os.listdir(root)):
        if VERSION_FOLDER.match(name) and name not in kept:
            try:
                shutil.rmtree(os.path.join(root, name))
            except OSError as error:
                log.warning(f"No se pudo borrar la versión anterior {name}: {explain(error)}")


def install() -> int:
    """Install the bundle this runs from, its commands on the PATH, and turn the start at login on; return the code."""
    source = bundle_folder()
    if source is None:
        print("ERROR: esto instala el paquete de Windows, y solo desde él", file=sys.stderr)
        return 1
    root = install_root()
    try:
        refuse_packaged()
        folder = copy_in(source, root)
        write_launchers(root, folder)
        add_to_path(os.path.join(root, BIN))
    except (OSError, ValueError) as error:
        print(f"ERROR: no se pudo instalar: {explain(error)}", file=sys.stderr)
        return 1
    print(INSTALLED.format(folder=folder))
    autostart = [os.path.join(folder, "python.exe"), "-m", "odoo_wrapper.dashboard", "--autostart", "on"]
    return subprocess.run(autostart, check=False).returncode


def main() -> None:
    """Run the one command this module has, install."""
    if sys.argv[1:] != ["install"]:
        print(USAGE, file=sys.stderr)
        sys.exit(2)
    sys.exit(install())


if __name__ == "__main__":
    main()
