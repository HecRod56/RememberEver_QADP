from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST
from apps.catalog.models import EstadoChoices, Pelicula, Serie
from apps.catalog.patterns.state import TransicionEstadoInvalidaError
from apps.subscriptions.models import Plataforma
from django.http import JsonResponse
from apps.catalog.integrations.importer import ImportadorContenidoService
from apps.catalog.integrations.tmdb_client import TMDBClient, TMDBClientError

@login_required
@require_POST
def actualizar_progreso(request):
    """Endpoint que recibe el POST del modal compartido o del botón rápido '+1 Ep'."""
    tipo = request.POST.get("tipo_contenido")
    contenido_id = request.POST.get("contenido_id")
    nuevo_estado = request.POST.get("estado_actual")
    minutos_avance = int(request.POST.get("minutos_avance") or 0)
    episodios_avance = int(request.POST.get("episodios_avance") or 0)

    modelo = Pelicula if tipo == "pelicula" else Serie
    contenido = get_object_or_404(modelo, id=contenido_id, usuario=request.user)

    cambios_metadata = {}
    if "plataforma_id" in request.POST:
        cambios_metadata["plataforma"] = get_object_or_404(
            Plataforma,
            id=request.POST.get("plataforma_id"),
        )
    if "fecha_limite_visualizacion" in request.POST:
        valor_fecha = request.POST.get("fecha_limite_visualizacion", "").strip()
        fecha_limite = parse_date(valor_fecha) if valor_fecha else None
        if valor_fecha and fecha_limite is None:
            messages.error(request, "La fecha límite de visualización no es válida.")
            return redirect(request.META.get("HTTP_REFERER", "dashboard"))
        cambios_metadata["fecha_limite_visualizacion"] = fecha_limite

    try:
        # Ejecución polimórfica mediante el Patrón State
        if episodios_avance > 0:
            if not isinstance(contenido, Serie):
                raise ValueError("Solo se pueden registrar episodios para una serie.")
            contenido.estado.registrar_episodios(contenido, episodios_avance)
        elif minutos_avance > 0:
            contenido.estado.registrar_avance(contenido, minutos_avance)
        elif nuevo_estado == EstadoChoices.EN_CURSO:
            contenido.estado.iniciar(contenido)
        elif nuevo_estado == EstadoChoices.FINALIZADO:
            contenido.estado.finalizar(contenido)
        elif nuevo_estado == EstadoChoices.EXPIRADO:
            contenido.estado.expirar(contenido)
        elif nuevo_estado == EstadoChoices.PENDIENTE:
            contenido.cambiar_estado(EstadoChoices.PENDIENTE)

        if cambios_metadata:
            for campo, valor in cambios_metadata.items():
                setattr(contenido, campo, valor)
            contenido.save(update_fields=list(cambios_metadata))

        messages.success(request, f"Progreso de '{contenido.titulo}' actualizado.")
    except (TransicionEstadoInvalidaError, ValueError) as exc:
        messages.error(request, str(exc))

    return redirect(request.META.get("HTTP_REFERER", "dashboard"))


@login_required
@require_POST
def eliminar_contenido(request):
    modelos = {"pelicula": Pelicula, "serie": Serie}
    tipo = request.POST.get("tipo_contenido")
    modelo = modelos.get(tipo)
    if modelo is None:
        messages.error(request, "El tipo de contenido no es válido.")
        return redirect("catalogo")

    contenido = get_object_or_404(
        modelo,
        id=request.POST.get("contenido_id"),
        usuario=request.user,
    )
    titulo = contenido.titulo
    contenido.delete()
    messages.success(request, f"'{titulo}' se eliminó de tu biblioteca.")
    return redirect("catalogo")


@login_required
def catalogo(request):
    usuario = request.user
    todos_items = usuario.obtener_catalogo_personal()

    # Contadores globales para pestañas y barra lateral
    total_count = len(todos_items)
    series_count = sum(1 for i in todos_items if isinstance(i, Serie))
    peliculas_count = sum(1 for i in todos_items if isinstance(i, Pelicula))

    count_viendo = sum(1 for i in todos_items if i.estado_actual == EstadoChoices.EN_CURSO)
    count_pendiente = sum(1 for i in todos_items if i.estado_actual == EstadoChoices.PENDIENTE)
    count_completado = sum(1 for i in todos_items if i.estado_actual == EstadoChoices.FINALIZADO)

    plataformas_con_conteo = []
    for plat in Plataforma.objects.all():
        conteo = sum(1 for i in todos_items if i.plataforma_id == plat.id)
        plataformas_con_conteo.append({"plataforma": plat, "count": conteo})

    # Parámetros de filtrado
    query = request.GET.get("q", "").strip().lower()
    tipo_filtro = request.GET.get("tipo", "")          # 'serie' | 'pelicula'
    estado_filtro = request.GET.get("estado", "")      # 'EN_CURSO' | 'PENDIENTE' | 'FINALIZADO'
    plataforma_id = request.GET.get("plataforma", "")
    orden = request.GET.get("orden", "recientes")

    items = list(todos_items)

    if query:
        items = [i for i in items if query in i.titulo.lower() or query in i.plataforma.nombre.lower()]
    if tipo_filtro == "serie":
        items = [i for i in items if isinstance(i, Serie)]
    elif tipo_filtro == "pelicula":
        items = [i for i in items if isinstance(i, Pelicula)]
    if estado_filtro:
        items = [i for i in items if i.estado_actual == estado_filtro]
    if plataforma_id:
        items = [i for i in items if str(i.plataforma_id) == plataforma_id]

    # Ordenamiento
    if orden == "progreso":
        items.sort(key=lambda x: x.obtener_progreso_global(), reverse=True)
    elif orden == "titulo":
        items.sort(key=lambda x: x.titulo.lower())
    else:
        items.sort(key=lambda x: x.fecha_registro, reverse=True)

    context = {
        "items": items,
        "plataformas_disponibles": Plataforma.objects.order_by("nombre"),
        "total_count": total_count,
        "series_count": series_count,
        "peliculas_count": peliculas_count,
        "count_viendo": count_viendo,
        "count_pendiente": count_pendiente,
        "count_completado": count_completado,
        "plataformas_con_conteo": plataformas_con_conteo,
        "filtro_tipo": tipo_filtro,
        "filtro_estado": estado_filtro,
        "filtro_plataforma": plataforma_id,
        "orden_actual": orden,
    }
    return render(request, "catalog/catalogo.html", context)


@login_required
@require_POST
def crear_contenido(request):
    """Crea una nueva Pelicula o Serie desde el modal '+ Agregar título'."""
    tipo = request.POST.get("tipo")
    titulo = request.POST.get("titulo", "").strip()
    plataforma_id = request.POST.get("plataforma_id")
    duracion_total = int(request.POST.get("duracion_total") or 0)
    fecha_limite = request.POST.get("fecha_limite") or None

    if not titulo or not plataforma_id:
        messages.error(request, "El título y la plataforma son obligatorios.")
        return redirect("catalogo")

    plataforma = get_object_or_404(Plataforma, id=plataforma_id)

    if tipo == "serie":
        total_temporadas = int(request.POST.get("total_temporadas") or 1)
        serie = Serie.objects.create(
            usuario=request.user,
            plataforma=plataforma,
            titulo=titulo,
            duracion_total=duracion_total,
            total_temporadas=total_temporadas,
            fecha_limite_visualizacion=fecha_limite,
        )
        # Crea automáticamente la Temporada 1 para que pueda registrar episodios de inmediato
        serie.agregar_temporada(numero_temporada=1, titulo="Temporada 1")
    else:
        Pelicula.objects.create(
            usuario=request.user,
            plataforma=plataforma,
            titulo=titulo,
            duracion_total=duracion_total,
            fecha_limite_visualizacion=fecha_limite,
        )

    messages.success(request, f"'{titulo}' se agregó a tu biblioteca.")
    return redirect("catalogo")

@login_required
def buscar_tmdb_api(request):
    """Endpoint AJAX para autocompletar títulos desde TMDB en el modal."""
    query = request.GET.get("q", "").strip()
    if len(query) < 2:
        return JsonResponse({"resultados": []})

    try:
        resultados = TMDBClient().buscar_contenido(query)[:6]
        return JsonResponse({"resultados": resultados})
    except TMDBClientError as exc:
        return JsonResponse({"error": str(exc)}, status=502)


@login_required
@require_POST
def importar_titulo_api(request):
    """Importa un título seleccionado desde TMDB + Movie of the Night."""
    tmdb_id = int(request.POST.get("tmdb_id"))
    tipo = request.POST.get("tipo", "pelicula")

    importador = ImportadorContenidoService()
    contenido = importador.importar_desde_tmdb(
        usuario=request.user,
        tmdb_id=tmdb_id,
        tipo=tipo,
    )
    messages.success(
        request,
        f"'{contenido.titulo}' importado en {contenido.plataforma.nombre}.",
    )
    return redirect("catalogo")