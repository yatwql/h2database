# Thin wrapper: run the books toolchain without typing python paths (Windows).
#
#   .\bookwright\scripts\bookctl.ps1 status
#   .\bookwright\scripts\bookctl.ps1 check
#   .\bookwright\scripts\bookctl.ps1 test --full
#   .\bookwright\scripts\bookctl.ps1 make <args...>
#   .\bookwright\scripts\bookctl.ps1 doctor
#
# Interpreter resolution: bookwright\.venv -> $env:PYTHON -> python.
[CmdletBinding()]
param(
    [Parameter(Position = 0)][string]$Action = 'help',
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest
)

$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BookDir = Split-Path -Parent $ScriptDir
$App = Join-Path $BookDir 'src\python\app\cli.py'
$Make = Join-Path $BookDir 'src\python\make.py'
. (Join-Path $PSScriptRoot "_python.ps1")

if (-not $env:BOOK_ROOT -and $Action -notin @('help', 'new')) {
    $Pick = Join-Path $BookDir 'src\python\app\book_pick.py'
    $Choice = & $Python $Pick $BookDir @Rest
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    if ($Choice) { $env:BOOK_ROOT = "$Choice".Trim() }
}

switch ($Action) {
    'new'    { & $Python (Join-Path $BookDir 'src\python\app\scaffold.py') @Rest }
    'make'   { & $Python $Make @Rest }
    'doctor' { & $Python $Make 'doctor' }
    'help'   { Get-Content $MyInvocation.MyCommand.Path | Select-Object -First 14 }
    default  { & $Python $App $Action @Rest }
}
exit $LASTEXITCODE
