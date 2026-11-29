from abc import ABC, abstractmethod
from datetime import date
from django.utils import timezone
from apps.catalog.models import EstadoChoices, Pelicula, Serie


class IEstrategiaRecomendacion(ABC):
    @abstractmethod
    def ordenar_catalogo(self, lista: list) -> list:
        pass

    @staticmethod
    def _filtrar_pendientes_o_en_curso(lista: list) -> list:
        return [
            item for item in lista
            if item.estado_actual in (EstadoChoices.PENDIENTE, EstadoChoices.EN_CURSO)
        ]

    @staticmethod
    def _calcular_minutos_restantes(contenido) -> int:
        if isinstance(contenido, Pelicula):
            return max(contenido.duracion_total - contenido.minutos_vistos, 0)
        if isinstance(contenido, Serie):
            episodio = contenido.obtener_episodio_siguiente()
            if episodio:
                return max(episodio.duracion - episodio.minutos_vistos, 0)
        return contenido.duracion_total


class EstrategiaPorExpiracion(IEstrategiaRecomendacion):
    """Prioriza contenidos cuya fecha límite de visualización está más próxima."""

    def __init__(self, dias_umbral_urgencia: int = 7):
        self.dias_umbral_urgencia = dias_umbral_urgencia

    def ordenar_catalogo(self, lista: list) -> list:
        activos = self._filtrar_pendientes_o_en_curso(lista)
        hoy = timezone.localdate()

        def clave_ordenamiento(item):
            fecha_limite = item.fecha_limite_visualizacion
            if not fecha_limite:
                # Sin fecha límite van al final
                return (2, date.max)
            dias_restantes = (fecha_limite - hoy).days
            es_urgente = 0 if 0 <= dias_restantes <= self.dias_umbral_urgencia else 1
            return (es_urgente, fecha_limite)

        return sorted(activos, key=clave_ordenamiento)


class EstrategiaPorTiempoDisponible(IEstrategiaRecomendacion):
    """Prioriza contenidos (películas o siguientes episodios) que caben en los minutos libres del usuario."""

    def __init__(self, minutos_disponibles: int):
        if minutos_disponibles < 0:
            raise ValueError("Los minutos disponibles no pueden ser negativos.")
        self.minutos_disponibles = minutos_disponibles

    def ordenar_catalogo(self, lista: list) -> list:
        activos = self._filtrar_pendientes_o_en_curso(lista)

        def clave_ordenamiento(item):
            restantes = self._calcular_minutos_restantes(item)
            cabe_en_tiempo = 0 if restantes <= self.minutos_disponibles else 1
            # Primero los que sí caben, ordenados de mayor aprovechamiento a menor
            return (cabe_en_tiempo, -restantes if cabe_en_tiempo == 0 else restantes)

        return sorted(activos, key=clave_ordenamiento)


class EstrategiaPorSuscripcionActiva(IEstrategiaRecomendacion):
    """Prioriza contenidos alojados en plataformas donde el usuario tiene una suscripción activa."""

    def __init__(self, plataformas_activas_ids: set[int] | None = None):
        self.plataformas_activas_ids = plataformas_activas_ids

    def ordenar_catalogo(self, lista: list) -> list:
        activos = self._filtrar_pendientes_o_en_curso(lista)
        if not activos:
            return []

        if self.plataformas_activas_ids is not None:
            ids_activos = self.plataformas_activas_ids
        else:
            usuario = activos[0].usuario
            ids_activos = set(
                usuario.obtener_suscripciones_activas().values_list("plataforma_id", flat=True)
            )

        return sorted(
            activos,
            key=lambda item: (0 if item.plataforma_id in ids_activos else 1, item.fecha_registro),
        )