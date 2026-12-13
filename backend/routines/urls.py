from django.urls import path

from . import views

urlpatterns = [
    path("system", views.system),
    path("status", views.status),
    path("settings", views.app_settings),
    path("routines", views.routines),
    path("routines/import", views.routine_import),
    path("routines/<int:pk>", views.routine_detail),
    path("routines/<int:pk>/duplicate", views.routine_duplicate),
    path("routines/<int:pk>/export", views.routine_export),
    path("routines/<int:pk>/play", views.play),
    path("runs", views.runs),
    path("record/start", views.record_start),
    path("record/stop", views.record_stop),
    path("record/cancel", views.record_cancel),
    path("play/stop", views.play_stop),
    path("hotkeys/pause", views.hotkeys_pause),
    path("shutdown", views.shutdown),
]
