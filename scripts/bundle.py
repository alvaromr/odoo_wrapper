#!/usr/bin/env python3
"""Build the Windows bundle each release carries (the header of src/odoo_wrapper/windows.py says what it is and why).

`python3 scripts/bundle.py` writes dist/odoo_wrapper-windows-x64.zip: python.org's embeddable Python for x64, its
version EMBED_VERSION and its SHA-256 EMBED_SHA256, both copied from python.org's API (`/api/v2/downloads/
release_file/`), with the package's files beside it. The embeddable is downloaded once into .tools/cache, which git
ignores, and refused unless its SHA-256 is the pinned one. The package's files are the ones git tracks, so no cache
or stray file ships, and every entry is written in a fixed order with a fixed time, so one commit always gives the
same bytes. Its Python is the newest minor the gate runs the suite on (COVERAGE_PYTHON), which is checked here, at
its latest patch once the 7 days the locks wait have passed: move it as any pin (AGENTS.md § How to verify changes).

Nothing runs it on a Mac but by hand: .github/workflows/windows.yml builds it on Windows, checks the interpreters'
signature, installs it with install.ps1 and runs it, and scripts/release.py publishes that very build.
"""

import hashlib
import os
import subprocess
import sys
import urllib.request
import zipfile

from check import COVERAGE_PYTHON, ROOT

sys.path.insert(0, os.path.join(ROOT, "src"))
from odoo_wrapper.windows import ASSET  # noqa: E402 - found only once src is on the path

EMBED_VERSION = "3.14.11"
EMBED_SHA256 = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
EMBED = f"python-{EMBED_VERSION}-embed-amd64.zip"
EMBED_URL = f"https://www.python.org/ftp/python/{EMBED_VERSION}/{EMBED}"
CACHE = os.path.join(ROOT, ".tools", "cache")
OUTPUT = os.path.join(ROOT, "dist", ASSET)
PACKAGE = "src/odoo_wrapper"
FIXED_TIME = (1980, 1, 1, 0, 0, 0)


def embeddable():
    path = os.path.join(CACHE, EMBED)
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        with urllib.request.urlopen(EMBED_URL, timeout=60) as response, open(path + ".part", "wb") as f:
            f.write(response.read())
        os.replace(path + ".part", path)
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    if digest != EMBED_SHA256:
        os.remove(path)
        sys.exit(f"{EMBED} has SHA-256 {digest}, not the pinned {EMBED_SHA256}")
    return path


def package_files():
    listed = subprocess.run(["git", "ls-files", "--", PACKAGE], cwd=ROOT, check=True, capture_output=True, text=True)
    return sorted(listed.stdout.split())


def add(bundle, name, data):
    entry = zipfile.ZipInfo(name, FIXED_TIME)
    entry.compress_type = zipfile.ZIP_DEFLATED
    entry.external_attr = 0o644 << 16
    bundle.writestr(entry, data)


def main():
    if not EMBED_VERSION.startswith(COVERAGE_PYTHON + "."):
        sys.exit(f"EMBED_VERSION {EMBED_VERSION} is not on {COVERAGE_PYTHON}, the newest Python the gate tests")
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with zipfile.ZipFile(embeddable()) as python, zipfile.ZipFile(OUTPUT + ".part", "w") as bundle:
        for name in python.namelist():
            add(bundle, name, python.read(name))
        for path in package_files():
            with open(os.path.join(ROOT, path), "rb") as f:
                add(bundle, os.path.relpath(path, "src").replace(os.sep, "/"), f.read())
    os.replace(OUTPUT + ".part", OUTPUT)
    print(os.path.relpath(OUTPUT, ROOT))


if __name__ == "__main__":
    main()
