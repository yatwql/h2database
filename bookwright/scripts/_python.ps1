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

# The gates print check marks and box-drawing characters. A Windows console defaults to a
# legacy code page, and the first such line killed the run with UnicodeEncodeError
# before any gate result existed (the first dev-push CI run showed exactly that).
# Both variables cover the child processes this wrapper launches.
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'

$VenvPython = Join-Path $BookDir '.venv\Scripts\python.exe'

if ($env:PYTHON) {
    $Python = $env:PYTHON
} elseif (Test-Path $VenvPython) {
    $Python = $VenvPython
} elseif ($env:BOOK_ALLOW_SYSTEM_PYTHON) {
    $Python = 'python'
    Write-Host "info: using system python $Python because BOOK_ALLOW_SYSTEM_PYTHON is set"
} else {
    $SystemPython = Get-Command python -ErrorAction SilentlyContinue
    $Boot = Join-Path $PSScriptRoot 'bootstrap.ps1'
    if (-not $env:BOOK_NO_AUTO_BOOTSTRAP -and $SystemPython -and (Test-Path $Boot)) {
        Write-Host "info: .venv missing; creating it with bootstrap.ps1 (first run only) ..."
        & $Boot
        if (Test-Path $VenvPython) {
            $Python = $VenvPython
        }
    }
    if (-not $Python) {
        if ($SystemPython) {
            $Python = $SystemPython.Source
            Write-Host "info: using system python $Python (no .venv)"
        } else {
            Write-Error 'no .venv\Scripts\python.exe and no python on PATH (run bookwright\scripts\bootstrap.ps1; or set PYTHON, or BOOK_ALLOW_SYSTEM_PYTHON=1)'
            exit 2
        }
    }
}

if (-not (Get-Command $Python -ErrorAction SilentlyContinue) -and -not (Test-Path $Python)) {
    Write-Error "interpreter not found: $Python"
    exit 2
}
