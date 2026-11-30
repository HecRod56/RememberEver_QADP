from datetime import timedelta
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone
from apps.catalog.models import EstadoChoices
from apps.catalog.patterns.strategy import (
    EstrategiaPorExpiracion,
    EstrategiaPorSuscripcionActiva,
    EstrategiaPorTiempoDisponible,
)
from apps.catalog.services import CatalogoService, EstadisticasService
from apps.subscriptions.models import Plataforma


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "core/home.html")


@login_required
def dashboard(request):
    usuario = request.user
    catalogo_personal = usuario.obtener_catalogo_personal()
    historial = list(usuario.registros_visualizacion.all())

    # 1. Métricas superiores del Dashboard
    en_progreso = [
        item for item in catalogo_personal
        if item.estado_actual == EstadoChoices.EN_CURSO
    ]
    en_lista = [
        item for item in catalogo_personal
        if item.estado_actual == EstadoChoices.PENDIENTE
    ]

    hoy = timezone.localdate()
    inicio_mes = hoy.replace(day=1)
    stats_service = EstadisticasService()
    horas_mes = stats_service.calcular_horas_consumidas(historial, inicio_mes, hoy)

    # 2. Selección dinámica del Patrón Strategy desde el filtro de la vista
    criterio = request.GET.get("estrategia", "expiracion")
    if criterio == "tiempo":
        estrategia = EstrategiaPorTiempoDisponible(usuario.tiempo_libre_semanal or 120)
    elif criterio == "suscripcion":
        estrategia = EstrategiaPorSuscripcionActiva()
    else:
        estrategia = EstrategiaPorExpiracion(dias_umbral_urgencia=7)

    catalogo_service = CatalogoService(
        contenido=catalogo_personal,
        estrategia_actual=estrategia,
    )
    priorizados = catalogo_service.obtener_catalogo_priorizado()[:6]

    notificaciones_no_leidas = usuario.notificaciones.filter(leida=False).exists()

    context = {
        "en_progreso": en_progreso,
        "count_en_progreso": len(en_progreso),
        "count_en_lista": len(en_lista),
        "horas_mes": horas_mes,
        "priorizados": priorizados,
        "plataformas_disponibles": Plataforma.objects.order_by("nombre"),
        "estrategia_actual": criterio,
        "notificaciones_no_leidas": notificaciones_no_leidas,
    }
    return render(request, "core/dashboard.html", context)