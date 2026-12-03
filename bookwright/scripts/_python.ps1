# The one interpreter this checkout runs on, resolved the same way by every wrapper.
#
# `.venv` first, because that is the environment `bootstrap.ps1` installed the pinned
# dependencies into. `$env:PYTHON` may name another one on purpose (CI installs into the
# runner's interpreter), but a missing `.venv` is not a reason to quietly run whatever
# `python` happens to be on PATH: that interpreter has different dependencies, and a
# gate that fails there says nothing about this tree. Say it and stop.
#
# Dot-source it: `. (Join-Path $PSScriptRoot '_python.ps1')`; it sets $Python.

$BookDir = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $BookDir '.venv\Scripts\python.exe'

if ($env:PYTHON) {
    $Python = $env:PYTHON
} elseif (Test-Path $VenvPython) {
    $Python = $VenvPython
} elseif ($env:BOOKWRIGHT_ALLOW_SYSTEM_PYTHON) {
    $Python = 'python'
    Write-Warning "venv 缺失，按 BOOKWRIGHT_ALLOW_SYSTEM_PYTHON 用 $Python"
} else {
    Write-Error 'no .venv\Scripts\python.exe (run bookwright\scripts\bootstrap.ps1; or set PYTHON, or BOOKWRIGHT_ALLOW_SYSTEM_PYTHON=1)'
    exit 2
}

if (-not (Get-Command $Python -ErrorAction SilentlyContinue) -and -not (Test-Path $Python)) {
    Write-Error "interpreter not found: $Python"
    exit 2
}
