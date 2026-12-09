$ErrorActionPreference = "Continue"

$roles = @("CMS", "CustomerSupport", "Legal", "Marketing", "Sales", "UI-UX-Designer")
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

$py = Join-Path $root "Accounting\.venv\Scripts\python.exe"
foreach ($role in $roles) {
    Write-Host ""
    Write-Host "===== [$role] SCRAPE =====" -ForegroundColor Cyan
    Push-Location "$root\$role\src"
    & $py scraper.py 2>&1 | Out-Host
    Write-Host ""
    Write-Host "===== [$role] BUILD =====" -ForegroundColor Cyan
    & $py build_dataset.py 2>&1 | Out-Host
    Pop-Location
    Write-Host "===== [$role] DONE =====" -ForegroundColor Green
}
Write-Host ""
Write-Host "ALL ROLES COMPLETE" -ForegroundColor Green
