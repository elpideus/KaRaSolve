# KaRaSolve Test Cleanup Script
# Removes all KaRaSolve data so you can test a clean install.
# Run from PowerShell: .\test-clean.ps1

$installDir   = "$env:LOCALAPPDATA\KaRaSolve"
$resolveDir   = "$env:APPDATA\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Edit\KaRaSolve"

Write-Host ""
Write-Host "=== KaRaSolve Test Cleanup ===" -ForegroundColor Cyan
Write-Host ""

$toRemove = @($installDir, $resolveDir)
$found = $toRemove | Where-Object { Test-Path $_ }

if ($found.Count -eq 0) {
    Write-Host "Nothing to remove — KaRaSolve is not installed." -ForegroundColor Green
    Write-Host ""
    exit 0
}

Write-Host "The following will be permanently deleted:" -ForegroundColor Yellow
foreach ($path in $found) {
    Write-Host "  $path" -ForegroundColor Gray
}
Write-Host ""

$confirm = Read-Host "Type 'yes' to confirm"
if ($confirm -ne "yes") {
    Write-Host "Cancelled." -ForegroundColor Red
    exit 1
}

Write-Host ""
foreach ($path in $found) {
    if (Test-Path $path) {
        Remove-Item -Recurse -Force $path
        Write-Host "  Deleted: $path" -ForegroundColor Green
    }
}

Write-Host ""
Write-Host "Done. You can now run the installer for a clean test." -ForegroundColor Cyan
Write-Host ""
