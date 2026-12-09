# One-time setup for the Gemma training environment.
# Creates a separate _train venv (heavy GPU stack lives here, not in scrapers).
# Run once, from g:\AI-Agents:
#   powershell -ExecutionPolicy Bypass -File _scaffold\setup_train.ps1

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$venv = "$root\_train\.venv"

if (-not (Test-Path "$root\_train")) { New-Item -ItemType Directory -Path "$root\_train" | Out-Null }

if (-not (Test-Path "$venv\Scripts\python.exe")) {
    Write-Host "Creating venv at $venv" -ForegroundColor Cyan
    python -m venv $venv
}

$py = "$venv\Scripts\python.exe"
& $py -m pip install --upgrade pip wheel setuptools

Write-Host "Installing PyTorch (CUDA 12.4 wheel) — adjust the index URL for your CUDA." -ForegroundColor Cyan
& $py -m pip install --index-url https://download.pytorch.org/whl/cu124 torch

Write-Host "Installing Unsloth + training stack" -ForegroundColor Cyan
& $py -m pip install -r "$root\_scaffold\requirements-train.txt"

Write-Host ""
Write-Host "Done. Train a single role:" -ForegroundColor Green
Write-Host "  $py $root\_scaffold\train_gemma.py --role HR" -ForegroundColor Green
Write-Host "Train all roles:" -ForegroundColor Green
Write-Host "  $py $root\_scaffold\train_gemma.py --all" -ForegroundColor Green
