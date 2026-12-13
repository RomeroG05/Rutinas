# -*- mode: python ; coding: utf-8 -*-
# Empaqueta Rutinas (Python + Django + motor + interfaz compilada) en una carpeta autónoma.
# Uso (desde la raíz del proyecto):  pyinstaller packaging/rutinas.spec --noconfirm
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent
BACKEND = ROOT / "backend"
WINDOWS = sys.platform == "win32"

# collect_submodules importa los paquetes en un subproceso: necesita ver backend/.
import os
sys.path.insert(0, str(BACKEND))
os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, [str(BACKEND), os.environ.get("PYTHONPATH")]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "rutinas_project.settings")

hidden = (
    collect_submodules("rutinas_project")
    + collect_submodules("routines")
    + collect_submodules("engine")
    + collect_submodules("pynput")  # elige su motor (win32 / xorg) en tiempo de ejecución
    + collect_submodules("screeninfo")
    + collect_submodules("waitress")
    + collect_submodules("whitenoise")
    + collect_submodules("mss")  # captura de pantalla para el vídeo y el punto de inicio
    + ["PIL.Image", "PIL.JpegImagePlugin"]
    + collect_submodules("django.contrib.contenttypes")
)
# pynput elige su motor al importarse; se declaran explícitamente porque el
# descubrimiento automático falla si al empaquetar no hay pantalla.
if WINDOWS:
    hidden += ["pynput.keyboard._win32", "pynput.mouse._win32", "pynput._util.win32", "pynput._util.win32_vks"]
else:
    hidden += collect_submodules("Xlib")
    hidden += ["pynput.keyboard._xorg", "pynput.mouse._xorg", "pynput._util.xorg", "pynput._util.xorg_keysyms"]

datas = [
    (str(BACKEND / "frontend_dist"), "frontend_dist"),
    # Las migraciones también como archivos: Django las descubre recorriendo la carpeta.
    (str(BACKEND / "routines" / "migrations"), "routines/migrations"),
]

a = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(BACKEND)],
    datas=datas,
    hiddenimports=hidden,
    excludes=["tkinter", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Rutinas" if WINDOWS else "rutinas",
    icon=str(ROOT / "assets" / "rutinas.ico") if WINDOWS else None,
    version=str(ROOT / "packaging" / "windows" / "version_info.txt") if WINDOWS else None,
    console=False,  # sin ventana negra: se cierra desde la propia app
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Rutinas", upx=False)
