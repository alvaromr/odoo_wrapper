# Installs odoo_wrapper on Windows from the latest release's bundle, with no uv, git or Python needed first:
#   irm https://raw.githubusercontent.com/alvaromr/odoo_wrapper/main/install.ps1 | iex
# in a PowerShell opened from the Start menu (README.md, Getting started). main is always the latest release
# (AGENTS.md § Releasing), and raw.githubusercontent.com serves it as UTF-8, which irm needs to read its accents; a
# release asset comes with no charset. It downloads the bundle into the temp folder, unpacks it there and hands over
# to its own Python, `python -m odoo_wrapper.windows install`, which does the rest and whose header says how; then it
# removes what it unpacked. ODOO_WRAPPER_BUNDLE names a local zip to install instead, which is how
# .github/workflows/windows.yml tests a build before it is released. iex runs it in the caller's session, so it runs
# in a script block of its own, to leave none of its settings there, and fails with throw, never exit, which would
# close the window.
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    if (-not [Environment]::Is64BitProcess) {
        throw 'Esta PowerShell es de 32 bits. Abre la de 64 bits, C:\Windows\Sysnative\WindowsPowerShell\v1.0\powershell.exe, y repítelo ahí.'
    }
    $work = Join-Path ([IO.Path]::GetTempPath()) "odoo_wrapper-$([guid]::NewGuid().ToString('N'))"
    $zip = "$work.zip"
    try {
        if ($env:ODOO_WRAPPER_BUNDLE) {
            Copy-Item -LiteralPath $env:ODOO_WRAPPER_BUNDLE -Destination $zip
        } else {
            Invoke-WebRequest -UseBasicParsing -OutFile $zip `
                -Uri 'https://github.com/alvaromr/odoo_wrapper/releases/latest/download/odoo_wrapper-windows-x64.zip'
        }
        Expand-Archive -LiteralPath $zip -DestinationPath $work
        & (Join-Path $work 'python.exe') -m odoo_wrapper.windows install
        if ($LASTEXITCODE -ne 0) { throw "La instalación no ha terminado (código $LASTEXITCODE): arriba dice por qué." }
    } finally {
        foreach ($path in $zip, $work) {
            if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force -ErrorAction Continue }
        }
    }
}
