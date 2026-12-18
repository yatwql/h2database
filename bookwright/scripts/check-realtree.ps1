# Thin wrapper over src/python/ingest/realtree.py (snapshot / diff a real-tree digest).
$ErrorActionPreference = 'Stop'
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot '_python.ps1')
& $Python (Join-Path $BookDir 'src/python/ingest/realtree.py') @args
exit $LASTEXITCODE
