import logging
from datetime import datetime, timezone
import requests
from django.conf import settings


logger = logging.getLogger(__name__)


class StreamingClientError(Exception):
    """Error de comunicación con Movie of the Night API."""


class MovieOfTheNightClient:
    BASE_URL = "https://streaming-availability.p.rapidapi.com"
    HOST = "streaming-availability.p.rapidapi.com"

    def __init__(self, api_key: str | None = None, country: str | None = None, timeout: int = 8):
        self.api_key = api_key or settings.RAPIDAPI_KEY
        self.country = (country or settings.STREAMING_COUNTRY).lower()
        self.timeout = timeout

    def _headers(self) -> dict:
        return {
            "X-RapidAPI-Key": self.api_key,
            "X-RapidAPI-Host": self.HOST,
        }

    def obtener_disponibilidad(self, tmdb_id: int, tipo: str) -> list[dict]:
        """
        Consulta las opciones de streaming (suscripción) y fecha de expiración.
        tipo: 'pelicula' | 'serie'
        """
        prefijo = "movie" if tipo == "pelicula" else "tv"
        endpoint = f"{self.BASE_URL}/shows/{prefijo}/{tmdb_id}"

        try:
            response = requests.get(
                endpoint,
                headers=self._headers(),
                params={"country": self.country},
                timeout=self.timeout,
            )
            if response.status_code == 404:
                return []
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as exc:
            raise StreamingClientError(f"Error consultando disponibilidad: {exc}") from exc

        opciones_pais = data.get("streamingOptions", {}).get(self.country, [])
        resultados = []
        vistos = set()

        for opcion in opciones_pais:
            # Filtrar solo modelos incluidos en suscripción (ignorar renta/compra)
            if opcion.get("type") not in ("subscription", "free"):
                continue

            servicio = opcion.get("service", {})
            nombre_servicio = servicio.get("name")
            if not nombre_servicio or nombre_servicio in vistos:
                continue

            vistos.add(nombre_servicio)
            expires_ts = opcion.get("expiresOn")
            fecha_limite = None
            if expires_ts:
                try:
                    # The API may provide Unix timestamps in seconds or milliseconds.
                    if abs(expires_ts) >= 100_000_000_000:
                        expires_ts /= 1000
                    fecha_limite = datetime.fromtimestamp(
                        expires_ts, tz=timezone.utc
                    ).date()
                except (TypeError, ValueError, OSError, OverflowError):
                    logger.warning(
                        "Fecha de expiración inválida para %s: %r",
                        nombre_servicio,
                        expires_ts,
                    )

            resultados.append({
                "plataforma_nombre": nombre_servicio,
                "url_web": opcion.get("link") or servicio.get("homePage") or "",
                "fecha_limite_visualizacion": fecha_limite,
            })

        return resultados