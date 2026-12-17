# Thin wrapper over src/python/core/check_content_edit.py.
param([Parameter(Position=0)][string]$Revision = 'HEAD')
$ErrorActionPreference = 'Stop'
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot '_python.ps1')
& $Python (Join-Path $BookDir 'src/python/core/check_content_edit.py') $Revision
exit $LASTEXITCODE
