# Starts Zesto Review Insights WITHOUT Docker: API, AI worker and frontend, each in its own window.
# Usage:  .\start.ps1                      (first run also installs everything it needs)
#         .\start.ps1 -ApiPort 8001 -WebPort 3002   (if a default port is busy)
# Uses SQLite (backend\db.sqlite3). For the real PostgreSQL setup, use: docker compose up --build
param(
    [int]$ApiPort = 8000,
    [int]$WebPort = 3001
)

$root = $PSScriptRoot
$py   = Join-Path $root ".venv\Scripts\python.exe"

function Stop-WithMessage($message) {
    Write-Host $message -ForegroundColor Red
    exit 1
}

# --- Checks -----------------------------------------------------------------
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Stop-WithMessage "Python is not installed. Install Python 3.12+ from python.org (tick 'Add to PATH')." }
if (-not (Get-Command npm -ErrorAction SilentlyContinue))    { Stop-WithMessage "Node.js is not installed. Install Node 20+ from nodejs.org." }
foreach ($port in $ApiPort, $WebPort) {
    if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
        Stop-WithMessage "Port $port is already in use. Close the program using it (for Docker: 'docker compose stop'), or choose another port, e.g. .\start.ps1 -ApiPort 8001 -WebPort 3002"
    }
}

# --- One-time setup -------------------------------------------------------
if (-not (Test-Path $py)) {
    Write-Host "Creating virtual environment and installing backend dependencies..."
    python -m venv (Join-Path $root ".venv")
    & $py -m pip install -r (Join-Path $root "backend\requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        Remove-Item -Recurse -Force (Join-Path $root ".venv")   # so the next run starts clean
        Stop-WithMessage "Installing backend dependencies failed. Check your internet connection and run .\start.ps1 again."
    }
}
if (-not (Test-Path (Join-Path $root "frontend\node_modules"))) {
    Write-Host "Installing frontend dependencies..."
    Push-Location (Join-Path $root "frontend")
    npm install
    $ok = $LASTEXITCODE -eq 0
    Pop-Location
    if (-not $ok) { Stop-WithMessage "npm install failed. Check your internet connection and run .\start.ps1 again." }
}
if (-not (Test-Path (Join-Path $root ".env"))) {
    Copy-Item (Join-Path $root ".env.example") (Join-Path $root ".env")
    Write-Host "Created .env from .env.example." -ForegroundColor Yellow
    Write-Host "Open .env, put your key after GEMINI_API_KEY=, save, then run .\start.ps1 again." -ForegroundColor Yellow
    exit 1
}

# Loads .env into a window's environment (Docker does this for you; here we do it ourselves)
$loadEnv = "Get-Content '$root\.env' | Where-Object { `$_ -match '^\s*[^#\s][^=]*=' } | ForEach-Object { `$k,`$v = `$_ -split '=',2; Set-Item ('env:' + `$k.Trim()) `$v.Trim() }"

# --- Migrate, then launch the three servers ---------------------------------
Push-Location (Join-Path $root "backend")
Invoke-Expression $loadEnv
& $py manage.py migrate
$migrated = $LASTEXITCODE -eq 0
Pop-Location
if (-not $migrated) { Stop-WithMessage "Database migration failed (see the error above)." }

if (-not $env:GEMINI_API_KEY) {
    Write-Host "Note: GEMINI_API_KEY is empty in .env. The app will start, but AI analysis will not run." -ForegroundColor Yellow
}

Start-Process powershell -ArgumentList "-NoExit","-Command","`$Host.UI.RawUI.WindowTitle='API :$ApiPort'; cd '$root\backend'; $loadEnv; & '$py' manage.py runserver $ApiPort"
Start-Process powershell -ArgumentList "-NoExit","-Command","`$Host.UI.RawUI.WindowTitle='Worker'; cd '$root\backend'; $loadEnv; & '$py' manage.py run_worker"
Start-Process powershell -ArgumentList "-NoExit","-Command","`$Host.UI.RawUI.WindowTitle='Frontend :$WebPort'; cd '$root\frontend'; `$env:API_TARGET='http://127.0.0.1:$ApiPort'; npx.cmd vite --port $WebPort --strictPort"

# --- Wait until the UI answers, then open the browser -----------------------
Write-Host "Starting servers..."
$ready = $false
for ($i = 0; $i -lt 40 -and -not $ready; $i++) {
    Start-Sleep -Seconds 1
    try { $ready = (Invoke-WebRequest "http://localhost:$WebPort/api/health" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { }
}

Write-Host ""
if ($ready) {
    Write-Host "Ready. Opening http://localhost:$WebPort" -ForegroundColor Green
    Start-Process "http://localhost:$WebPort"
} else {
    Write-Host "Servers are still starting. Open http://localhost:$WebPort in a minute. If it never loads, check the three new windows for errors." -ForegroundColor Yellow
}
Write-Host "To stop everything, close the three windows (API, Worker, Frontend)."
