from django.urls import path

from apps.users import views


urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("registro/", views.registro_view, name="registro"),
    path("logout/", views.logout_view, name="logout"),
    path(
        "perfil/tiempo-libre/",
        views.actualizar_tiempo_libre,
        name="actualizar_tiempo_libre",
    ),
]
