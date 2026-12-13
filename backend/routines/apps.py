from django.apps import AppConfig


class RoutinesConfig(AppConfig):
    name = "routines"
    verbose_name = "Rutinas"

    def ready(self):
        from engine.platform_utils import enable_dpi_awareness

        enable_dpi_awareness()
