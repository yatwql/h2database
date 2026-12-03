# Six-dimension release scorecard (human table, or -Extra json).
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Extra)
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "_python.ps1")
& $Python (Join-Path $BookDir 'src\python\make.py') report @Extra
