from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Notificacion, Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    list_display = (
        "email",
        "username",
        "tiempo_libre_semanal",
        "is_active",
        "is_staff",
    )
    list_filter = ("is_active", "is_staff", "is_superuser")
    search_fields = ("email", "username", "first_name", "last_name")


@admin.register(Notificacion)
class NotificacionAdmin(admin.ModelAdmin):
    list_display = ("usuario", "mensaje", "fecha_generacion", "leida")
    list_filter = ("leida", "fecha_generacion")
    search_fields = ("usuario__email", "mensaje")
