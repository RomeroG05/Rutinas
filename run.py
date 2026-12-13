"""Inicia Rutinas: prepara la base de datos, arranca el servidor local y abre el navegador.

Es también el punto de entrada del ejecutable instalado (PyInstaller).
Opciones: --no-browser  no abre el navegador al arrancar.
"""
import os
import socket
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
ROOT = Path(__file__).resolve().parent
if not FROZEN:
    sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "rutinas_project.settings")

HOST = "127.0.0.1"
PREFERRED_PORT = int(os.environ.get("RUTINAS_PORT", "8765"))


def _fix_streams():
    """Sin consola (ejecutable de Windows) sys.stdout es None: se escribe en un registro."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    from rutinas_project.settings import DATA_DIR

    log = open(DATA_DIR / "rutinas.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or log
    sys.stderr = sys.stderr or log


def already_running(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://{HOST}:{port}/api/status", timeout=1) as resp:
            return resp.status == 200 and b'"state"' in resp.read()
    except Exception:
        return False


def free_port(start: int) -> int:
    for port in range(start, start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((HOST, port))
                return port
            except OSError:
                continue
    raise SystemExit("No hay ningún puerto libre para iniciar Rutinas.")


def main():
    open_browser = "--no-browser" not in sys.argv and os.environ.get("RUTINAS_NO_BROWSER") != "1"

    # Reinicio tras actualizar: esperar a que la copia anterior suelte su puerto.
    wait_port = os.environ.pop("RUTINAS_WAIT_FREE", "")
    if wait_port.isdigit():
        from engine.updater import wait_port_free

        wait_port_free(int(wait_port), HOST)

    # Si ya está abierta, solo se muestra (una sola copia a la vez).
    if already_running(PREFERRED_PORT):
        if open_browser:
            webbrowser.open(f"http://{HOST}:{PREFERRED_PORT}/")
        return

    from engine.platform_utils import enable_dpi_awareness

    enable_dpi_awareness()
    _fix_streams()

    import django
    from django.core.management import call_command

    django.setup()
    call_command("migrate", interactive=False, verbosity=0)

    # Atajo global para empezar a grabar desde cualquier programa.
    from routines.runtime import runtime

    runtime.start_hotkeys()

    # Vídeos de grabaciones que quedaron a medias (cierre inesperado) o de rutinas borradas.
    try:
        from routines import media
        from routines.models import Routine

        media.cleanup_orphans(set(Routine.objects.values_list("id", flat=True)))
    except Exception as exc:  # pragma: no cover
        print(f"Aviso: no se pudieron limpiar los vídeos huérfanos: {exc}")

    from waitress import serve
    from rutinas_project.wsgi import application

    port = free_port(PREFERRED_PORT)
    url = f"http://{HOST}:{port}/"
    if open_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    print("=" * 60)
    print("  Rutinas está funcionando")
    print(f"  Abre en tu navegador: {url}")
    print("  Para salir usa «Cerrar Rutinas» en la aplicación o pulsa Ctrl+C.")
    print("=" * 60, flush=True)
    try:
        serve(application, host=HOST, port=port, threads=8, ident="Rutinas")
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
