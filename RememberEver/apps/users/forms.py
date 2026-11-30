from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm


class RegistroUsuarioForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "email", "tiempo_libre_semanal")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "modal-input"

        self.fields["username"].label = "Nombre de usuario"
        self.fields["email"].widget.attrs.update(
            {"type": "email", "autocomplete": "email"}
        )
        self.fields["email"].label = "Correo electrónico"
        self.fields["tiempo_libre_semanal"].label = (
            "Minutos de tiempo libre por semana"
        )
        self.fields["tiempo_libre_semanal"].widget.attrs.update(
            {"min": "0", "step": "1"}
        )
        self.fields["password1"].label = "Contraseña"
        self.fields["password2"].label = "Confirmar contraseña"


class TiempoLibreSemanalForm(forms.Form):
    tiempo_libre_semanal = forms.IntegerField(min_value=0)
