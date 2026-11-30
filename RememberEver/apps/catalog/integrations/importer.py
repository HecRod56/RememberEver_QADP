from django.db import transaction
from apps.catalog.integrations.streaming_client import (
    MovieOfTheNightClient,
    StreamingClientError,
)
from apps.catalog.integrations.tmdb_client import TMDBClient
from apps.catalog.models import Pelicula, Serie
from apps.subscriptions.models import Plataforma


class ImportadorContenidoService:
    """Fachada que combina TMDB + Movie of the Night para registrar títulos reales."""

    def __init__(
        self,
        tmdb_client: TMDBClient | None = None,
        streaming_client: MovieOfTheNightClient | None = None,
    ):
        self.tmdb = tmdb_client or TMDBClient()
        self.streaming = streaming_client or MovieOfTheNightClient()

    @transaction.atomic
    def importar_desde_tmdb(
        self,
        usuario,
        tmdb_id: int,
        tipo: str,
        plataforma_fallback: Plataforma | None = None,
    ):
        # 1. Obtener disponibilidad y fecha de expiración desde Movie of the Night
        try:
            opciones = self.streaming.obtener_disponibilidad(tmdb_id, tipo)
        except StreamingClientError:
            opciones = []

        if opciones:
            elegida = opciones[0]
            plataforma, _ = Plataforma.objects.get_or_create(
                nombre=elegida["plataforma_nombre"],
                defaults={"url_web": elegida["url_web"]},
            )
            fecha_limite = elegida["fecha_limite_visualizacion"]
        elif plataforma_fallback:
            plataforma = plataforma_fallback
            fecha_limite = None
        else:
            plataforma, _ = Plataforma.objects.get_or_create(nombre="Sin plataforma")
            fecha_limite = None

        # 2. Obtener metadatos y crear la entidad correspondiente
        if tipo == "pelicula":
            detalle = self.tmdb.obtener_detalle_pelicula(tmdb_id)
            return Pelicula.objects.create(
                usuario=usuario,
                plataforma=plataforma,
                tmdb_id=tmdb_id,
                titulo=detalle["titulo"],
                duracion_total=detalle["duracion_total"],
                poster_url=detalle["poster_url"],
                fecha_limite_visualizacion=fecha_limite,
            )

        detalle = self.tmdb.obtener_detalle_serie(tmdb_id)
        serie = Serie.objects.create(
            usuario=usuario,
            plataforma=plataforma,
            tmdb_id=tmdb_id,
            titulo=detalle["titulo"],
            duracion_total=detalle["duracion_total"],
            total_temporadas=detalle["total_temporadas"],
            poster_url=detalle["poster_url"],
            fecha_limite_visualizacion=fecha_limite,
        )
        for temp_data in detalle["temporadas"]:
            temporada = serie.agregar_temporada(
                numero_temporada=temp_data["numero"],
                titulo=temp_data["titulo"],
            )
            for num_ep in range(1, temp_data["episodios"] + 1):
                temporada.agregar_episodio(
                    numero_episodio=num_ep,
                    titulo=f"Episodio {num_ep}",
                    duracion=45,
                )
        return serie