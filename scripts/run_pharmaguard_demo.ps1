# PharmaGuard launcher. -Mode demo uses the isolated demo DB; -Mode pilot uses a
# separate PERSISTENT pilot DB. Production is never targeted.
# The primary UI is the React app served by FastAPI at /app (Streamlit is legacy).
param(
    [switch]$Stop,
    [switch]$Build,
    [ValidateSet("demo", "pilot")][string]$Mode = "demo"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $env:LOCALAPPDATA "Temp\opencode\pharmaguard_demo_logs"
$PidFile = Join-Path $LogDir "$($Mode)_pids.json"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

function Get-ProcCommandLine([int]$ProcId) {
    try { return (Get-CimInstance Win32_Process -Filter "ProcessId=$ProcId").CommandLine }
    catch { return $null }
}

if ($Stop) {
    if (-not (Test-Path $PidFile)) {
        Write-Host "Tidak ada demo yang tercatat berjalan (file PID tidak ditemukan)."
        exit 0
    }
    $pids = Get-Content $PidFile -Raw | ConvertFrom-Json
    $candidates = @([int]$pids.api)
    $conn = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
    if ($conn) { $candidates += [int](($conn | Select-Object -First 1).OwningProcess) }
    foreach ($entry in ($candidates | Where-Object { $_ } | Select-Object -Unique)) {
        $cmd = Get-ProcCommandLine ([int]$entry)
        if ($cmd -and ($cmd -match "pharmaguard" -or $cmd -match "uvicorn")) {
            Stop-Process -Id ([int]$entry) -Force -ErrorAction SilentlyContinue
            Write-Host "Dihentikan PID $entry (command line terverifikasi milik PharmaGuard)."
        } else {
            Write-Host "PID $entry dilewati: bukan proses PharmaGuard."
        }
    }
    Remove-Item $PidFile -Force
    exit 0
}

function Assert-PortFree([int]$Port) {
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($conn) {
        $owner = ($conn | Select-Object -First 1).OwningProcess
        $proc = Get-Process -Id $owner -ErrorAction SilentlyContinue
        Write-Host ("Port $Port sedang dipakai oleh PID $owner ({0})." -f ($proc.ProcessName)) -ForegroundColor Red
        Write-Host "Hentikan proses tersebut sendiri; script ini tidak membunuh proses lain." -ForegroundColor Red
        exit 1
    }
}

Assert-PortFree 8000

$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { $Python = "python" }

# --- Frontend build (required for normal startup) ---------------------------
$WebRoot = Join-Path $Root "frontend-web"
$DistIndex = Join-Path $WebRoot "dist\index.html"
if ($Build -or -not (Test-Path $DistIndex)) {
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        Write-Host "Node/npm tidak ditemukan dan frontend belum dibangun." -ForegroundColor Red
        exit 1
    }
    Write-Host "Membangun frontend React..."
    Push-Location $WebRoot
    try {
        npm install
        npm run build
    } finally {
        Pop-Location
    }
}
if (-not (Test-Path $DistIndex)) {
    Write-Host "Frontend build tidak ditemukan: $DistIndex" -ForegroundColor Red
    exit 1
}

# --- Isolated database per mode --------------------------------------------
$DataDir = Join-Path $env:LOCALAPPDATA "PharmaGuardAI\$Mode\data"
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
$Normalized = $DataDir.Replace('\', '/').ToLower()
if ($Normalized -match "pharmaguard-ai/data") {
    Write-Host "FATAL: data dir menunjuk ke production. Startup dibatalkan." -ForegroundColor Red
    exit 1
}

$env:PHARMAGUARD_DATA_DIR = $DataDir
$env:PHARMAGUARD_MODE = $Mode
$env:PYTHONPATH = (Join-Path $Root "src")
$env:PHARMAGUARD_LLM_BASE_URL = "http://127.0.0.1:1"

$RunId = Get-Date -Format "yyyyMMdd_HHmmss"
$apiOut = Join-Path $LogDir "api_$RunId.log"
$apiErr = Join-Path $LogDir "api_$RunId.err.log"

$api = Start-Process -FilePath $Python -WorkingDirectory $Root -PassThru -WindowStyle Hidden `
    -ArgumentList @("-m", "uvicorn", "pharmaguard.main:app", "--host", "127.0.0.1", "--port", "8000") `
    -RedirectStandardOutput $apiOut -RedirectStandardError $apiErr

$ready = $false
for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 500
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:8000/health" -UseBasicParsing -TimeoutSec 3
        if ($r.StatusCode -eq 200) { $ready = $true; break }
    } catch { }
}
if (-not $ready) {
    Write-Host "API gagal start. Log: $apiOut / $apiErr" -ForegroundColor Red
    Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue
    exit 1
}

@{ api = $api.Id; run_id = $RunId; data_dir = $DataDir; mode = $Mode } |
    ConvertTo-Json | Set-Content $PidFile

Write-Host ""
Write-Host "PharmaGuard berjalan:" -ForegroundColor Green
Write-Host "  Dashboard (React): http://127.0.0.1:8000/app"
Write-Host "  API docs         : http://127.0.0.1:8000/docs"
Write-Host "  Mode             : $Mode"
Write-Host "  Data dir         : $DataDir"
Write-Host "  Logs             : $LogDir"
Write-Host ""
Write-Host "Hentikan dengan: powershell -ExecutionPolicy Bypass -File scripts\run_pharmaguard_demo.ps1 -Stop -Mode $Mode"
