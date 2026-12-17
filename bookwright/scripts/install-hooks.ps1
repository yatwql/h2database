# Thin wrapper over src/python/core/install_hooks.py (git core.hooksPath = .githooks).
param([Parameter(ValueFromRemainingArguments=$true)][string[]]$Rest = @())
$ErrorActionPreference = 'Stop'
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot '_python.ps1')
& $Python (Join-Path $BookDir 'src/python/core/install_hooks.py') @Rest
exit $LASTEXITCODE
