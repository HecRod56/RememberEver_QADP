from django.contrib import admin
from .models import Plataforma, Suscripcion


@admin.register(Plataforma)
class PlataformaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "url_web")
    list_filter = ()
    search_fields = ("nombre", "url_web")


@admin.register(Suscripcion)
class SuscripcionAdmin(admin.ModelAdmin):
    list_display = (
        "usuario",
        "plataforma",
        "costo_mensual",
        "fecha_cierre_facturacion",
        "activa",
    )
    list_filter = ("activa", "plataforma", "fecha_cierre_facturacion")
    search_fields = ("usuario__email", "usuario__username", "plataforma__nombre")
