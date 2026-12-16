#!/usr/bin/env python3
"""Local attendance dashboard: weekly hours, clock in/out and Odoo absences. This is the entry point.

Run `bin/odoo-dashboard --help` for usage. main() only wires the pieces together; each one explains
itself at its top:

  server.py      pages, JSON API, Odoo sessions as the login, same-site guard
  attendance.py  the personal payload read from Odoo (sessions, schedule, absences), its rules attendance_rules.py's
  cache.py       the payloads kept per Odoo session
  state.py       the shared state file (lunch stamp, durations, mute), per Odoo user
  lan.py         phone access: LAN address and name, self-signed certificate, QR
  process.py     log, self-restart on source or network changes, port check
  autostart.py   what --autostart registers so the dashboard starts at login, on each system
  updates.py     whether GitHub holds a newer release, and installing it, asked for by the pages through server.py
  windows.py     the Windows bundle, and what an error from Windows tells the user
  cli.py         the CLI, whose Odoo session is kept alive from here

The page is documented at the top of each file in static/js/ and of static/style.css, the QR
encoder in qr.py,
and what the Odoo side offers in AGENTS.md § Odoo API notes.
"""

from __future__ import annotations

import errno
import logging
import os
import ssl
import subprocess
import sys
import threading
import webbrowser
from http.server import ThreadingHTTPServer
from typing import NoReturn

from odoo_wrapper import __version__, autostart, cli, lan, process, server, windows
from odoo_wrapper.client import STATE_DIR, read_config

USAGE = f"""Uso: odoo-dashboard [--host <ip>] [--open]
       odoo-dashboard --autostart on|off

Sirve el dashboard de horas en http://localhost:{server.PORT}/ y se queda en marcha hasta Ctrl+C.
La primera vez pide iniciar sesión en Odoo (URL, base de datos, usuario y contraseña);
solo se conserva la sesión, en el navegador, nunca la contraseña.

Además escucha en https://<ip de este ordenador en la red local>:{lan.TLS_PORT}/ para el móvil. Crea el
certificado con el comando openssl; sin él avisa y se queda solo en este ordenador. La primera vez el
móvil pedirá aceptar el certificado. El móvil entra emparejándolo desde este ordenador: «Emparejar
móvil» en el panel muestra un QR de un solo uso que caduca a los {server.PAIR_TTL // 60} min y comparte la sesión del
navegador. En la red no hay login con contraseña.

Opciones:
  --host <ip>   Dirección en la que escucha para el móvil, en vez de la de este ordenador en la red local.
                Con 0.0.0.0 escucha en todas sus redes, también en una VPN. Con 127.0.0.1 no escucha
                en la red: solo este ordenador, sin móvil.
  --open        Abre el navegador al arrancar.
  --autostart on|off
                Con on, el dashboard arranca solo cada vez que inicias sesión, con las opciones por
                defecto, y se lanza ya; si ya estaba en marcha así, se reinicia con lo instalado
                ahora (en Windows, desde el próximo inicio de sesión). Con off deja de arrancar solo,
                pero el que esté en marcha sigue. Lo registra en el sistema para tu usuario: en macOS un LaunchAgent
                (~/Library/LaunchAgents/{autostart.LABEL}.plist), en Linux un servicio de
                systemd --user ({autostart.UNIT}) y en Windows la clave Run de tu usuario.

Si tu usuario de Odoo puede ver fichajes de otras personas, el panel enlaza «Gestión»
(http://localhost:{server.PORT}/gestion): semana, mes o año de cada persona que Odoo te deja ver,
con sus incidencias, y desde cada nombre su propio panel, solo de lectura. El diálogo de cada día
corrige, añade o elimina sus fichajes (eliminar no se puede deshacer) y aprueba sus solicitudes de
cambio en Odoo; nada más escribe en Odoo salvo fichar. En un día con un fichaje incorrecto prepara
además el aviso para quien lo hizo: copiarlo, o enviárselo por privado con el bot de Discord si este equipo
tiene su token (botón «Discord» de Gestión, u odoo discord) y las fichas de Odoo de los dos, quien
lo envía y quien lo recibe, su ID de Discord. El botón del mensaje abre la solicitud de cambio de fichaje
ya rellena para que la revise y la envíe él. Cada uno abre esa misma solicitud desde cada fichaje
por corregir de su panel, con «Solicitar cambio» (junto a «Corregir» si además puede corregirlos), y
una vacía con «Nueva solicitud».

El panel busca en GitHub cada pocas horas si hay una versión publicada más nueva que la suya y, si la
hay, lo avisa con sus novedades. En este ordenador «Actualizar ahora» la instala con uv desde GitHub,
como la instalación del README aunque la tuya se hiciera de otra forma (la del instalador de Windows, con
el paquete de esa versión y sin uv), actualiza también las skills
si Claude Code las tiene (y si falla, lo dice con el comando para reintentarlo), y reinicia el panel en
ella, llevándose el arranque al iniciar sesión si lo tenías; la instalación de desarrollo (editable) se
actualiza con git, y sin uv se dan los comandos. «Ajustes» lo comprueba en el momento y cambia el tema
(sistema, claro u oscuro) de ese navegador.

Al guardar cambios en el código se reinicia solo; no hace falta pararlo. Si el puerto {server.PORT}
está ocupado es que ya hay otro dashboard: recarga esa página en vez de arrancar otro.

Ficheros, en {STATE_DIR}:
  config.json    URL, base de datos y usuario
  state.json     comida, descansos y silencio del día de cada usuario, compartidos entre sus dispositivos
  cert-<red>.pem, key-<red>.pem   un certificado por red (nombre e IP); al volver a una red conocida se reutiliza
  dashboard.log  salida del servidor cuando no hay terminal; al pasar de 1 MB se aparta como .1
  discord_token  token del bot de Discord que envía los avisos; bórralo para dejar de enviarlos"""

AUTOSTART_DONE = {
    "on": "El dashboard arrancará solo cada vez que inicies sesión, y ya se ha lanzado: "
    f"http://localhost:{server.PORT}/\nSi ya había otro en marcha lanzado a mano, sigue ese.",
    "off": "El dashboard ya no arrancará al iniciar sesión; el que esté en marcha sigue hasta que lo pares o "
    "cierres sesión.",
}
ALL_INTERFACES = "0.0.0.0"  # noqa: S104 - what --host 0.0.0.0 asks for, its port probed on loopback
log = logging.getLogger(__name__)


def option(name: str) -> str | None:
    """Return the value that follows a flag on the command line, or None."""
    index = sys.argv.index(name) + 1
    return sys.argv[index] if index < len(sys.argv) else None


def refuse_a_second_dashboard() -> NoReturn:
    """Say that a dashboard already listens on the port, and exit."""
    log.error(
        f"Ya hay un dashboard escuchando en http://localhost:{server.PORT}/. Recarga esa página; "
        "para aplicar cambios de código basta con guardarlos (se reinicia solo)."
    )
    sys.exit(1)


def listen_on_loopback() -> ThreadingHTTPServer:
    """Listen on localhost, or say that a dashboard started since the port check already does, and exit."""
    try:
        return ThreadingHTTPServer(("127.0.0.1", server.PORT), server.Handler)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        refuse_a_second_dashboard()


def switch_autostart(choice: str | None) -> NoReturn:
    """Turn the login entry on or off, say so and exit."""
    if choice not in AUTOSTART_DONE:
        print("ERROR: --autostart necesita on u off", file=sys.stderr)
        sys.exit(1)
    try:
        (autostart.turn_on if choice == "on" else autostart.turn_off)()
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"ERROR: no se pudo cambiar el arranque al iniciar sesión: {windows.explain(error)}", file=sys.stderr)
        sys.exit(1)
    print(AUTOSTART_DONE[choice])
    sys.exit(0)


def follow_update() -> None:
    """Log the update just installed and move the login entry to this install."""
    log.info(f"Actualizado a la versión {__version__}, en {sys.executable}")
    try:
        autostart.follow()
    except (OSError, subprocess.CalledProcessError) as error:
        log.warning(
            f"No se pudo mover el arranque al iniciar sesión a esta instalación: {windows.explain(error)}. "
            "Ejecuta odoo-dashboard --autostart on"
        )


def main() -> None:
    """Serve the dashboard on localhost and, with a certificate, on the LAN, until stopped."""
    if any(arg in ("-h", "--help") for arg in sys.argv[1:]):
        print(USAGE)
        sys.exit(0)
    if "--autostart" in sys.argv:
        switch_autostart(option("--autostart"))
    restarted = bool(os.environ.pop(process.RESTART_ENV, None))
    if restarted:
        process.close_inherited()
    process.own_the_output()
    if os.environ.pop(process.UPDATED_ENV, None):
        follow_update()
    host = None
    if "--host" in sys.argv:
        host = option("--host")
        if host is None:
            log.error("--host necesita una dirección (127.0.0.1 para no salir de este ordenador)")
            sys.exit(1)
    address = lan.expose(host)
    grace = process.RESTART_GRACE if restarted else 0
    if process.port_taken(server.PORT, grace):
        refuse_a_second_dashboard()
    probe_host = "127.0.0.1" if address == ALL_INTERFACES else address
    if address and process.port_taken(lan.TLS_PORT, grace, probe_host):
        log.error(f"El puerto {lan.TLS_PORT} ya está ocupado por otro proceso")
        sys.exit(1)
    http = listen_on_loopback()
    url = f"http://localhost:{server.PORT}/"
    log.info(f"Dashboard en {url} (Ctrl+C para parar)")
    if not read_config():
        log.info(f"Sin configurar: abre {url} e inicia sesión en Odoo")
    chain = lan.ensure_cert() if address else None
    if chain:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(*chain)
        tls = ThreadingHTTPServer((address, lan.TLS_PORT), server.Handler)
        tls.socket = context.wrap_socket(tls.socket, server_side=True)
        threading.Thread(target=tls.serve_forever, daemon=True).start()
        log.info(
            f"Móvil: escucha en https://{lan.bonjour_name()}:{lan.TLS_PORT}/ y https://{lan.lan_ip()}:{lan.TLS_PORT}/"
        )
        log.info(f"Para entrar desde él, pulsa «Emparejar móvil» en {url}")
    elif address:
        log.warning("Sin certificado no se escucha en la red: el dashboard queda solo en este ordenador")
    threading.Thread(target=process.watch_sources, args=(lan.net_identity,), daemon=True).start()
    threading.Thread(target=cli.keep_alive, daemon=True).start()
    if "--open" in sys.argv:
        threading.Timer(0.4, webbrowser.open, [url]).start()
    http.serve_forever()


if __name__ == "__main__":
    main()
