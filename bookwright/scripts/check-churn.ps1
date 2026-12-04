# Format churn: files whose diff disappears under `git diff -w`.
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
Set-Location $root
. (Join-Path $PSScriptRoot "_python.ps1")
$py = $Python
& $py (Join-Path $root 'src/python/check_runner.py') --churn @args
exit $LASTEXITCODE
