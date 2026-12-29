# Scaffold a new book (or a translation) from the current structure.
#   .\new-book.ps1 ..\my-book --title "My Book"
#   .\new-book.ps1 ..\translation --lang en --title "My Book (EN)"
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest)
$BookDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "_python.ps1")
& $Python (Join-Path $BookDir 'src\python\core\scaffold.py') @Rest
exit $LASTEXITCODE
