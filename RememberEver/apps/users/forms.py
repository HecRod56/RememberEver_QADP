from django import forms


class TiempoLibreSemanalForm(forms.Form):
    tiempo_libre_semanal = forms.IntegerField(min_value=0)
