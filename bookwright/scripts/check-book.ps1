# One book's content gates: what this manuscript says, judged on its own.
#
#   scripts/check-book.ps1              # build, then the content category
#   scripts/check-book.ps1 -NoBuild     # judge what is already merged
#
# Separate from the toolchain tiers on purpose: a book that reads badly must not block a
# toolchain release. Each book's CI job runs this same command.
param(
    [switch]$NoBuild
)
$ErrorActionPreference = "Stop"
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "_python.ps1")
if (-not $NoBuild) {
    # the structure gate compares the chapters against the merged document
    & $Python (Join-Path $BookDir "src/python/make.py") build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& $Python (Join-Path $BookDir "src/python/make.py") check --category content --keep-going @args
exit $LASTEXITCODE
