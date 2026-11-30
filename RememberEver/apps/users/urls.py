from django.urls import path

from apps.users import views


urlpatterns = [
    path(
        "perfil/tiempo-libre/",
        views.actualizar_tiempo_libre,
        name="actualizar_tiempo_libre",
    ),
]
