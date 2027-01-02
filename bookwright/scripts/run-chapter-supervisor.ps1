# Thin wrapper over src/python/core/chapter_supervisor.py (stall -> agent repair -> restart).
param(
    [Parameter(ValueFromRemainingArguments=$true)][string[]]$Args
)
$ErrorActionPreference = 'Stop'
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot '_python.ps1')
$Module = Join-Path $BookDir 'src/python/core/chapter_supervisor.py'
& $Python $Module @Args
exit $LASTEXITCODE
