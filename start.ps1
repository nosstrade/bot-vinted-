# Lance Vinted Sniper (API + dashboard + surveillance + bot Discord).
# powershell -ExecutionPolicy Bypass -File .\start.ps1
Set-Location -Path $PSScriptRoot
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { Write-Host "Lance d'abord install.ps1" -ForegroundColor Red; exit 1 }
Write-Host "Dashboard : http://127.0.0.1:8000   (Ctrl+C pour arreter)" -ForegroundColor Green
Start-Process "http://127.0.0.1:8000" | Out-Null
& $py -m backend.main
