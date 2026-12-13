from django.http import JsonResponse


class LocalApiGuardMiddleware:
    """Protege la API local frente a páginas web maliciosas.

    Una web cualquiera que visites podría intentar enviar peticiones a
    http://127.0.0.1 para reproducir rutinas o lanzar programas. Exigimos una
    cabecera propia (los navegadores no permiten enviarla desde otro origen sin
    permiso CORS, que no damos) y que el origen, si existe, sea el nuestro.
    """

    HEADER = "HTTP_X_RUTINAS"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS"):
            if request.META.get(self.HEADER) != "1":
                return JsonResponse({"error": "Petición no autorizada."}, status=403)
            origin = request.META.get("HTTP_ORIGIN")
            if origin:
                host = request.get_host()
                if origin not in (f"http://{host}", f"https://{host}"):
                    return JsonResponse({"error": "Origen no permitido."}, status=403)
        return self.get_response(request)
