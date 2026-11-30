from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.catalog.models import EstadoChoices, Pelicula, Serie
from apps.subscriptions.forms import CrearSuscripcionForm
from apps.subscriptions.models import Plataforma, Suscripcion
from apps.subscriptions.services import AnalizadorSuscripcionesService

PALETA_PLATAFORMAS = [
    "#ff7a45",  # Coral
    "#c4b5fd",  # Lavanda
    "#7dd3c0",  # Menta
    "#93a8d9",  # Azul suave
    "#7b8494",  # Gris pizarra
    "#4b5563",  # Gris oscuro
]


@login_required
def suscripciones(request):
    usuario = request.user
    lista_suscripciones = list(
        usuario.suscripciones.select_related("plataforma").all()
    )
    catalogo_personal = usuario.obtener_catalogo_personal()
    historial = list(usuario.registros_visualizacion.all())

    # 1. Filtrar títulos pendientes o en curso para calcular horas por plataforma
    pendientes = [
        item for item in catalogo_personal
        if item.estado_actual in (EstadoChoices.PENDIENTE, EstadoChoices.EN_CURSO)
    ]

    filas = []
    total_minutos_pendientes = 0

    for sub in lista_suscripciones:
        items_plat = [i for i in pendientes if i.plataforma_id == sub.plataforma_id]
        minutos_plat = 0
        for item in items_plat:
            if isinstance(item, Pelicula):
                minutos_plat += max(item.duracion_total - item.minutos_vistos, 0)
            elif isinstance(item, Serie):
                minutos_plat += item.duracion_total

        horas_pendientes = round(minutos_plat / 60.0, 1)
        total_minutos_pendientes += minutos_plat

        costo = float(sub.costo_mensual)
        puntaje_valor = round(horas_pendientes / costo, 2) if costo > 0 else round(horas_pendientes, 2)

        filas.append({
            "suscripcion": sub,
            "plataforma": sub.plataforma,
            "titulos_count": len(items_plat),
            "horas_pendientes": horas_pendientes,
            "costo_mensual": sub.costo_mensual,
            "puntaje_valor": puntaje_valor,
            "sugerencia": "Suscribir" if puntaje_valor >= 2.0 else "Pausar",
        })

    # Ordenar de mayor a menor puntaje de valor
    filas.sort(key=lambda x: x["puntaje_valor"], reverse=True)

    total_horas = round(total_minutos_pendientes / 60.0, 1)
    max_puntaje = max((f["puntaje_valor"] for f in filas), default=1) or 1
    max_horas = max((f["horas_pendientes"] for f in filas), default=1) or 1

    # Calcular porcentajes visuales y colores para barras
    for idx, fila in enumerate(filas):
        fila["rank"] = f"{idx + 1:02d}"
        fila["color"] = PALETA_PLATAFORMAS[idx % len(PALETA_PLATAFORMAS)]
        fila["pct_puntaje"] = min(100, round((fila["puntaje_valor"] / max_puntaje) * 100))
        fila["pct_barra_horiz"] = min(100, round((fila["horas_pendientes"] / max_horas) * 90))
        fila["pct_segmento"] = (
            round((fila["horas_pendientes"] / total_horas) * 100, 1)
            if total_horas > 0 else 0
        )

    # Plataforma con más horas concentradas
    plataforma_mayor = max(filas, key=lambda x: x["horas_pendientes"], default=None)

    # Servicio recomendado #1 (el de mayor puntaje de valor)
    recomendado = filas[0] if filas else None

    # Ahorro potencial sumando suscripciones activas sugeridas para pausar
    ahorro_potencial = sum(
        (f["costo_mensual"] for f in filas if f["suscripcion"].activa and f["sugerencia"] == "Pausar"),
        Decimal("0.00"),
    )
    conservar_nombres = [f["plataforma"].nombre for f in filas if f["sugerencia"] == "Suscribir"][:3]

    # Sugerencias textuales del servicio de dominio (AnalizadorSuscripcionesService)
    analizador = AnalizadorSuscripcionesService()
    sugerencias_texto = analizador.generar_sugerencias_suscripcion(
        lista_suscripciones, catalogo_personal
    )

    context = {
        "filas": filas,
        "plataformas_disponibles": Plataforma.objects.order_by("nombre"),
        "total_servicios": len(filas),
        "total_horas": total_horas,
        "total_titulos_pendientes": len(pendientes),
        "plataforma_mayor": plataforma_mayor,
        "recomendado": recomendado,
        "ahorro_potencial": ahorro_potencial,
        "conservar_nombres": ", ".join(conservar_nombres),
        "sugerencias_texto": sugerencias_texto,
    }
    return render(request, "subscriptions/suscripciones.html", context)


@login_required
@require_POST
def crear_suscripcion(request):
    form = CrearSuscripcionForm(request.POST)
    if not form.is_valid():
        errores = " ".join(
            error
            for errores_campo in form.errors.values()
            for error in errores_campo
        )
        messages.error(request, f"No se pudo guardar la suscripción: {errores}")
        return redirect("suscripciones")

    datos = form.cleaned_data
    suscripcion, creada = Suscripcion.objects.update_or_create(
        usuario=request.user,
        plataforma=datos["plataforma_id"],
        defaults={
            "costo_mensual": datos["costo_mensual"],
            "fecha_cierre_facturacion": datos["fecha_cierre_facturacion"],
            "activa": datos["activa"],
        },
    )
    accion = "registrada" if creada else "actualizada"
    messages.success(
        request,
        f"Suscripción a {suscripcion.plataforma.nombre} {accion}.",
    )
    return redirect("suscripciones")


@login_required
@require_POST
def editar_suscripcion(request, suscripcion_id):
    suscripcion = get_object_or_404(
        Suscripcion,
        id=suscripcion_id,
        usuario=request.user,
    )
    form = CrearSuscripcionForm(request.POST)
    if not form.is_valid():
        errores = " ".join(
            error
            for errores_campo in form.errors.values()
            for error in errores_campo
        )
        messages.error(request, f"No se pudo actualizar la suscripción: {errores}")
        return redirect("suscripciones")

    datos = form.cleaned_data
    plataforma = datos["plataforma_id"]
    existe_duplicada = Suscripcion.objects.filter(
        usuario=request.user,
        plataforma=plataforma,
    ).exclude(pk=suscripcion.pk).exists()
    if existe_duplicada:
        messages.error(
            request,
            f"Ya existe una suscripción a {plataforma.nombre}.",
        )
        return redirect("suscripciones")

    suscripcion.plataforma = plataforma
    suscripcion.costo_mensual = datos["costo_mensual"]
    suscripcion.fecha_cierre_facturacion = datos["fecha_cierre_facturacion"]
    suscripcion.activa = datos["activa"]
    suscripcion.save()
    messages.success(
        request,
        f"Suscripción a {suscripcion.plataforma.nombre} actualizada.",
    )
    return redirect("suscripciones")


@login_required
@require_POST
def eliminar_suscripcion(request, suscripcion_id):
    suscripcion = get_object_or_404(
        Suscripcion,
        id=suscripcion_id,
        usuario=request.user,
    )
    nombre_plataforma = suscripcion.plataforma.nombre
    suscripcion.delete()
    messages.success(request, f"Suscripción a {nombre_plataforma} eliminada.")
    return redirect("suscripciones")


@login_required
@require_POST
def alternar_suscripcion(request, suscripcion_id):
    sub = get_object_or_404(Suscripcion, id=suscripcion_id, usuario=request.user)
    if sub.activa:
        sub.pausar_suscripcion()
        messages.info(request, f"Suscripción a {sub.plataforma.nombre} pausada.")
    else:
        sub.renovar()
        messages.success(request, f"Suscripción a {sub.plataforma.nombre} activada.")
    return redirect("suscripciones")