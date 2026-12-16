# AI Guidelines

> Single source of truth for agents working on this repo. `CLAUDE.md` is a symlink to this file; don't give it
> separate content.

## What this project is

Tooling to clock in/out of an Odoo ERP and to see your own weekly hours. Two entry points over
one Python package, plus the agent skills that drive the CLI.

```
bin/odoo             CLI: clocking, breaks, history and the warnings sheet; `odoo` with no arguments lists its commands
bin/odoo-dashboard   web dashboard on http://localhost:8931/
src/odoo_wrapper/
  client.py          Odoo client (web-session auth) and the connection config
  cli.py             the CLI commands and their output
  sheets.py          Google Sheets for `odoo notices`, as the Google account gws is signed in with
  dashboard.py       entry point: wires the pieces below and serves
  server.py          pages, JSON API, Odoo sessions as the login, same-site guard
  attendance.py      the personal page's payload read from Odoo (sessions, schedule, absences), and the punches sent
  attendance_rules.py  the rules of that payload, pure over plain rows: hours, schedule, absences, what a punch does
  cache.py           every page's payloads, kept per Odoo session
  team.py            the management view's payload read from Odoo: one week of everyone the session can read
  team_rules.py      the rules of that payload, pure: days, weeks, flags, months, what is left to fix
  corrections.py     the day dialog's writes: correcting and adding punches, approving change requests
  corrections_rules.py  what a correction body asks for and when it warns, pure
  discord.py         the day dialog's notice of a punch to fix, sent by private message from a Discord bot, and
                     the change request form its button opens, also from the personal page
  state.py           the shared state file (lunch stamp, durations, mute), per Odoo user
  lan.py             phone access: LAN address and name, self-signed certificate, QR
  process.py         log, self-restart on source or network changes, port check
  autostart.py       the login entry `--autostart` registers on each system
  updates.py         whether GitHub holds a newer release than this version, for the pages' banner, and
                     «Actualizar ahora»: installing it with uv, or the Windows bundle, and restarting into it
  windows.py         the Windows bundle (python.org's embeddable Python with the package, no uv): installing
                     it and its commands; and what Windows' refusals, a packaged app or an access denied, tell
                     the user
  qr.py              hand-written QR encoder
  static/            dashboard.html, team.html (the management view at /gestion), login.html, style.css
                     (design tokens) and each page's own .css, manifest.json and icon.svg (installable page),
                     and js/: the pages as ES modules, app.js, team.js and login.js the only ones each page loads:
                     the dashboard's (store, format, week, api, hero, punch, icons, settings, render, alarms, app), the
                     management view's (teamstate, teamfixes, teamcharts, teamdiscord, pan, team), the login page's
                     (login) and what the first two share (shared, tip, updates, dayedit: the day dialog); store.js and
                     teamstate.js hold each page's state. theme.js, the colour theme, is the one classic script,
                     loaded from every page's <head>. Served at /<name>.css and /js/<name>
tests/               unittest + Vitest tests, and report_coverage.py, the Python suite with its coverage
scripts/             check.py (the gate), fix.py, mutate.py, audit.py, smoke.py, bundle.py (builds the Windows
                     bundle) and release.py, and tools/, their Python tools locked; see below
install.ps1          the Windows install, run from GitHub's main by the README's one command
.github/workflows/   windows.yml: the Windows bundle built, installed and run on Windows on every push of dev
package.json         the gate's Node tools (Biome, TypeScript, Vitest) and StrykerJS, locked in pnpm-lock.yaml; never
                     the package's: it ships none. vitest.config.mjs runs the page's suite and its coverage
.githooks/           pre-commit: runs the gate before each commit, on what the commit holds; commit-msg: refuses a
                     subject longer than a log line shows
.ai/skills/          odoo-attendance (clocking) and odoo-notices (the warnings spreadsheet and the setup of a
                     machine for it); .claude/skills in the repo points there
.claude-plugin/      marketplace.json: publishes .ai/ as the Claude Code plugin `odoo`, its skills/ the
                     plugin's default skills folder
```

## Where the documentation lives

Don't duplicate — each fact has one home:

- **`bin/odoo` with no arguments** and **`bin/odoo-dashboard --help`** — everything about using each tool:
  commands, flags, files, what clocks for real.
- **The header of each module** — why it behaves as it does: `server.py` (sessions, same-site guard, API),
  `attendance.py` (what is read from Odoo), `attendance_rules.py` (the personal payload's rules), `cache.py` (how
  long a payload is kept),
  `team.py` (who the management view shows), `team_rules.py` (what each flag means),
  `corrections.py` (what the day dialog writes), `corrections_rules.py` (when it warns), `discord.py` (why a bot, and
  how the recipient is found), `state.py` (the shared state),
  `lan.py` (phone access and its certificate), `process.py` (log, self-restart, ports, how it is launched),
  `autostart.py` (the login entry on each system), `updates.py` (where the version lives, how it is compared, how
  often GitHub is asked, and how each kind of install is updated), `windows.py` (why a bundle on Windows, how it
  installs, and how a refusal is explained), `cli.py` (the commands),
  `sheets.py` (why gws, and how little is asked of it),
  each file in `static/js/` (shared state, reload policy, buttons, alarms…), `static/style.css` (palette and
  how breaks are drawn), `qr.py` (the encoder and how to verify it).
- **The skills** — only when an agent should reach for the CLI and what to confirm first; `odoo-notices` also
  carries `SETUP.md`, what a machine needs for `odoo notices` on each operating system.
- **`README.md`** — human quickstart only, the install included, and what the phone mode cannot do.
- **`docs/decisions/`** — each practice the repo departs from on purpose, why, and who approved it.
- **`SECURITY.md`** — where to report a vulnerability: privately, through GitHub.
- **`CONTRIBUTING.md`** — only a pointer to this file, where contributors look first.
- **`CHANGELOG.md`** — what each release changes for its users, in Spanish (Keep a Changelog).
- **This file** — how to work on the repo, and the Odoo API notes below.

Read the header of a module before touching it.

## Hard rules

1. **No third-party dependencies. Ever.** Python 3.9+ stdlib only, no venv, no `pip install` needed to run.
   `pyproject.toml` is what installers read, never a requirement to run from the repo. This
   is why `qr.py` is hand-written instead of pulling `segno`/`qrencode`. A dependency needs the user's explicit
   agreement, not an assumption that it is more convenient. Two have it: the `gws` CLI, an external program that
   only `odoo notices` runs, for the Google sign-in and nothing else (the header of `sheets.py` says why); and
   uv, the installer the README sends users to on macOS and Linux, which afterwards runs only when the
   dashboard's «Actualizar ahora» installs a new release (`updates.py`), and is never required to run from the
   repo. On Windows the release's bundle carries python.org's own embeddable Python instead, which is no
   dependency of the package but its interpreter (`windows.py`). That button also
   runs the `claude` CLI, when it is there and has the plugin, to update the skills; nothing needs it.
2. **Start the dashboard only through `bin/odoo-dashboard` or the login entry of the development install
   (below), and only if nothing listens on port 8931 yet.**
   Never kill and relaunch it (saving a `.py` restarts it by itself) and never patch `PORT`/`TLS_PORT` to dodge
   a busy port; the header of `process.py` says why and how to find the instance holding it.
3. **Secrets stay in `$HOME`.** Odoo config, the CLI session, TLS cert and key, the warnings spreadsheet's
   id with the rows written to it, and the Discord bot's token, all live in `~/.odoo_dashboard/`; the
   dashboard's own Odoo sessions live in the browsers, and the Google sign-in in gws's own config and the OS
   keyring. Neither the Odoo password nor the Google credentials are ever stored by anything here.
   Nothing of this ever enters the repo, not even gitignored: this repo can be pushed anywhere.
4. **Editing `.ai/skills/` changes the skill immediately, wherever it is symlinked from**, and for everyone
   with the plugin once pushed and updated. Renaming or moving `.ai/` or its `skills/` breaks `.claude/skills`,
   any `~/.claude/skills` link and the plugin's `source` in `.claude-plugin/marketplace.json` — fix them if
   you do, and run `claude plugin validate .` after touching either.
5. **Don't touch the user's real `~/.odoo_dashboard/`** to test something. Point `HOME` at a throwaway directory
   instead (see below).
6. Communicate with the user in Spanish. Code, comments and documentation in English; every string the user
   reads while using the tool — dashboard UI and CLI output alike — stays in Spanish.

## Code style

- Functional over imperative where it reads better; no inline comments — the code should not need them. Every
  public module, class, function and method of the package has a docstring saying what it does (Google
  convention, checked by Ruff); the why lives in each module's header (docstring or top comment block), nowhere
  else. Tests and launchers go without: a test says what it checks in its name. The exceptions are the
  comments that tell a tool to let one line be, each with its reason: `# pragma: no mutate - <reason>` of an
  equivalent mutant, `// Stryker disable next-line` in the JS (`scripts/mutate.py`'s header says how), `# noqa: <rule> -
  <reason>` and `biome-ignore <rule>: <reason>`. A rule switched off for a whole file or the whole project says
  why beside it, in `pyproject.toml` or `biome.jsonc`.
- Named constants at module top, `UPPER_SNAKE`, for what reads better or repeats. Module-level mutable state is
  prefixed `_`.
- Keep the rules pure. `attendance_rules.py`, `team_rules.py` and `corrections_rules.py` take plain rows and values
  and return the payload or the write: no Odoo client, file, network, process, thread or clock (`now` and `today`
  come in as arguments), which `tests/test_project.py` checks. `attendance.py`, `team.py` and `corrections.py` are
  the edge: they read the rows from Odoo, hand them to the rules and send what the rules decide. New logic about
  hours, flags or what a write holds goes in the rules; a query goes in the edge.
- No boolean parameter switches between two behaviours (a `fresh=True` that skips a cache): give each behaviour
  its own function (`fetch_personal` and `reload_personal`). A bool that is plain data about the input (`on_rest`) is fine.
- Keep `client.py` free of dashboard and CLI concerns: no printing, no HTTP serving. `cli.py` and the
  server modules import from it, never the other way round.

## Decisions

Before changing a practice, read `docs/decisions/`.

## Installing for development

The README installs a user's copy: the commands from GitHub's `main`, the skills as a plugin cached from it.
Neither follows the repo. On the machine where the repo is worked on, install from the working copy
instead, so that the commands on the PATH, the dashboard started at login and the skills all run what you
edit, and saving a `.py` restarts the dashboard as rule 2 expects:

```bash
uv tool install --force --editable <repo>          # odoo and odoo-dashboard run this copy's src/
odoo-dashboard --autostart on                       # the login entry follows: it names the interpreter
claude plugin marketplace remove odoo-wrapper       # only if the user's install is there
claude plugin install odoo --marketplace <repo>     # reads .ai/skills in place, no cached copy
```

The README's steps again, with `--force` on uv's, go back to a user's install. Two checks need more than
the editable install, before merging a change that could break them:

- **The package as built** (`pyproject.toml`, a new file the package ships): the gate builds it and runs its
  commands, but only their help. To use it, `uv build --out-dir <dir> <repo>` and then
  `uv tool install --force --reinstall <dir>/odoo_wrapper-*.whl` install this copy as a user gets it: uv builds the
  wheel from the sdist, as the gate does. Installed from the folder itself, setuptools builds in place through the
  git-ignored `build/`, and a file deleted from `src/` still ships. Without `--reinstall` uv reuses its cached build
  and the old code stays. Go back to the editable install afterwards.
- **The install from GitHub** (`pyproject.toml`, `.claude-plugin/`): push a branch and install from it with
  the README's commands, `git+…@<branch>` for uv and `…odoo_wrapper.git#<branch>` for the plugin.

## Releasing

Every push to `main` is a release, because users install `main` and the dashboards' update banner only
looks at releases (`updates.py`'s header says why): a push without one reaches nobody. In the commit that
goes to `main`, raise `__version__` in `src/odoo_wrapper/__init__.py`, the only place it is written
(semantic versioning: patch for fixes, minor for features, major for what breaks an install or a habit), and
rename `[Unreleased]` in `CHANGELOG.md` to that version and its date, leaving a new empty one above. Every change
a user notices adds its line under `[Unreleased]` in its own commit.
The work happens on `dev`, and one command ships it, from `dev`:

```bash
python3 scripts/release.py --dry-run   # the checks, and the commands it would run
python3 scripts/release.py             # pushes dev, installs it from GitHub, moves main to it, tags it vX.Y.Z, releases it
```

Each release also carries the Windows bundle, which the push of `dev` builds and tries on Windows on GitHub Actions
(`.github/workflows/windows.yml`); the script publishes that build, and only once that run has passed.

Its header lists what it checks before anything leaves the machine, and in what order it goes. A tag is never moved
or reused; a broken release is fixed by the next one. GitHub enforces it: a ruleset of the repo («Release tags are
immutable», in Settings › Rules) refuses to move or delete a `v*` tag, to anyone, the owner included.

## How to verify changes

Start with the gate, one command that needs uv, pnpm and Node at the versions it pins (`TOOLCHAIN` in
`scripts/check.py`). It installs uv's own Python of every version it runs, at the latest patch, where uv keeps them;
in the repo, only its tools, in folders git ignores (`.tools/`, `node_modules/`), and the repo's own hooks
(`.githooks/`, set in git's `core.hooksPath` the first time it runs):

```bash
python3 scripts/check.py                 # Ruff, mypy, Biome, TypeScript, both suites, both coverages, the built package; its header lists each step
python3 scripts/fix.py                   # formats and applies the tools' safe fixes, then runs the gate
```

Every tool the checks use is pinned to one exact version, and locked with everything it pulls in: the Python ones
in `scripts/tools/*.in`, compiled with hashes into the `.txt` beside each, and the Node ones in `package.json`, locked
in `pnpm-lock.yaml`. None of them reaches the users, whose install needs only uv and Python, or nothing at all on
Windows, where the bundle carries python.org's embeddable Python, pinned with its hash in `scripts/bundle.py` and
moved as any pin. setuptools, pinned in
`pyproject.toml`, does: it builds the package on the user's machine, with the user's Python, so it moves only as
far as its last release that runs on the oldest Python the package supports. The pins move forward rather than
freeze: when one is behind its latest stable release (the latest LTS for Node), move it in its own commit, once
the release is as old as its lock waits for (`--exclude-newer` in the command at the top of each `.txt`,
`minimumReleaseAge` in `pnpm-workspace.yaml`): read the changelog from the pinned version to the new one, note
what changes here, ask the owner before a major jump, change the pin, lock it again (the command at the top of
each `.txt`, run in `scripts/tools/`, or `pnpm install`), and run the gate. Locking again also moves what the
tools pull in, so do it now and then even with no pin to move. Every lock is also checked against the known
vulnerabilities, now and then and by `scripts/release.py` before it ships; its header says why and how:

```bash
python3 scripts/audit.py                 # pnpm audit over pnpm-lock.yaml, pip-audit over each scripts/tools/*.txt
```

The Python suite includes the project's guards (`tests/test_project.py`): the dependency rule of Code style, no
secret anywhere under the repo, a size cap for source files and every module named in the map above. Neither
suite reaches the network or the real clock: `tests/harness.py` and `tests/page.mjs` make every connection fail,
so a call left unmocked fails its test, and run every test at one fixed instant and time zone, so a result never
depends on the day the suite runs.

Its steps run alone too, while working on one side: `python3 -m unittest discover -s tests` (the Python
suite), `python3 tests/report_coverage.py` (with every line and branch; branches need Python ≥ 3.14) and
`pnpm exec vitest run` (the page's logic, each suite on the harness in `tests/page.mjs`; `--coverage` for its
coverage, `vitest.config.mjs` says why Vite's module runner is off). `ruff format` lays out every Python file, tests included,
at the line length `pyproject.toml` sets, and Biome the page's JS and CSS and the JS tests (`biome.jsonc`), which it
also lints; run them rather than wrapping by hand. Types are strict on both sides: mypy `--strict` over the
package, every function annotated, each module starting with `from __future__ import annotations` (Ruff adds
it) so they read as on 3.10+ while the package runs on 3.9; and TypeScript over the page's JS, typed in JSDoc
(`tsconfig.json`), where an element the page always holds is reached with `byId` (`shared.js`).

Mutation testing is optional, outside the gate and the hooks: run `python3 scripts/mutate.py` (`js` for the page's)
by hand when you want to find missing tests; its header says how.

Keep both at 100 % of lines and branches, and the JS at 100 % of functions too: a new branch in the code comes
with the test that runs it, and each report names what is missing. A branch no input can take is removed from
the code, not excused. Extend the DOM stand-in in `tests/page.mjs` when a new DOM call breaks it. What the
tests cannot see is layout, sound and real browsers, so the page is still checked by hand; run the checks your
change touches:

```bash
# Exposed mode end to end, without touching the real config, sessions or cert
mkdir -p /tmp/fakehome
HOME=/tmp/fakehome python3 bin/odoo-dashboard

# Auth and anti-CSRF/rebinding matrix against the running dashboard, over its real sockets (its header lists it)
python3 scripts/smoke.py
```

Never test `/api/attendance` with a real action — it would clock the user in or out for real. Use
`{"action":"bogus"}`, which is rejected with 400 before Odoo is contacted.

Never run `odoo notices` to try something either: it appends to whatever spreadsheet is saved, for real, and
remembers it did. What it writes is tested against the stand-ins in `tests/`; by hand, only with a copy of the
spreadsheet saved (`odoo sheet <URL>`).

Never run `odoo-dashboard --autostart on` to try it: it registers a real login entry for the user and starts
a dashboard through the system, whatever `HOME` says. What it writes is tested with the system calls mocked;
by hand, generate the entry in a throwaway `HOME` with them mocked and lint it (`plutil -lint` on macOS).

Never press «Actualizar ahora», nor POST `/api/update`, on a user's install to try it: it replaces their
install and restarts their dashboard for real (the development install refuses it). It is tested with uv,
the restart and the system calls mocked; by hand, run the uv command it builds (`updates.install`) with
`UV_TOOL_DIR` and `UV_TOOL_BIN_DIR` in the scratchpad and start the result with `--help`.

The Windows bundle cannot run on a Mac. `python3 scripts/bundle.py` builds it, and the push of `dev` tries it on
Windows (`.github/workflows/windows.yml`, its header lists what); read that run before releasing a change to
`windows.py`, `install.ps1` or `scripts/bundle.py`. On a real Windows machine, install it with the README's command,
which writes the login entry and the PATH for real.

To verify `qr.py`, decode its output rather than diffing the matrix against a reference library (its header
says why, and names the `swift`/Vision recipe).

## Odoo API notes

What `client.py` relies on, and why it looks the way it does. Verified against an Odoo 18 Enterprise (`18.0+e`).

- **Web session, not API key.** `login` posts user and password to `/web/session/authenticate` once and keeps
  the `session_id` cookie it returns; every later call sends that cookie and nothing else. A dead session comes
  back as JSON-RPC error code 100 (`SessionExpiredException`), raised as `SessionExpired` so callers can ask for
  a new login; wrong credentials come back as `odoo.exceptions.AccessDenied` (`AccessDenied`). The cookie Odoo
  issues expires 7 days ahead and is renewed on use, so a session idle for about a week is gone.
- **Two-factor (`auth_totp`) is a second step on the same session.** With it enabled, `/web/session/authenticate`
  answers `{"uid": null}` and leaves a half-open session (`pre_uid`) behind the cookie. `/web/login/totp` is the
  only way to finish it: an HTML form, so a GET for its `csrf_token` and a POST with `totp_token`; with
  `remember` Odoo also returns a `td_id` cookie that lets the GET alone finish the session for 90 days. Success
  is a 303 that rotates `session_id`; the re-rendered form is a wrong code. `client.py`'s header has the details.
- **Clocking goes through `/hr_attendance/systray_check_in_out`**, the same endpoint as the clock-in button in
  Odoo 18. It runs with `sudo`, which is why it works with plain employee permissions.
- **`hr_attendance_reason` (OCA + AvanzOSC extensions) is installed, but optional**: the systray endpoint
  accepts an `attendance_reason_id`, and sign-in reasons are "Normal" and "Descanso" (`is_rest: true`),
  resolved by flags — never hardcode ids. A break is its own attendance session checked in with the Descanso
  reason, and its `worked_hours` count like any other session. Without the module (or its access) both tools
  punch plainly and offer no breaks: the dashboard hides the buttons, the CLI's `break` says so and does not
  punch; `client.py`'s header says how.
- Status and history are `search_read` on `hr.attendance`, read-only. Odoo stores times in UTC; the tools print
  them in the local timezone.
- The management view, the CLI's `notices` (the same payload) and the per-day targets also read, never write:
  `hr.contract` (the calendar in force each day), `hr.employee` (name, calendar, user, and the Discord user id
  in a field added with Studio, found by its label «Discord»; archived employees are
  left out, their `departure_date` is only readable by HR officers) and `approval.request` (attendance change
  requests, found by category name).
  Which employees a session sees is left to Odoo's record rules; `attendance.py` and `team.py` headers have the
  details.
- **The Discord notice's button, and the personal page's «Solicitar cambio», open a window action created by
  hand** (`ir.actions.act_window` with path `modificacion-fichaje`, an administrator's job, like the «Discord»
  field): a form on `approval.request` whose
  context copies what the category's own «Nueva solicitud» button sets and reads `desde`, `hasta` and `motivo`
  from the URL as `params`. Odoo's URL carries no default values otherwise; `discord.py`'s header says how it
  works, why it may break with an upgrade of Odoo, and what the button falls back to. Nothing creates the
  request: the employee sends it, as the law requires.
- The day dialog (`corrections.py`) is the only other writer: it `write`s, `create`s or `unlink`s `hr.attendance`
  (check_in, check_out, and attendance_reason_ids when the reason is changed) and calls
  `approval.request.action_approve` as the session's user, all only if Odoo's rights allow them. None can be
  tested reversibly against a real Odoo: an attendance keeps a tracking message for every change, even one
  undone, a deleted one is gone for good, and approving notifies the employee. Test them against the scripted
  client only.

## Known limitations, already investigated

Don't re-investigate these from scratch:

- **The phone mode's limits, which README.md § Phone mode lists for users.** Why each holds:
  - The name: with Private DNS active every lookup goes to the external resolver, which cannot know an mDNS name;
    the Mac advertises the record correctly, verified with `dns-sd`.
  - The app: Chromium only installs a PWA from a secure origin without certificate errors, and a page opened past
    the certificate warning does not qualify; full screen there would need a CA trusted by the phone. The manifest
    and metadata still serve Safari, which does not check this.
  - Sleep: waking on network access only works for advertised Bonjour services, and the dashboard advertises none.
  - Client isolation blocks phone→laptop whatever the URL; on an ordinary home or office network the whole path
    works: pairing QR, a certificate per network, and data.
- **Tailscale and any external service are out of scope.** The dashboard stays LAN-only; don't propose them.
  Reaching the dashboard is meant: the services it calls out to besides Odoo are Discord's API, to send the day
  dialog's notices from a bot (`discord.py`), and GitHub's, to ask whether a newer version is out
  (`updates.py`), both of which the user asked for.
- **An Odoo API key cannot replace the password.** Verified against Odoo 18: the external RPC API (`/jsonrpc`,
  the only place Odoo accepts API keys) authenticates and reads fine, but it cannot punch — a regular employee has
  no `create`/`write` on `hr.attendance`, and `hr.employee` exposes no public clock method in 18
  (`attendance_manual` and `attendance_action_change` no longer exist). The only clock path is the systray
  controller, which needs a web session, and `/web/session/authenticate` rejects API keys.
- **Linux is supported by reading, not by running, and Windows only partly by running.** On Windows the install
  with uv from GitHub, `odoo` with no arguments, `odoo-dashboard --help`, `odoo status` without a session (it asks
  for the login) and `--autostart on` (the Run key, and the dashboard answering on 8931) have run with no fault in
  the code, and the bundle's install runs on GitHub's Windows runner (`.github/workflows/windows.yml`). Login,
  two-factor, punching, breaks, the phone mode with openssl, `odoo notices` and the management view have not run
  there yet. The first run on Linux is the test.
- **Security software on Windows may block a program for its publisher or for what it does**: an interpreter
  without a signed publisher, such as the one uv brings, and `schtasks.exe` itself, which creates scheduled tasks.
  Hence the Windows bundle, whose `python.exe` and `pythonw.exe` are python.org's, signed by the Python Software
  Foundation, and the Run key, never a scheduled task (`docs/decisions/0004-windows-bundle.md`). What such software
  still blocks is up to whoever manages it; the tools only say what may have blocked an access (`windows.py`).
- **Run inside a packaged (MSIX) app on Windows, such as the Claude desktop app, nothing exists outside that
  app**, as README.md § Getting started tells users: Windows keeps what it writes under AppData and in the Run key
  in the app's own copy, and answers some writes with access denied, uv's install of Python among them.
  Installing, `--autostart` and «Actualizar ahora» refuse there and say why (`windows.py`). Not a fault of the code.
