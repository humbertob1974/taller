from django.contrib import admin

from .models import (Cliente, Configuracion, Factura, Mensaje, OrdenServicio, Promocion, Recordatorio,
                     RenglonOrden, TipoServicio, Vehiculo)


@admin.register(Configuracion)
class ConfiguracionAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Datos del taller (aparecen en la factura)", {"fields": ["nombre_taller", "direccion", "telefono", "correo",
                                                                   "sitio_web", "permiso_sales_tax", "terminos_factura"]}),
        ("Impuestos", {"fields": ["tasa_sales_tax", "gravar_mano_obra"]}),
        ("Clientes recurrentes", {"fields": ["recurrente_min_ordenes", "recurrente_meses", "descuento_recurrente_pct"]}),
        ("Recordatorios", {"fields": ["unidad_distancia", "dias_anticipacion_recordatorio"]}),
    ]

    def has_add_permission(self, request):
        return not Configuracion.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class VehiculoInline(admin.TabularInline):
    model = Vehiculo
    extra = 0
    fields = ["vin", "marca", "modelo", "anio", "placas", "kilometraje", "activo"]


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ["nombre_completo", "telefono", "correo", "acepta_promociones"]
    search_fields = ["nombre", "apellidos", "telefono", "correo", "vehiculos__vin"]
    list_filter = ["acepta_promociones", "acepta_sms", "acepta_whatsapp"]
    inlines = [VehiculoInline]


@admin.register(Vehiculo)
class VehiculoAdmin(admin.ModelAdmin):
    list_display = ["__str__", "vin", "cliente", "kilometraje", "activo"]
    search_fields = ["vin", "placas", "modelo", "cliente__nombre", "cliente__apellidos"]
    list_filter = ["marca", "activo"]


@admin.register(TipoServicio)
class TipoServicioAdmin(admin.ModelAdmin):
    list_display = ["nombre", "intervalo_distancia", "intervalo_meses", "activo"]
    list_editable = ["intervalo_distancia", "intervalo_meses", "activo"]


class RenglonInline(admin.TabularInline):
    model = RenglonOrden
    extra = 0


@admin.register(OrdenServicio)
class OrdenAdmin(admin.ModelAdmin):
    list_display = ["folio", "fecha_entrada", "vehiculo", "estatus"]
    list_filter = ["estatus"]
    inlines = [RenglonInline]


@admin.register(Factura)
class FacturaAdmin(admin.ModelAdmin):
    list_display = ["folio", "fecha", "orden", "total", "pagada"]
    list_filter = ["pagada", "fecha"]
    readonly_fields = ["orden", "subtotal_partes", "subtotal_mano_obra", "subtotal_consumibles", "descuento",
                       "base_gravable", "tasa_impuesto", "impuesto", "total"]


admin.site.register(Recordatorio)
admin.site.register(Promocion)


@admin.register(Mensaje)
class MensajeAdmin(admin.ModelAdmin):
    list_display = ["creado", "cliente", "canal", "tipo", "estatus"]
    list_filter = ["canal", "tipo", "estatus"]


from .models import Presupuesto, RenglonPresupuesto  # noqa: E402


class RenglonPresupuestoInline(admin.TabularInline):
    model = RenglonPresupuesto
    extra = 0


@admin.register(Presupuesto)
class PresupuestoAdmin(admin.ModelAdmin):
    list_display = ["folio", "fecha", "vehiculo", "estatus"]
    list_filter = ["estatus"]
    inlines = [RenglonPresupuestoInline]
