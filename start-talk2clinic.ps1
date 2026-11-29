# Starts Talk2Clinic (backend + frontend) and opens it in your browser.
# Reuses servers that are already running. Usage, from the talk2clinic folder:
#   powershell -ExecutionPolicy Bypass -File .\start-talk2clinic.ps1

$root = $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"

function Test-Port($port) {
    [bool](Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
}

# Prefer the Python 3.14 environment (has offline speech-to-text), fall back to .venv.
$py = Join-Path $backend ".venv314\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = Join-Path $backend ".venv\Scripts\python.exe" }
if (-not (Test-Path $py)) {
    Write-Host "No Python environment found. See README.md > Run it." -ForegroundColor Red
    exit 1
}
if (-not (Test-Path (Join-Path $backend ".env"))) {
    Write-Host "Note: backend\.env not found - AI note drafting is off until you add ANTHROPIC_API_KEY." -ForegroundColor Yellow
}

if (Test-Port 8000) {
    Write-Host "Backend already running on :8000 - reusing it."
} else {
    Write-Host "Starting backend on :8000 ..."
    Start-Process powershell -WorkingDirectory $backend -ArgumentList "-NoExit", "-Command", "& '$py' -m uvicorn app.main:app --port 8000"
}

if (Test-Port 5173) {
    Write-Host "Frontend already running on :5173 - reusing it."
} else {
    if (-not (Test-Path (Join-Path $frontend "node_modules"))) {
        Write-Host "Installing frontend packages ..."
        Push-Location $frontend; npm install; Pop-Location
    }
    Write-Host "Starting frontend on :5173 ..."
    Start-Process powershell -WorkingDirectory $frontend -ArgumentList "-NoExit", "-Command", "npm run dev"
}

# Wait until the API answers through the frontend proxy, then open the browser.
for ($i = 0; $i -lt 60; $i++) {
    try { Invoke-RestMethod http://localhost:5173/api/health -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep 1 }
}
Start-Process "http://localhost:5173"
Write-Host "Talk2Clinic is running at http://localhost:5173" -ForegroundColor Green
