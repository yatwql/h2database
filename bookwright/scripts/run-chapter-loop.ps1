# Thin wrapper over src/python/core/chapter_loop.py (unattended chapter batch loop).
param(
    [Parameter(ValueFromRemainingArguments=$true)][string[]]$Args
)
$ErrorActionPreference = 'Stop'
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot '_python.ps1')
$Module = Join-Path $BookDir 'src/python/core/chapter_loop.py'
& $Python $Module @Args
exit $LASTEXITCODE
