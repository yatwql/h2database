# Format churn: files whose diff disappears under `git diff -w`.
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
Set-Location $root
$py = Join-Path $root '.venv/Scripts/python.exe'
if (-not (Test-Path $py)) { $py = 'python' }
& $py (Join-Path $root 'src/python/check_runner.py') --churn @args
exit $LASTEXITCODE
