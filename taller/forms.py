from django import forms
from django.forms import inlineformset_factory

from .models import (Cliente, Factura, OrdenServicio, Presupuesto, Promocion, RenglonOrden, RenglonPresupuesto,
                     ServicioCatalogo, TipoServicio, Vehiculo)


class ClienteForm(forms.ModelForm):
    class Meta:
        model = Cliente
        exclude = ["fecha_consentimiento", "creado"]
        widgets = {"notas": forms.Textarea(attrs={"rows": 3})}


class VehiculoForm(forms.ModelForm):
    class Meta:
        model = Vehiculo
        exclude = ["creado", "fecha_kilometraje"]
        widgets = {"notas": forms.Textarea(attrs={"rows": 3})}


class OrdenForm(forms.ModelForm):
    servicios = forms.ModelMultipleChoiceField(
        queryset=TipoServicio.objects.filter(activo=True), required=False,
        widget=forms.CheckboxSelectMultiple, label="Servicios programados realizados")

    class Meta:
        model = OrdenServicio
        fields = ["fecha_entrada", "kilometraje_entrada", "tecnico", "estatus", "queja_cliente", "diagnostico",
                  "trabajo_realizado", "recomendaciones", "servicios", "aplicar_descuento_recurrente"]
        widgets = {
            "fecha_entrada": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "queja_cliente": forms.Textarea(attrs={"rows": 2}),
            "diagnostico": forms.Textarea(attrs={"rows": 2}),
            "trabajo_realizado": forms.Textarea(attrs={"rows": 2}),
            "recomendaciones": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # El estatus "facturada" solo se alcanza con el botón Facturar.
        self.fields["estatus"].choices = [c for c in OrdenServicio.ESTATUS if c[0] != OrdenServicio.FACTURADA]


RenglonFormSet = inlineformset_factory(
    OrdenServicio, RenglonOrden,
    fields=["tipo", "descripcion", "numero_parte", "cantidad", "precio_unitario"],
    extra=3, can_delete=True,
    widgets={"cantidad": forms.NumberInput(attrs={"step": "0.01", "style": "width:5em"}),
             "precio_unitario": forms.NumberInput(attrs={"step": "0.01", "style": "width:7em"})},
)


class PresupuestoForm(forms.ModelForm):
    class Meta:
        model = Presupuesto
        fields = ["fecha", "vigencia_dias", "kilometraje", "aplicar_descuento_recurrente", "queja_cliente",
                  "trabajo_propuesto", "notas"]
        widgets = {
            "fecha": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "queja_cliente": forms.Textarea(attrs={"rows": 2}),
            "trabajo_propuesto": forms.Textarea(attrs={"rows": 3}),
            "notas": forms.Textarea(attrs={"rows": 2}),
        }


RenglonPresupuestoFormSet = inlineformset_factory(
    Presupuesto, RenglonPresupuesto,
    fields=["tipo", "descripcion", "numero_parte", "cantidad", "precio_unitario"],
    extra=4, can_delete=True,
    widgets={"cantidad": forms.NumberInput(attrs={"step": "0.01", "style": "width:5em"}),
             "precio_unitario": forms.NumberInput(attrs={"step": "0.01", "style": "width:7em"})},
)


class PagoForm(forms.ModelForm):
    class Meta:
        model = Factura
        fields = ["pagada", "metodo_pago", "fecha_pago"]
        widgets = {"fecha_pago": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
        labels = {"pagada": "Pagada", "metodo_pago": "Método de pago", "fecha_pago": "Fecha de pago"}


class PromocionForm(forms.ModelForm):
    class Meta:
        model = Promocion
        fields = ["titulo", "mensaje", "descuento_pct", "codigo", "vigente_desde", "vigente_hasta",
                  "solo_recurrentes", "activa"]
        widgets = {
            "mensaje": forms.Textarea(attrs={"rows": 4}),
            "vigente_desde": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "vigente_hasta": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }


from django.contrib.auth.forms import SetPasswordForm, UserCreationForm  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402

from .models import Configuracion  # noqa: E402


class ConfiguracionForm(forms.ModelForm):
    class Meta:
        model = Configuracion
        fields = "__all__"
        widgets = {"terminos_factura": forms.Textarea(attrs={"rows": 3})}


class TipoServicioForm(forms.ModelForm):
    class Meta:
        model = TipoServicio
        fields = ["nombre", "descripcion", "intervalo_distancia", "intervalo_meses", "activo"]


class UsuarioForm(UserCreationForm):
    es_administrador = forms.BooleanField(required=False, label="Administrador",
                                          help_text="Puede cambiar la configuración y crear usuarios.")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["username", "first_name", "last_name", "email"]

    def save(self, commit=True):
        u = super().save(commit=False)
        u.is_staff = u.is_superuser = self.cleaned_data["es_administrador"]
        if commit:
            u.save()
        return u


class ClaveForm(SetPasswordForm):
    pass


class ServicioCatalogoForm(forms.ModelForm):
    class Meta:
        model = ServicioCatalogo
        fields = ["categoria", "nombre", "nombre_en", "precio_mano_obra", "precio_partes", "tipo_servicio", "notas",
                  "activo"]
        widgets = {"precio_mano_obra": forms.NumberInput(attrs={"step": "0.01", "min": "0"}),
                   "precio_partes": forms.NumberInput(attrs={"step": "0.01", "min": "0"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tipo_servicio"].empty_label = "— Ninguno —"
        self.fields["tipo_servicio"].required = False

    def clean(self):
        datos = super().clean()
        for campo in ("precio_mano_obra", "precio_partes"):
            if datos.get(campo) is not None and datos[campo] < 0:
                self.add_error(campo, "No puede ser negativo.")
        return datos
