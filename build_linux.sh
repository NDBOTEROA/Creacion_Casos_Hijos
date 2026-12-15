#!/usr/bin/env bash
# Construye AutoCase para Linux (x86_64):
#   - dist/AutoCase-linux-x86_64        (ejecutable portable)
#   - dist/AutoCase_<version>_amd64.deb (paquete Debian/Ubuntu)
#
# Requisitos: Python 3.11+, python3-tk, PyInstaller y dpkg-deb.
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$RAIZ"

VERSION="$(python3 -c "import recursos; print(recursos.VERSION)")"
ARQ="$(dpkg --print-architecture)"
if [ "$ARQ" = "amd64" ]; then
    PLATAFORMA="x86_64"
else
    PLATAFORMA="$ARQ"
fi
PORTABLE="dist/AutoCase-linux-${PLATAFORMA}"
DEB="dist/AutoCase_${VERSION}_${ARQ}.deb"

echo "Compilando AutoCase ${VERSION} para Linux (${ARQ})..."
python3 -m PyInstaller --noconfirm --clean main.spec

if [ ! -f "dist/AutoCase" ]; then
    echo "No se generó dist/AutoCase" >&2
    exit 1
fi
cp "dist/AutoCase" "$PORTABLE"
chmod +x "$PORTABLE"

echo "Empaquetando ${DEB}..."
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

install -d "$STAGE/DEBIAN" \
    "$STAGE/opt/autocase" \
    "$STAGE/usr/bin" \
    "$STAGE/usr/share/applications" \
    "$STAGE/usr/share/icons/hicolor/256x256/apps"

install -m 755 "dist/AutoCase" "$STAGE/opt/autocase/AutoCase"
ln -s ../opt/autocase/AutoCase "$STAGE/usr/bin/autocase"
install -m 644 "images/icon.png" "$STAGE/usr/share/icons/hicolor/256x256/apps/autocase.png"

cat > "$STAGE/usr/share/applications/autocase.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=AutoCase
Comment=Automatización de casos hijos en Aranda
Exec=autocase
Icon=autocase
Terminal=false
Categories=Office;Utility;
StartupNotify=true
StartupWMClass=AutoCase
EOF

TAMANO_KB="$(du -sk "$STAGE/opt/autocase/AutoCase" | cut -f1)"
cat > "$STAGE/DEBIAN/control" <<EOF
Package: autocase
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARQ}
Maintainer: Nilson Daniel Botero Alzate <ndboteroa@eafit.edu.co>
Installed-Size: ${TAMANO_KB}
Depends: libc6, libx11-6, libxext6, libxrender1, libxft2, libfontconfig1, libfreetype6, libxss1, libnss3, libgbm1, libgtk-3-0 | libgtk-3-0t64, libasound2 | libasound2t64
Recommends: google-chrome-stable | chromium | chromium-browser
Description: Automatización de casos hijos en Aranda
 AutoCase crea casos hijos de forma secuencial en Aranda a partir de un
 caso padre y una lista de registros ingresada manualmente o desde Excel.
 Incluye validación de datos, control de progreso, reintentos, registros
 de ejecución y una interfaz de escritorio en español.
EOF

dpkg-deb --root-owner-group --build "$STAGE" "$DEB"

echo "Listo:"
echo "  $PORTABLE"
echo "  $DEB"
