"""What only Windows needs: what its refusals tell the user.

- WinError 5, access denied, is how Windows answers both a packaged app's container, such as the Claude desktop
  app's, and security software that blocks a program: explain() says which may have done it and what to do,
  wherever an error reaches the user.
"""

from __future__ import annotations

ACCESS_DENIED = 5
DENIED = (
    "Windows ha denegado el acceso. Si lo has ejecutado desde dentro de otra app, como la app de escritorio de "
    "Claude, repítelo en una PowerShell abierta desde el menú Inicio; si ya era ahí, lo ha bloqueado un programa de "
    "seguridad del equipo, como un antivirus, cuyo aviso dice qué programa: pide a quien lo gestiona que lo permita."
)


def explain(error: Exception) -> str:
    """Return an error as the user reads it, saying what may have blocked an access Windows denied."""
    if getattr(error, "winerror", None) == ACCESS_DENIED:
        return f"{error}. {DENIED}"
    return str(error)
