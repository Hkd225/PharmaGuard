# Pre-flight check for the PharmaGuard demo (read-only, writes nothing).
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$problems = @()

$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $problems += "Virtual environment tidak ada (.venv). Jalankan: python -m venv .venv lalu install dependency."
    $Python = "python"
}
Write-Host "Python : $Python"

if (Get-Command uv -ErrorAction SilentlyContinue) { Write-Host "uv     : tersedia" }
else { Write-Host "uv     : tidak tersedia (opsional; pip tetap dapat dipakai)" }

if (Get-Command node -ErrorAction SilentlyContinue) { Write-Host "Node   : $(node --version)" }
else { $problems += "Node/npm tidak tersedia (dibutuhkan untuk build frontend React)." }
if (Get-Command npm -ErrorAction SilentlyContinue) { Write-Host "npm    : $(npm --version)" }

$check = & $Python -c "import fastapi, sqlalchemy, pydantic, fitz, faiss, numpy; print('ok')" 2>&1
if ($LASTEXITCODE -ne 0) { $problems += "Dependency backend hilang: $check" }
else { Write-Host "Deps   : ok" }

$DistIndex = Join-Path $Root "frontend-web\dist\index.html"
if (Test-Path $DistIndex) { Write-Host "Frontend build : ada" }
else { $problems += "Frontend React belum dibangun. Jalankan launcher dengan -Build atau: cd frontend-web; npm install; npm run build" }

$conn = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($conn) {
    $owner = ($conn | Select-Object -First 1).OwningProcess
    $proc = Get-Process -Id $owner -ErrorAction SilentlyContinue
    Write-Host "Port 8000 : DIPAKAI oleh PID $owner ($($proc.ProcessName))" -ForegroundColor Yellow
} else {
    Write-Host "Port 8000 : bebas"
}

foreach ($mode in "demo", "pilot") {
    $db = Join-Path $env:LOCALAPPDATA "PharmaGuardAI\$mode\data\pharmaguard.db"
    Write-Host "$mode DB : $db ($(if (Test-Path $db) { 'ada' } else { 'belum dibuat' }))"
    if ($db.ToLower().Replace('\', '/') -match "pharmaguard-ai/data") {
        $problems += "$mode database path menunjuk production. Hentikan."
    }
}

try {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -UseBasicParsing -TimeoutSec 3
    Write-Host "API     : $($r.StatusCode) $($r.Content)"
} catch {
    Write-Host "API     : tidak berjalan (jalankan launcher)" -ForegroundColor Yellow
}

if ($problems.Count -gt 0) {
    Write-Host ""
    Write-Host "MASALAH:" -ForegroundColor Red
    $problems | ForEach-Object { Write-Host " - $_" -ForegroundColor Red }
    exit 1
}
Write-Host ""
Write-Host "Pre-flight OK." -ForegroundColor Green
exit 0
