from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Plataforma(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    url_web = models.URLField(blank=True, max_length=500)

    def obtener_contenidos_asociados(self) -> list:
        peliculas = list(self.peliculas.all())
        series = list(self.series.all())
        return peliculas + series

    def __str__(self) -> str:
        return self.nombre


class Suscripcion(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="suscripciones",
    )
    plataforma = models.ForeignKey(
        Plataforma,
        on_delete=models.CASCADE,
        related_name="suscripciones",
    )
    costo_mensual = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    fecha_cierre_facturacion = models.DateField()
    activa = models.BooleanField(default=True)

    class Meta:
        unique_together = ("usuario", "plataforma")
        verbose_name = "Suscripción"
        verbose_name_plural = "Suscripciones"

    def renovar(self) -> None:
        self.activa = True
        base_date = max(self.fecha_cierre_facturacion, timezone.localdate())
        self.fecha_cierre_facturacion = base_date + timedelta(days=30)
        self.save(update_fields=["activa", "fecha_cierre_facturacion"])

    def pausar_suscripcion(self) -> None:
        self.activa = False
        self.save(update_fields=["activa"])

    def es_rentable(self, horas_consumidas: float) -> bool:
        if self.costo_mensual <= 0:
            return True
        if horas_consumidas <= 0:
            return False
        costo_por_hora = float(self.costo_mensual) / horas_consumidas
        # Umbral de referencia: rentable si cuesta menos de $30 MXN (o equivalente) por hora vista
        return costo_por_hora <= 30.0

    def __str__(self) -> str:
        estado = "Activa" if self.activa else "Pausada"
        return f"{self.plataforma.nombre} ({estado}) - {self.usuario.email}"