from abc import ABC, abstractmethod
from apps.catalog.models import (
    Episodio,
    EstadoChoices,
    Pelicula,
    RegistroVisualizacion,
    Serie,
)


class TransicionEstadoInvalidaError(Exception):
    """Excepción lanzada cuando se intenta una acción no permitida en el estado actual."""


class EstadoContenido(ABC):
    @abstractmethod
    def iniciar(self, contenido) -> None:
        pass

    @abstractmethod
    def registrar_avance(self, contenido, minutos: int) -> None:
        pass

    @abstractmethod
    def registrar_episodios(self, contenido, cantidad: int) -> None:
        pass

    @abstractmethod
    def finalizar(self, contenido) -> None:
        pass

    @abstractmethod
    def expirar(self, contenido) -> None:
        pass

    def _aplicar_progreso_y_sesion(self, contenido, minutos: int) -> None:
        if minutos <= 0:
            raise ValueError("Los minutos de avance deben ser mayores a cero.")

        if isinstance(contenido, Pelicula):
            contenido.actualizar_progreso(contenido.minutos_vistos + minutos)
        elif isinstance(contenido, Serie):
            episodio_actual = contenido.obtener_episodio_siguiente()
            if episodio_actual:
                episodio_actual.actualizar_progreso(episodio_actual.minutos_vistos + minutos)

        RegistroVisualizacion.registrar_sesion(
            usuario=contenido.usuario,
            contenido=contenido,
            minutos=minutos,
        )

    def _aplicar_episodios_y_sesion(self, contenido, cantidad: int) -> None:
        if not isinstance(contenido, Serie):
            raise ValueError("Solo se pueden registrar episodios para una serie.")
        if cantidad <= 0:
            raise ValueError("La cantidad de episodios debe ser mayor a cero.")

        episodios = list(
            Episodio.objects.filter(
                temporada__serie=contenido,
                completado=False,
            )
            .order_by("temporada__numero_temporada", "numero_episodio")[:cantidad]
        )
        if len(episodios) < cantidad:
            pendientes = len(episodios)
            etiqueta = "episodio pendiente" if pendientes == 1 else "episodios pendientes"
            raise ValueError(
                f"Solo quedan {pendientes} {etiqueta} para registrar."
            )

        minutos = sum(episodio.duracion - episodio.minutos_vistos for episodio in episodios)
        if minutos <= 0:
            raise ValueError("Los episodios seleccionados no tienen duración disponible.")

        for episodio in episodios:
            episodio.marcar_como_visto()

        RegistroVisualizacion.registrar_sesion(
            usuario=contenido.usuario,
            contenido=contenido,
            minutos=minutos,
        )


class EstadoPendiente(EstadoContenido):
    def iniciar(self, contenido) -> None:
        contenido.cambiar_estado(EstadoChoices.EN_CURSO)

    def registrar_avance(self, contenido, minutos: int) -> None:
        contenido.cambiar_estado(EstadoChoices.EN_CURSO)
        self._aplicar_progreso_y_sesion(contenido, minutos)
        if contenido.obtener_progreso_global() >= 100.0:
            contenido.cambiar_estado(EstadoChoices.FINALIZADO)

    def registrar_episodios(self, contenido, cantidad: int) -> None:
        self._aplicar_episodios_y_sesion(contenido, cantidad)
        contenido.cambiar_estado(EstadoChoices.EN_CURSO)
        if contenido.obtener_progreso_global() >= 100.0:
            contenido.cambiar_estado(EstadoChoices.FINALIZADO)

    def finalizar(self, contenido) -> None:
        if isinstance(contenido, Pelicula) and contenido.duracion_total > 0:
            contenido.actualizar_progreso(contenido.duracion_total)
        contenido.cambiar_estado(EstadoChoices.FINALIZADO)

    def expirar(self, contenido) -> None:
        contenido.cambiar_estado(EstadoChoices.EXPIRADO)


class EstadoEnCurso(EstadoContenido):
    def iniciar(self, contenido) -> None:
        # Ya está en curso; operación idempotente
        pass

    def registrar_avance(self, contenido, minutos: int) -> None:
        self._aplicar_progreso_y_sesion(contenido, minutos)
        if contenido.obtener_progreso_global() >= 100.0:
            contenido.cambiar_estado(EstadoChoices.FINALIZADO)

    def registrar_episodios(self, contenido, cantidad: int) -> None:
        self._aplicar_episodios_y_sesion(contenido, cantidad)
        if contenido.obtener_progreso_global() >= 100.0:
            contenido.cambiar_estado(EstadoChoices.FINALIZADO)

    def finalizar(self, contenido) -> None:
        if isinstance(contenido, Pelicula) and contenido.duracion_total > 0:
            contenido.actualizar_progreso(contenido.duracion_total)
        contenido.cambiar_estado(EstadoChoices.FINALIZADO)

    def expirar(self, contenido) -> None:
        contenido.cambiar_estado(EstadoChoices.EXPIRADO)


class EstadoFinalizado(EstadoContenido):
    def iniciar(self, contenido) -> None:
        # Permite reiniciar el contenido si el usuario desea volver a verlo
        if isinstance(contenido, Pelicula):
            contenido.actualizar_progreso(0)
        contenido.cambiar_estado(EstadoChoices.EN_CURSO)

    def registrar_avance(self, contenido, minutos: int) -> None:
        raise TransicionEstadoInvalidaError(
            "No se puede registrar avance en un contenido ya finalizado. Reinícialo primero."
        )

    def registrar_episodios(self, contenido, cantidad: int) -> None:
        raise TransicionEstadoInvalidaError(
            "No se pueden registrar episodios en una serie ya finalizada. Reiníciala primero."
        )

    def finalizar(self, contenido) -> None:
        pass

    def expirar(self, contenido) -> None:
        # Si ya se terminó de ver, la expiración de licencia no invalida el historial
        pass


class EstadoExpirado(EstadoContenido):
    def iniciar(self, contenido) -> None:
        raise TransicionEstadoInvalidaError(
            "El contenido ha expirado en su plataforma y no puede iniciarse."
        )

    def registrar_avance(self, contenido, minutos: int) -> None:
        raise TransicionEstadoInvalidaError(
            "No se puede registrar avance: la licencia del contenido ha expirado."
        )

    def registrar_episodios(self, contenido, cantidad: int) -> None:
        raise TransicionEstadoInvalidaError(
            "No se pueden registrar episodios: la licencia del contenido ha expirado."
        )

    def finalizar(self, contenido) -> None:
        raise TransicionEstadoInvalidaError(
            "No se puede finalizar un contenido expirado."
        )

    def expirar(self, contenido) -> None:
        pass


_MAPA_ESTADOS = {
    EstadoChoices.PENDIENTE: EstadoPendiente,
    EstadoChoices.EN_CURSO: EstadoEnCurso,
    EstadoChoices.FINALIZADO: EstadoFinalizado,
    EstadoChoices.EXPIRADO: EstadoExpirado,
}


def obtener_instancia_estado(codigo_estado: str) -> EstadoContenido:
    clase_estado = _MAPA_ESTADOS.get(codigo_estado)
    if not clase_estado:
        raise ValueError(f"Código de estado desconocido: {codigo_estado}")
    return clase_estado()