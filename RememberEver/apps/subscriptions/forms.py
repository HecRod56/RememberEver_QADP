from decimal import Decimal

from django import forms

from apps.subscriptions.models import Plataforma


class CrearSuscripcionForm(forms.Form):
    plataforma_id = forms.ModelChoiceField(
        queryset=Plataforma.objects.order_by("nombre"),
        error_messages={"invalid_choice": "Selecciona una plataforma válida."},
    )
    costo_mensual = forms.DecimalField(
        max_digits=8,
        decimal_places=2,
        min_value=Decimal("0.00"),
    )
    fecha_cierre_facturacion = forms.DateField()
    activa = forms.BooleanField(required=False)
