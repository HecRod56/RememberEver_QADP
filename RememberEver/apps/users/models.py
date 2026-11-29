from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.validators import MinValueValidator
from django.db import models


class Usuario(AbstractUser):
    email = models.EmailField(unique=True)
    tiempo_libre_semanal = models.PositiveIntegerField(
        default=0,
        help_text="Tiempo libre semanal disponible en minutos",
        validators=[MinValueValidator(0)],
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    def actualizar_tiempo_libre(self, minutos: int) -> None:
        if minutos < 0:
            raise ValueError("El tiempo libre no puede ser negativo.")
        self.tiempo_libre_semanal = minutos
        self.save(update_fields=["tiempo_libre_semanal"])

    def obtener_suscripciones_activas(self):
        return self.suscripciones.filter(activa=True).select_related("plataforma")

    def obtener_catalogo_personal(self) -> list:
        peliculas = list(self.peliculas.select_related("plataforma").all())
        series = list(self.series.select_related("plataforma").all())
        return peliculas + series

    def __str__(self) -> str:
        return self.email


class Notificacion(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notificaciones",
    )
    mensaje = models.TextField()
    fecha_generacion = models.DateTimeField(auto_now_add=True)
    leida = models.BooleanField(default=False)

    # Relación polimórfica hacia Pelicula o Serie (ContenidoAudiovisual)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    contenido = GenericForeignKey("content_type", "object_id")

    class Meta:
        ordering = ["-fecha_generacion"]
        verbose_name = "Notificación"
        verbose_name_plural = "Notificaciones"

    def marcar_como_leida(self) -> None:
        self.leida = True
        self.save(update_fields=["leida"])

    def __str__(self) -> str:
        return f"Notificación para {self.usuario.email}: {self.mensaje[:40]}"