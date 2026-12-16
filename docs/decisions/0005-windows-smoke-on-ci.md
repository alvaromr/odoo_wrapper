# The Windows bundle is built and tried on GitHub Actions

- **Status:** accepted, decided on 2026-12-16 with 0004, by the same agent on the owner's direction, and approved by the owner
  with it for publishing in 1.2.0. Amends 0002, which still holds for everything else.
- **Practice departed from:** the CI runs the whole gate on every push, on each operating system the tools support.
- **Value not at stake:** correctness of the code on Windows beyond its install, which the Python suite on the Mac
  covers with the system calls mocked, as it did before (0002).

The Windows bundle (0004) cannot run on a Mac: its interpreter is a Windows program, and what it does there
(the signature, the launchers, the PATH, the Run key, a dashboard started by it) is only real on Windows. So
`.github/workflows/windows.yml` builds it on GitHub's Windows runner at every push of `dev`, checks the
interpreters' signature, installs it with `install.ps1` as a user does, and checks the commands, the PATH, the start
at login and the dashboard answering. `scripts/release.py` waits for that run of the commit it releases, stops unless
it passed, and publishes the bundle that run built, so what users download is what was tried.

The gate stays on the Mac, before every commit, and is not run in that workflow: the suites mock every system
call, so they would prove on Windows what they prove on macOS, and running them there was never asked for.
