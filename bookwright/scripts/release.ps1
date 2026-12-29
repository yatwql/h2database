# Release flow (Windows): status | gate | publish | manifest
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest)
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "_python.ps1")
& $Python (Join-Path $BookDir 'src\python\release.py') @Rest
exit $LASTEXITCODE
