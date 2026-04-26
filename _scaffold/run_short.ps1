$ErrorActionPreference = "Continue"
$py = "g:\AI-Agents\Accounting\.venv\Scripts\python.exe"
$roles = @("CMS", "CustomerSupport", "Legal", "Marketing", "Sales", "UI-UX-Designer")
$root = "g:\AI-Agents"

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
