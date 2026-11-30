from django.contrib import admin
from .models import Episodio, Pelicula, RegistroVisualizacion, Serie, Temporada


@admin.register(Pelicula)
class PeliculaAdmin(admin.ModelAdmin):
    list_display = (
        "titulo",
        "usuario",
        "plataforma",
        "estado_actual",
        "duracion_total",
        "minutos_vistos",
        "fecha_limite_visualizacion",
    )
    list_filter = ("estado_actual", "plataforma", "fecha_limite_visualizacion")
    search_fields = ("titulo", "usuario__email", "plataforma__nombre")


@admin.register(Serie)
class SerieAdmin(admin.ModelAdmin):
    list_display = (
        "titulo",
        "usuario",
        "plataforma",
        "estado_actual",
        "total_temporadas",
        "fecha_limite_visualizacion",
    )
    list_filter = ("estado_actual", "plataforma", "fecha_limite_visualizacion")
    search_fields = ("titulo", "usuario__email", "plataforma__nombre")


@admin.register(Temporada)
class TemporadaAdmin(admin.ModelAdmin):
    list_display = ("serie", "numero_temporada", "titulo")
    list_filter = ("numero_temporada",)
    search_fields = ("titulo", "serie__titulo")


@admin.register(Episodio)
class EpisodioAdmin(admin.ModelAdmin):
    list_display = (
        "titulo",
        "temporada",
        "numero_episodio",
        "duracion",
        "minutos_vistos",
        "completado",
    )
    list_filter = ("completado", "temporada")
    search_fields = ("titulo", "temporada__titulo", "temporada__serie__titulo")


@admin.register(RegistroVisualizacion)
class RegistroVisualizacionAdmin(admin.ModelAdmin):
    list_display = ("usuario", "fecha_hora", "minutos_consumidos", "content_type", "object_id")
    list_filter = ("fecha_hora", "content_type")
    search_fields = ("usuario__email",)
