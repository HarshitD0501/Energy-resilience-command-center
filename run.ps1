# One-command local run (Windows PowerShell).
#   ./run.ps1            # install (first time) + start server
#   ./run.ps1 -Test      # run the test suite instead
param([switch]$Test)

$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtualenv..." -ForegroundColor Cyan
    py -3.11 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -U pip
    .\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
}

if ($Test) {
    $env:LLM_ENABLED = "false"
    .\.venv\Scripts\python.exe -m pytest backend/tests -q
} else {
    Write-Host "Starting Energy Resilience Command Center at http://127.0.0.1:8000/" -ForegroundColor Green
    .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
}
