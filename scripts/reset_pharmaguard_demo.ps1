# Reset ONLY the dedicated demo database. Explicit confirmation required.
param([switch]$Confirm)

$ErrorActionPreference = "Stop"
$DemoRoot = Join-Path $env:LOCALAPPDATA "PharmaGuardAI\demo"
$DemoDb = Join-Path $DemoRoot "data\pharmaguard.db"
$ProductionDb = "D:\pharmaguard-ai\data\pharmaguard.db"

if (-not $Confirm) {
    Write-Host "Reset membutuhkan flag -Confirm. Tidak ada yang dihapus." -ForegroundColor Yellow
    Write-Host "Contoh: powershell -ExecutionPolicy Bypass -File scripts\reset_pharmaguard_demo.ps1 -Confirm"
    exit 1
}

# Hard refusal: never touch the production database or its folder.
$Normalized = (Resolve-Path -LiteralPath $DemoRoot -ErrorAction SilentlyContinue)
$Check = if ($Normalized) { $Normalized.Path } else { $DemoRoot }
if ($Check.ToLower().Replace('\', '/') -match "pharmaguard-ai/data" -or
    $DemoDb.ToLower() -eq $ProductionDb.ToLower()) {
    Write-Host "MENOLAK reset: path menunjuk database production." -ForegroundColor Red
    exit 2
}

$conn = Get-NetTCPConnection -LocalPort 8000, 8501 -State Listen -ErrorAction SilentlyContinue
if ($conn) {
    Write-Host "Demo masih berjalan. Hentikan dulu: scripts\stop_pharmaguard_demo.ps1" -ForegroundColor Red
    exit 3
}

if (-not (Test-Path $DemoDb)) {
    Write-Host "Demo database belum ada: $DemoDb"
    exit 0
}

$Backup = Join-Path $DemoRoot ("backup_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".db")
Copy-Item -LiteralPath $DemoDb -Destination $Backup -Force
Write-Host "Backup demo database: $Backup"

foreach ($suffix in "", "-wal", "-shm") {
    $p = "$DemoDb$suffix"
    if (Test-Path $p) { Remove-Item -LiteralPath $p -Force }
}
Write-Host "Demo database di-reset. Source documents dan file project tidak disentuh." -ForegroundColor Green
