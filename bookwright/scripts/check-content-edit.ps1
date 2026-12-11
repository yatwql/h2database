# Judge a manuscript edit before it is committed.
#
#   scripts/check-content-edit.ps1            # the working tree against HEAD
#   scripts/check-content-edit.ps1 <revision> # against another revision
#
# compare_prose first (nothing factual was dropped), then make.py check for the reader
# side, the figure contract and the claims. A readability reading without these is not a
# result: a split once improved the ratio and cost the reader eleven term definitions.
param(
    [string]$Revision = "HEAD"
)
$ErrorActionPreference = "Stop"
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "_python.ps1")
$failed = 0
& $Python (Join-Path $BookDir "src/python/manuscript/compare_prose.py") --since $Revision | Out-Null
if ($LASTEXITCODE -eq 0) { Write-Host "  ok   compare_prose（改动没丢事实）" }
else { Write-Host "  FAIL compare_prose（改动丢了事实）"; $failed = 1 }
& $Python (Join-Path $BookDir "src/python/make.py") check --only comprehension,content_contract,claims | Out-Null
if ($LASTEXITCODE -eq 0) { Write-Host "  ok   读者侧、图注与引用、论断" }
else { Write-Host "  FAIL 读者侧、图注与引用、论断"; $failed = 1 }
exit $failed
