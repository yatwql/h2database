# Start a long step (a make.py tier, a release gate) detached, then look at it later.
param([Parameter(Position=0)][string]$Action = 'status', [string]$Label = 'run', [string[]]$Command = @())
$root = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$runs = Join-Path $root 'logs/run'
New-Item -ItemType Directory -Force -Path $runs | Out-Null
switch ($Action) {
  'start' {
    $log = Join-Path $runs "$Label.log"
    $pidfile = Join-Path $runs "$Label.pid"
    $proc = Start-Process -FilePath $Command[0] -ArgumentList $Command[1..($Command.Length-1)] `
        -WorkingDirectory (Split-Path -Parent $root) -RedirectStandardOutput $log `
        -RedirectStandardError "$log.err" -PassThru -NoNewWindow
    Set-Content -Path $pidfile -Value $proc.Id
    Write-Output "started $Label (pid $($proc.Id)) -> logs/run/$Label.log"
  }
  'status' {
    Get-ChildItem -Path $runs -Filter '*.log' | ForEach-Object {
      $name = $_.BaseName
      $pidfile = Join-Path $runs "$name.pid"
      $state = 'finished'
      if (Test-Path $pidfile) { if (Get-Process -Id (Get-Content $pidfile) -ErrorAction SilentlyContinue) { $state = 'running' } }
      Write-Output "$name  $state"
    }
  }
  'stop' {
    $pidfile = Join-Path $runs "$Label.pid"
    if (Test-Path $pidfile) { Stop-Process -Id (Get-Content $pidfile) -ErrorAction SilentlyContinue }
  }
}
