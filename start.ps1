$ErrorActionPreference = "Stop"
$python = Join-Path $PSScriptRoot ".venv-check/Scripts/python.exe"
if (-not (Test-Path $python)) { $python = "python" }
Set-Location $PSScriptRoot
& $python -m app.desktop