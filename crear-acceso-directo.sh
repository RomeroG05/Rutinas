#!/usr/bin/env bash
# Crea un acceso directo a Rutinas en el menú de aplicaciones y en el escritorio.
set -e
DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
chmod +x "$DIR/iniciar.sh"
ENTRY="[Desktop Entry]
Type=Application
Name=Rutinas
Comment=Graba y repite rutinas en tu PC
Exec=\"$DIR/iniciar.sh\"
Path=$DIR
Icon=$DIR/assets/rutinas.png
Terminal=true
Categories=Utility;"

mkdir -p "$HOME/.local/share/applications"
printf '%s\n' "$ENTRY" > "$HOME/.local/share/applications/rutinas.desktop"
chmod +x "$HOME/.local/share/applications/rutinas.desktop"

DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ -d "$DESKTOP_DIR" ]; then
  printf '%s\n' "$ENTRY" > "$DESKTOP_DIR/rutinas.desktop"
  chmod +x "$DESKTOP_DIR/rutinas.desktop"
  gio set "$DESKTOP_DIR/rutinas.desktop" metadata::trusted true 2>/dev/null || true
fi
echo "Listo: busca «Rutinas» en el menú de aplicaciones o en tu escritorio."
