"""Inicia Rutinas: prepara la base de datos, arranca el servidor local y abre el navegador."""
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "rutinas_project.settings")

HOST = "127.0.0.1"
PREFERRED_PORT = int(os.environ.get("RUTINAS_PORT", "8765"))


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
    if already_running(PREFERRED_PORT):
        url = f"http://{HOST}:{PREFERRED_PORT}/"
        print(f"Rutinas ya está abierta. Abriendo {url}")
        webbrowser.open(url)
        return

    from engine.platform_utils import enable_dpi_awareness

    enable_dpi_awareness()

    import django
    from django.core.management import call_command

    django.setup()
    call_command("migrate", interactive=False, verbosity=0)

    from waitress import serve
    from rutinas_project.wsgi import application

    port = free_port(PREFERRED_PORT)
    url = f"http://{HOST}:{port}/"
    if "--no-browser" not in sys.argv and os.environ.get("RUTINAS_NO_BROWSER") != "1":
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    print("=" * 60)
    print("  Rutinas está funcionando")
    print(f"  Abre en tu navegador: {url}")
    print("  No cierres esta ventana mientras uses la aplicación.")
    print("  Para salir: cierra esta ventana o pulsa Ctrl+C.")
    print("=" * 60)
    try:
        serve(application, host=HOST, port=port, threads=8, ident="Rutinas")
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
