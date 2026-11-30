from django.urls import path
from . import views

urlpatterns = [
    path("catalogo/", views.catalogo, name="catalogo"),
    path("catalogo/progreso/", views.actualizar_progreso, name="actualizar_progreso"),
    path("catalogo/eliminar/", views.eliminar_contenido, name="eliminar_contenido"),
    path("catalogo/nuevo/", views.crear_contenido, name="crear_contenido"),
    path("api/tmdb/buscar/", views.buscar_tmdb_api, name="buscar_tmdb_api"),
    path("catalogo/importar/", views.importar_titulo_api, name="importar_titulo_api"),
]