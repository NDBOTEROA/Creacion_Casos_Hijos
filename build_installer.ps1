# Reconstruye AutoCase en modo carpeta (onedir), genera el instalador NSIS,
# el portable .zip, el SBOM y las sumas SHA-256 en dist\.
# Uso: .\build_installer.ps1
# Opcional: definir AUTOCASE_PYTHON con la ruta del python.exe a usar.
param([string]$Python = "python")
$ErrorActionPreference = "Stop"

if ($env:AUTOCASE_PYTHON) {
    $Python = $env:AUTOCASE_PYTHON
}

$raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $raiz

$version = (Select-String -Path (Join-Path $raiz "recursos.py") -Pattern '^VERSION = "([^"]+)"').Matches[0].Groups[1].Value
if (-not $version) {
    throw "No se pudo leer VERSION desde recursos.py"
}

# Comprobar que el runtime de compilación incluye una versión corregida de
# OpenSSL (3.5.10 o superior). Python 3.14.11+ para Windows trae OpenSSL 3.5.10.
$sslTexto = (& $Python -c "import ssl; print(ssl.OPENSSL_VERSION)" 2>&1 | Out-String).Trim()
if ($sslTexto -notmatch 'OpenSSL\s+(\d+)\.(\d+)\.(\d+)') {
    throw "No se pudo detectar la versión de OpenSSL de $Python`: $sslTexto"
}
$sslVersion = [version]("{0}.{1}.{2}" -f $Matches[1], $Matches[2], $Matches[3])
if ($sslVersion -lt [version]"3.5.10") {
    throw "OpenSSL $sslVersion no es seguro para publicar. Actualiza Python (3.14.11 o superior) o define AUTOCASE_PYTHON con un entorno que incluya OpenSSL 3.5.10+."
}
Write-Host "Python: $(& $Python --version 2>&1); $sslTexto"

Write-Host "Compilando AutoCase $version con PyInstaller (onedir)..."
Remove-Item (Join-Path $raiz "dist\AutoCase") -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $raiz "dist\AutoCase.exe") -Force -ErrorAction SilentlyContinue
& $Python -m PyInstaller --noconfirm main_windows.spec
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller terminó con código $LASTEXITCODE"
}
if (-not (Test-Path (Join-Path $raiz "dist\AutoCase\AutoCase.exe"))) {
    throw "No se generó dist\AutoCase\AutoCase.exe"
}

$dllSsl = Join-Path $raiz "dist\AutoCase\_internal\libssl-3.dll"
if (-not (Test-Path $dllSsl)) {
    throw "No se encontró libssl-3.dll en el paquete generado."
}
$sslEmpaquetada = [version](Get-Item $dllSsl).VersionInfo.FileVersion
if ($sslEmpaquetada -lt [version]"3.5.10") {
    throw "El paquete quedó con OpenSSL $sslEmpaquetada; se requiere 3.5.10 o superior."
}
Write-Host "OpenSSL empaquetado: $sslEmpaquetada"

$portable = Join-Path $raiz "dist\AutoCase-$version-portable.zip"
Remove-Item $portable -Force -ErrorAction SilentlyContinue
Write-Host "Generando portable $portable..."
Compress-Archive -Path (Join-Path $raiz "dist\AutoCase\*") -DestinationPath $portable

$sbom = Join-Path $raiz "dist\AutoCase-$version-SBOM.cdx.json"
Write-Host "Generando SBOM $sbom..."
& $Python (Join-Path $raiz "generar_sbom.py") --salida $sbom
if ($LASTEXITCODE -ne 0) {
    throw "No se pudo generar el SBOM."
}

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

$sumas = Join-Path $raiz "dist\SHA256SUMS-$version.txt"
$archivos = @(
    (Join-Path $raiz "dist\AutoCase-Setup-$version.exe"),
    $portable,
    $sbom
)
$lineas = foreach ($archivo in $archivos) {
    $hash = (Get-FileHash $archivo -Algorithm SHA256).Hash.ToLower()
    "$hash  $(Split-Path $archivo -Leaf)"
}
Set-Content -Path $sumas -Value $lineas -Encoding ASCII

Write-Host "Listo: dist\AutoCase\AutoCase.exe, dist\AutoCase-$version-portable.zip, dist\AutoCase-Setup-$version.exe, SBOM y SHA256SUMS-$version.txt"
