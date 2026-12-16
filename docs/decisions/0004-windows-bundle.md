# Windows installs a bundle of python.org's Python, not the package through uv

- **Status:** accepted, decided on 2026-12-16 by the agent coordinating the work on the owner's direction (a
  self-contained Windows install); approved by the owner for publishing in 1.2.0.
- **Practice departed from:** one way to install and update on every system, and a release that is only a tag of
  the source (`release.md`, "Choose the distribution channel by cost and requirements, and record the decision").
- **Value not at stake:** safety. What runs is still the reviewed code of one release, downloaded from GitHub over
  HTTPS as uv's install from git is, and the interpreter is python.org's own, pinned by version and SHA-256 in
  `scripts/bundle.py`, whose `python.exe` and `pythonw.exe` bear the Python Software Foundation's signature, which
  GitHub's Windows runner checks before every release (`.github/workflows/windows.yml`). The zip itself is not
  signed; a release cannot change without the owner's GitHub account, as `main` cannot.

On Windows the install with uv depends on more than the machine may allow: security software may block an
interpreter without a signed publisher, such as the one uv brings (AGENTS.md, known limitations), uv must be able to
create the tool's environment, and `git+https` needs git, which Windows does not ship. python.org's embeddable Python
is signed by the Python Software Foundation and needs nothing installed first. So on Windows each release
carries a zip of that embeddable Python with the package beside it (`src/odoo_wrapper/windows.py` says how it
installs and updates), and the README's one command, `install.ps1`, installs it with nothing on the machine first.
The package needs nothing but the standard library (AGENTS.md, rule 1), which is what makes a bundle this small
possible.

macOS and Linux keep uv: none of these depends there on what the machine allows, and uv brings the user's Python up to date with no bundle to
rebuild for each system. The uv install keeps working on Windows too, for whoever prefers it.

The start at login stays the Run key under HKCU on every Windows install, never a scheduled task: security software may block
`schtasks.exe` itself, while a Run value is written with no program of its own and starts the signed `pythonw.exe`
at the next sign-in.
