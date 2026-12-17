# Thin wrapper over src/python/core/run_long.py (start / status / stop).
param(
    [Parameter(Position=0)][string]$Action = 'status',
    [Parameter(Position=1)][string]$Label = '',
    [Parameter(Position=2, ValueFromRemainingArguments=$true)][string[]]$Command = @()
)
$ErrorActionPreference = 'Stop'
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot '_python.ps1')
$Module = Join-Path $BookDir 'src/python/core/run_long.py'
$Forward = @($Action)
if ($Label) { $Forward += $Label }
if ($Action -eq 'start') { $Forward += '--' }
$Forward += $Command
& $Python $Module @Forward
exit $LASTEXITCODE
