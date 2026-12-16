# Reconstruye AutoCase en modo carpeta (onedir), genera el instalador NSIS y
# el portable .zip en dist\.
# Uso: .\build_installer.ps1
$ErrorActionPreference = "Stop"

$raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $raiz

$version = (Select-String -Path (Join-Path $raiz "recursos.py") -Pattern '^VERSION = "([^"]+)"').Matches[0].Groups[1].Value
if (-not $version) {
    throw "No se pudo leer VERSION desde recursos.py"
}
Write-Host "Compilando AutoCase $version con PyInstaller (onedir)..."
Remove-Item (Join-Path $raiz "dist\AutoCase") -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $raiz "dist\AutoCase.exe") -Force -ErrorAction SilentlyContinue
python -m PyInstaller --noconfirm main_windows.spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller terminó con código $LASTEXITCODE"
}
if (-not (Test-Path (Join-Path $raiz "dist\AutoCase\AutoCase.exe"))) {
    throw "No se generó dist\AutoCase\AutoCase.exe"
}

$portable = Join-Path $raiz "dist\AutoCase-$version-portable.zip"
Remove-Item $portable -Force -ErrorAction SilentlyContinue
Write-Host "Generando portable $portable..."
Compress-Archive -Path (Join-Path $raiz "dist\AutoCase\*") -DestinationPath $portable

$makensis = @(
    "${env:ProgramFiles(x86)}\NSIS\makensis.exe",
    "$env:ProgramFiles\NSIS\makensis.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $makensis) {
    throw "No se encontró makensis.exe. Instala NSIS 3 para generar el instalador."
}

Write-Host "Generando instalador con NSIS..."
& $makensis /V2 "/DAPP_VERSION=$version" (Join-Path $raiz "installer\AutoCase.nsi")
if ($LASTEXITCODE -ne 0) {
    throw "NSIS terminó con código $LASTEXITCODE"
}

Write-Host "Listo: dist\AutoCase\AutoCase.exe, dist\AutoCase-$version-portable.zip y dist\AutoCase-Setup-$version.exe"
