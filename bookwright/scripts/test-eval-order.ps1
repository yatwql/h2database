# Test-order probe (Windows): two runs, compared.
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest)
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "_python.ps1")
& $Python (Join-Path $BookDir 'src\python\audit\order_dependence.py') @Rest
