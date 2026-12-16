# Changelog

Los cambios que nota quien usa las herramientas, por versión. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones, [Semantic Versioning](https://semver.org/lang/es/).

## [Unreleased]

## [1.2.0] - 2026-12-16

### Añadido

- Instalación en Windows con un solo comando de PowerShell, sin Python, uv ni git: instala la última versión con el
  Python oficial de python.org, firmado, pone `odoo` y `odoo-dashboard` en el PATH y arranca el panel al iniciar
  sesión. «Actualizar ahora» la actualiza sin uv.

### Cambiado

- El aviso del día empieza por «¡Hola!» y acaba con «¡Gracias!», y se puede preparar en cualquier día: en uno sin
  errores trae una plantilla para escribir el motivo.

### Corregido

- En Windows, instalar, `odoo-dashboard --autostart` y «Actualizar ahora» ya no escriben dentro de una app
  empaquetada, como la app de escritorio de Claude, donde nada de ello existiría fuera de la app: se niegan y dicen
  que se repita en una PowerShell abierta desde el menú Inicio.
- Cuando Windows deniega un acceso, el error dice qué puede haberlo bloqueado (otra app desde la que se ejecutó, como
  la app de escritorio de Claude, o un programa de seguridad, como un antivirus) y qué hacer.
- En «Gestión», el navegador ya no rellena «Buscar persona» con el correo con el que se entró, que dejaba la tabla
  vacía hasta borrarlo a mano.
- En macOS, la página del panel ya no se queda en «Cargando datos de Odoo…» para siempre después de que el panel se
  reinicie solo: el reinicio podía dejar abierta una conexión del navegador que ya nadie atendía.
- Dos paneles arrancados a la vez ya no acaban con un error ininteligible en el registro: el segundo dice que ya hay
  un panel en marcha, como cuando se arranca después.
- En Windows, `odoo-dashboard --autostart on` ya no falla con «El sistema no puede encontrar el archivo
  especificado» en una cuenta cuyo registro no tiene aún la clave de los programas que arrancan al iniciar sesión:
  la crea.

## [1.1.2] - 2026-12-14

### Corregido

- El panel ya no vuelve a pedir el inicio de sesión tras entrar bien cuando otra web de `localhost` ha dejado en el
  navegador una cookie con un formato inesperado.

## [1.1.1] - 2026-11-04

### Corregido

- Los errores de `odoo-dashboard --autostart` salen por la salida de errores, como los del CLI.

## [1.1.0] - 2026-11-03

### Añadido

- Aviso de versión nueva en las páginas del panel, con enlace a sus «Novedades».
- «Actualizar ahora» en el aviso: instala la versión nueva con uv, reinicia el panel en ella y actualiza las skills
  de Claude Code si el plugin está instalado. En Windows aún no se ha probado.
- «Ajustes» → «Tema»: sistema, claro u oscuro, guardado en cada navegador.
- «Ajustes» → «Actualizaciones»: comprobar ahora si hay versión nueva.
- «Solicitar cambio» junto a «Corregir» en los fichajes propios por corregir.
- «Nueva solicitud» en la página personal para todos, también para quien puede corregir.
- `SECURITY.md`: cómo avisar de una vulnerabilidad en privado, a través de GitHub.

### Cambiado

- Más contraste en el tema claro: fondo gris bajo tarjetas blancas, bordes y campos más oscuros, texto secundario y
  avisos más legibles.
- El modo móvil escucha solo en la IP de la red local, no en todas las interfaces: una VPN ya no lo expone.
  `--host 0.0.0.0` sigue escuchando en todas.
- El log del panel lleva un nivel en cada línea: INFO, WARNING o ERROR.
- El log anota una vez lo que Odoo no sirve y con qué sigue el panel: contratos, solicitudes de cambio, el campo
  «Discord», los permisos para corregir y los motivos de fichaje. También por qué una configuración dañada cuenta
  como sin configurar.
- `odoo notices` avisa cuando no puede leer su registro de filas ya escritas: las filas borradas a mano vuelven.
- Las páginas no ejecutan scripts ni estilos escritos dentro del HTML (Content-Security-Policy).

### Corregido

- La vista de gestión abierta con un enlace sin periodo mostraba «‹ undefined ›» y ninguna gráfica; ahora abre el
  periodo actual.
- Si falla la vigilancia de cambios, el panel lo anota en el log y se reinicia, en vez de quedarse mostrando un error.

## [1.0.0] - 2026-10-29

Primera versión publicada: CLI de fichaje, panel de horas, vista de gestión, avisos por Discord y hoja de avisos.

[Unreleased]: https://github.com/alvaromr/odoo_wrapper/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/alvaromr/odoo_wrapper/compare/v1.1.2...v1.2.0
[1.1.2]: https://github.com/alvaromr/odoo_wrapper/compare/v1.1.1...v1.1.2
[1.1.1]: https://github.com/alvaromr/odoo_wrapper/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/alvaromr/odoo_wrapper/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/alvaromr/odoo_wrapper/releases/tag/v1.0.0
