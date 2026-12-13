#!/usr/bin/env bash
# Crea el paquete .deb de Rutinas a partir de build/dist/Rutinas (salida de PyInstaller en Linux).
# Uso desde la raíz del proyecto:  packaging/linux/build-deb.sh 1.0.0
set -euo pipefail
VERSION="${1:?Indica la versión, por ejemplo 1.0.0}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
DIST="$ROOT/build/dist/Rutinas"
PKG="$ROOT/build/deb/rutinas_${VERSION}_amd64"
OUT="$ROOT/build/installer"

[ -x "$DIST/rutinas" ] || { echo "Falta $DIST/rutinas: ejecuta antes PyInstaller."; exit 1; }
rm -rf "$PKG"
mkdir -p "$PKG/DEBIAN" "$PKG/opt/rutinas" "$PKG/usr/bin" \
         "$PKG/usr/share/applications" "$PKG/usr/share/icons/hicolor/256x256/apps" "$OUT"

cp -a "$DIST/." "$PKG/opt/rutinas/"
ln -s /opt/rutinas/rutinas "$PKG/usr/bin/rutinas"
install -m 644 "$ROOT/packaging/linux/rutinas.desktop" "$PKG/usr/share/applications/rutinas.desktop"
install -m 644 "$ROOT/assets/rutinas.png" "$PKG/usr/share/icons/hicolor/256x256/apps/rutinas.png"
SIZE=$(du -sk "$PKG/opt" | cut -f1)

cat > "$PKG/DEBIAN/control" <<CONTROL
Package: rutinas
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: amd64
Maintainer: RomeroG05 <https://github.com/RomeroG05>
Installed-Size: ${SIZE}
Depends: libc6 (>= 2.35), libx11-6, libxrandr2, libxinerama1, xdg-utils
Homepage: https://github.com/RomeroG05/Rutinas-Repetici-n
Description: Graba y repite rutinas del PC
 Graba clics, texto y atajos de teclado y los repite 1, 2, N veces o sin fin,
 adaptándose a los monitores conectados. Requiere una sesión Xorg (X11).
CONTROL

cat > "$PKG/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -f /usr/share/icons/hicolor || true
exit 0
POST
chmod 755 "$PKG/DEBIAN/postinst"

dpkg-deb --build --root-owner-group "$PKG" "$OUT/rutinas_${VERSION}_amd64.deb"
echo "Paquete creado: $OUT/rutinas_${VERSION}_amd64.deb"
