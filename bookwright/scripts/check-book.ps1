# Thin wrapper over src/python/core/check_book.py (build, then content gates).
param(
    [switch]$NoBuild,
    [Parameter(ValueFromRemainingArguments=$true)][string[]]$Extra = @()
)
$ErrorActionPreference = 'Stop'
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot '_python.ps1')
$Forward = @()
if ($NoBuild) { $Forward += '--no-build' }
$Forward += $Extra
& $Python (Join-Path $BookDir 'src/python/core/check_book.py') @Forward
exit $LASTEXITCODE
