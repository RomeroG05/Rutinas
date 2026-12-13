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
    path("routines/<int:pk>/media", views.routine_media),
    path("routines/<int:pk>/media/frames/<int:n>.jpg", views.routine_frame),
    path("routines/<int:pk>/media/anchor.jpg", views.routine_anchor),
    path("media", views.media_usage),
    path("ai/status", views.ai_status),
    path("ai/keys/<str:name>", views.ai_key),
    path("ai/test", views.ai_test),
    path("ai/connect", views.ai_connect),
    path("runs", views.runs),
    path("record/start", views.record_start),
    path("record/stop", views.record_stop),
    path("record/cancel", views.record_cancel),
    path("play/stop", views.play_stop),
    path("hotkeys/pause", views.hotkeys_pause),
    path("update/check", views.update_check),
    path("update/apply", views.update_apply),
    path("shutdown", views.shutdown),
]
