from django.urls import include, path, re_path

from routines.views import spa_index

urlpatterns = [
    path("api/", include("routines.urls")),
    re_path(r"^(?!api/|assets/).*$", spa_index),
]
