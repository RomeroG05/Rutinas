#!/usr/bin/env bash
# Inicia Rutinas en Ubuntu, Linux Mint, Debian y derivadas.
set -u
cd "$(dirname "$(readlink -f "$0")")"

say() { printf '\n  %s\n' "$*"; }
pause_exit() { printf '\n  Pulsa Enter para cerrar...'; read -r _; exit "${1:-1}"; }

# ── 1. Sesión gráfica ────────────────────────────────────────────
if [ "${XDG_SESSION_TYPE:-}" = "wayland" ]; then
  say "AVISO: tu sesión usa Wayland. Rutinas necesita Xorg para ver y mover el ratón."
  say "Cierra sesión y, en la pantalla de inicio, elige «Ubuntu on Xorg» (engranaje abajo a la derecha)."
  say "La aplicación se abrirá igualmente para que puedas ver tus rutinas."
fi

# ── 2. Python 3.10+ y venv ──────────────────────────────────────
if ! command -v python3 >/dev/null 2>&1 || ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
  say "Rutinas necesita Python 3.10 o superior."
  if command -v apt-get >/dev/null 2>&1; then
    say "Se instalará ahora (te pedirá tu contraseña)."
    sudo apt-get update && sudo apt-get install -y python3 python3-venv || pause_exit 1
  else
    pause_exit 1
  fi
fi

if [ ! -x ".venv/bin/python" ]; then
  say "Preparando Rutinas por primera vez. Tarda un par de minutos..."
  if ! python3 -m venv .venv 2>/dev/null; then
    rm -rf .venv
    say "Falta un componente de Python (python3-venv). Se instalará ahora (te pedirá tu contraseña)."
    PYV="$(python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')"
    sudo apt-get update && sudo apt-get install -y python3-venv "python${PYV}-venv" 2>/dev/null \
      || sudo apt-get install -y python3-venv || pause_exit 1
    python3 -m venv .venv || { say "No se pudo crear el entorno de Python."; pause_exit 1; }
  fi
fi

# ── 3. Dependencias (solo si cambian) ────────────────────────────
STAMP=".venv/installed-requirements.txt"
if ! cmp -s requirements.txt "$STAMP"; then
  say "Instalando componentes..."
  PIP=".venv/bin/python -m pip install --disable-pip-version-check -q"
  # pynput se instala sin «evdev» (solo hace falta fuera de X11 y requiere compilar).
  grep -v -i '^pynput' requirements.txt > .venv/req-base.txt
  $PIP -r .venv/req-base.txt \
    && $PIP --no-deps "$(grep -i '^pynput' requirements.txt)" \
    && $PIP "python-xlib>=0.17" "six" \
    && cp requirements.txt "$STAMP" \
    || { say "Algo falló al instalar. Revisa tu conexión a internet y vuelve a intentarlo."; pause_exit 1; }
fi

# ── 4. Arrancar ──────────────────────────────────────────────────
.venv/bin/python run.py || pause_exit 1
