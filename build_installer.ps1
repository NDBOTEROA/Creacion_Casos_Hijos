# Reconstruye AutoCase.exe y genera el instalador NSIS en dist\.
# Uso: .\build_installer.ps1
$ErrorActionPreference = "Stop"

$raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $raiz

$version = (Select-String -Path (Join-Path $raiz "recursos.py") -Pattern '^VERSION = "([^"]+)"').Matches[0].Groups[1].Value
if (-not $version) {
    throw "No se pudo leer VERSION desde recursos.py"
}
Write-Host "Compilando AutoCase $version con PyInstaller..."
python -m PyInstaller --noconfirm main.spec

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

Write-Host "Listo: dist\AutoCase.exe y dist\AutoCase-Setup-$version.exe"
