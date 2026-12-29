# Local gate runner (Windows). Orchestration lives in check_runner.py.
param(
    [ValidateSet('p0', 'p1', 'p2', 'fast', 'full', 'release', 'docs', 'manuscript', 'config', 'tests', 'code', 'quick')][string]$Tier = 'p0',
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Extra
)
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "_python.ps1")
& $Python (Join-Path $BookDir 'src\python\check_runner.py') --mode $Tier @Extra
exit $LASTEXITCODE
