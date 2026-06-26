# Build dell'eseguibile con PyInstaller. Eseguire dalla ROOT del repo:
#   .\scripts\build.ps1
$ErrorActionPreference = "Stop"

$python = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }

Write-Host "==> PyInstaller build (one-folder)..." -ForegroundColor Cyan
& $python -m PyInstaller packaging\trascrizione.spec --noconfirm --distpath dist --workpath build

$exe = "dist\Trascrizione\Trascrizione.exe"
if (Test-Path $exe) {
    Write-Host "OK: $exe" -ForegroundColor Green
} else {
    Write-Error "Build fallita: $exe non trovato."
}
