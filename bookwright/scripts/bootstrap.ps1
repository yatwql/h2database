# Thin wrapper over src/python/core/bootstrap.py (run it with the system interpreter,
# because it creates bookwright\.venv).
[CmdletBinding()]
param(
    [switch]$Dev,
    [switch]$Check,
    [switch]$WithEpubcheck,
    [switch]$DryRun,
    [Parameter(ValueFromRemainingArguments=$true)][string[]]$Rest = @()
)
$ErrorActionPreference = 'Stop'
$BookDir = Split-Path -Parent $PSScriptRoot
$Python = if ($env:PYTHON) { $env:PYTHON } else { 'python' }
if (-not (Get-Command $Python -ErrorAction SilentlyContinue)) {
    Write-Error "python not found ($Python); set PYTHON=path\to\python"; exit 2
}
$Forward = @()
if ($Dev) { $Forward += '--dev' }
if ($Check) { $Forward += '--check' }
if ($WithEpubcheck) { $Forward += '--with-epubcheck' }
if ($DryRun) { $Forward += '--dry-run' }
$Forward += $Rest
& $Python (Join-Path $BookDir 'src/python/core/bootstrap.py') @Forward
exit $LASTEXITCODE
