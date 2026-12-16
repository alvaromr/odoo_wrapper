r"""What only Windows needs: what its refusals tell the user, and not writing where nothing would see it.

- A program started from a packaged (MSIX) app, such as Claude's desktop app, runs in the app's container: Windows
  keeps what it writes under AppData, and in the Run key, in the app's private copy, so nothing outside the app
  sees it. packaged_app() finds out by writing a mark into LocalAppData and looking for it in each app's copy,
  Packages\<app>\LocalCache\Local, which is where Windows redirects that write. `--autostart` and «Actualizar
  ahora» refuse there and say to repeat it from a PowerShell opened from the Start menu.
- WinError 5, access denied, is how Windows answers both that container and security software that blocks a
  program: explain() says which may have done it and what to do, wherever an error reaches the user.
"""

from __future__ import annotations

import os
import uuid

MARK = ".odoo_wrapper-"
ACCESS_DENIED = 5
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


class PackagedAppError(OSError):
    """Raised instead of writing where a packaged app's container would keep it to itself."""


def local_app_data() -> str:
    """Return the user's LocalAppData folder."""
    return os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")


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
