# Stop ONLY PharmaGuard processes launched by the launcher.
param([ValidateSet("demo", "pilot")][string]$Mode = "demo")
$ErrorActionPreference = "Stop"
$LogDir = Join-Path $env:LOCALAPPDATA "Temp\opencode\pharmaguard_demo_logs"
$PidFile = Join-Path $LogDir "$($Mode)_pids.json"

if (-not (Test-Path $PidFile)) {
    Write-Host "Tidak ada demo yang tercatat berjalan (file PID tidak ditemukan)."
    exit 0
}

function Get-ProcCommandLine([int]$ProcId) {
    try { return (Get-CimInstance Win32_Process -Filter "ProcessId=$ProcId").CommandLine }
    catch { return $null }
}

$pids = Get-Content $PidFile -Raw | ConvertFrom-Json
$candidates = @([int]$pids.api, [int]$pids.streamlit)
foreach ($port in 8000, 8501) {
    $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($conn) { $candidates += [int](($conn | Select-Object -First 1).OwningProcess) }
}

foreach ($entry in ($candidates | Where-Object { $_ } | Select-Object -Unique)) {
    $cmd = Get-ProcCommandLine ([int]$entry)
    if ($cmd -and ($cmd -match "pharmaguard" -or $cmd -match "streamlit")) {
        Stop-Process -Id ([int]$entry) -Force -ErrorAction SilentlyContinue
        Write-Host "Dihentikan PID $entry (command line terverifikasi milik PharmaGuard)."
    } else {
        Write-Host "PID $entry dilewati: bukan proses PharmaGuard (command line tidak cocok)."
    }
}
Remove-Item $PidFile -Force
Write-Host "Selesai."
