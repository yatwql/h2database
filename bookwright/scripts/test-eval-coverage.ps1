# Test coverage with the ratchet from base.json [toolchain].coverage_fail_under.
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Extra)
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "_python.ps1")
& $Python (Join-Path $BookDir 'src\python\make.py') cover @Extra
