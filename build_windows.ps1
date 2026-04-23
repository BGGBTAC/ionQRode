# Build a Windows executable + installer locally.
#
# Usage (from an elevated PowerShell on a Windows machine):
#   PS> .\build_windows.ps1                  # builds portable .exe only
#   PS> .\build_windows.ps1 -Installer       # also builds the Inno Setup installer
#   PS> .\build_windows.ps1 -Installer -AppVersion 1.2.3
#
# Requires:
#   - Python 3.10+  (python.org installer; bundles Tkinter)
#   - Inno Setup 6  (https://jrsoftware.org/isinfo.php)  — only for -Installer

param(
    [switch]$Installer,
    [string]$AppVersion = "1.0.0"
)

$ErrorActionPreference = "Stop"

Write-Host "==> Creating virtual environment (.venv)" -ForegroundColor Cyan
if (-not (Test-Path ".venv")) {
    py -3 -m venv .venv
}

Write-Host "==> Activating .venv" -ForegroundColor Cyan
. .\.venv\Scripts\Activate.ps1

Write-Host "==> Installing dependencies" -ForegroundColor Cyan
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller

Write-Host "==> Building ionQRode.exe (PyInstaller)" -ForegroundColor Cyan
pyinstaller --noconfirm --onefile --windowed --name ionQRode main.py

if (-not $Installer) {
    Write-Host ""
    Write-Host "Done. Portable executable: dist\ionQRode.exe" -ForegroundColor Green
    Write-Host "Re-run with -Installer to also build the setup installer." -ForegroundColor Yellow
    exit 0
}

Write-Host "==> Locating Inno Setup compiler (ISCC.exe)" -ForegroundColor Cyan
$candidates = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles}\Inno Setup 6\ISCC.exe"
)
$iscc = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    throw "Inno Setup 6 not found. Install from https://jrsoftware.org/isinfo.php"
}

Write-Host "==> Building installer (version $AppVersion)" -ForegroundColor Cyan
& "$iscc" "/DAppVersion=$AppVersion" "installer\ionQRode.iss"

$setup = "dist\installer\ionQRode-Setup-$AppVersion.exe"
Write-Host ""
Write-Host "Done." -ForegroundColor Green
Write-Host "  Portable: dist\ionQRode.exe"
Write-Host "  Installer: $setup"
