from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from apps.catalog.models import EstadoChoices
from apps.users.models import Notificacion


class NotificadorExpiracion:
    """Observer encargado de vigilar vencimientos próximos y generar alertas preventivas."""

    def __init__(self, dias_anticipacion: int = 7):
        if dias_anticipacion < 1:
            raise ValueError("Los días de anticipación deben ser al menos 1.")
        self.dias_anticipacion = dias_anticipacion

    def evaluar_vencimientos(self, catalogo: list) -> list[Notificacion]:
        """
        Evalúa una lista de contenidos audiovisuales y genera notificaciones
        para aquellos pendientes o en curso que estén próximos a expirar.
        """
        notificaciones_generadas: list[Notificacion] = []
        hoy = timezone.localdate()

        for contenido in catalogo:
            if contenido.estado_actual not in (
                EstadoChoices.PENDIENTE,
                EstadoChoices.EN_CURSO,
            ):
                continue

            if not contenido.esta_proximo_a_vencer(dias_umbral=self.dias_anticipacion):
                continue

            dias_restantes = (contenido.fecha_limite_visualizacion - hoy).days
            texto_dias = (
                "hoy mismo"
                if dias_restantes == 0
                else f"en {dias_restantes} día(s)"
            )
            mensaje = (
                f"¡Alerta de vencimiento! '{contenido.titulo}' en "
                f"{contenido.plataforma.nombre} expira {texto_dias} "
                f"({contenido.fecha_limite_visualizacion:%d/%m/%Y})."
            )

            content_type = ContentType.objects.get_for_model(contenido)
            ya_notificado_hoy = Notificacion.objects.filter(
                usuario=contenido.usuario,
                content_type=content_type,
                object_id=contenido.id,
                fecha_generacion__date=hoy,
            ).exists()

            if not ya_notificado_hoy:
                notificacion = Notificacion(
                    usuario=contenido.usuario,
                    mensaje=mensaje,
                    content_type=content_type,
                    object_id=contenido.id,
                )
                self.enviar_alerta_preventiva(notificacion)
                notificaciones_generadas.append(notificacion)

        return notificaciones_generadas

    def enviar_alerta_preventiva(self, notificacion: Notificacion) -> None:
        """Persiste la notificación en el buzón del usuario (extensible a email/push)."""
        notificacion.save()