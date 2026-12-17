# Launch the books toolchain (Windows PowerShell).
#
#   .\bookwright\scripts\launch.ps1                  # TUI
#   .\bookwright\scripts\launch.ps1 cli status       # CLI passthrough
#   .\bookwright\scripts\launch.ps1 web --port 8080  # Web console
#
# Requires python on PATH. No business logic here: it only locates the
# interpreter and forwards to bookwright\src\python\app\*.py.
[CmdletBinding()]
param(
    [Parameter(Position = 0)][ValidateSet('cli', 'tui', 'web')][string]$Channel = 'tui',
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest
)

$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$AppDir = Join-Path $ScriptDir '..\src\python\app'
. (Join-Path $PSScriptRoot "_python.ps1")

if (-not $env:BOOK_ROOT) {
    $Pick = Join-Path $ScriptDir '..\src\python\app\book_pick.py'
    $Choice = & $Python $Pick (Resolve-Path (Join-Path $ScriptDir '..')).Path @Rest
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    if ($Choice) { $env:BOOK_ROOT = "$Choice".Trim() }
}
$Entry = Join-Path $AppDir "$Channel.py"
& $Python $Entry @Rest
exit $LASTEXITCODE
