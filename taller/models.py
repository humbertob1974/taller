import secrets
import uuid
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone

CENTAVO = Decimal("0.01")


def redondear(valor):
    return Decimal(valor).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def sumar_meses(fecha, meses):
    mes = fecha.month - 1 + meses
    anio = fecha.year + mes // 12
    mes = mes % 12 + 1
    dias_mes = [31, 29 if anio % 4 == 0 and (anio % 100 != 0 or anio % 400 == 0) else 28,
                31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return date(anio, mes, min(fecha.day, dias_mes[mes - 1]))


# ---------------------------------------------------------------------------
# Configuración del taller (un solo registro)
# ---------------------------------------------------------------------------
class Configuracion(models.Model):
    nombre_taller = models.CharField("Nombre del taller", max_length=120, default="22 ELEVEN BAVARIAN MOTORWORKS")
    direccion = models.CharField("Dirección", max_length=250, blank=True, default="Laredo, TX")
    telefono = models.CharField("Teléfono", max_length=30, blank=True)
    correo = models.EmailField(blank=True)
    sitio_web = models.CharField("Sitio web", max_length=120, blank=True)
    permiso_sales_tax = models.CharField("Texas sales tax permit", max_length=40, blank=True)
    tasa_sales_tax = models.DecimalField("Tasa de sales tax (%)", max_digits=5, decimal_places=3,
                                         default=Decimal("8.250"))
    gravar_mano_obra = models.BooleanField(
        "Cobrar tax sobre mano de obra", default=False,
        help_text="En Texas la mano de obra de reparación de vehículos no paga sales tax si se separa en la factura.")
    unidad_distancia = models.CharField("Unidad de distancia", max_length=2, choices=[("mi", "Millas"), ("km", "Kilómetros")], default="mi")
    recurrente_min_ordenes = models.PositiveSmallIntegerField(
        "Órdenes facturadas para ser recurrente", default=2)
    recurrente_meses = models.PositiveSmallIntegerField("Ventana en meses", default=12)
    descuento_recurrente_pct = models.DecimalField(
        "Descuento recurrente sobre mano de obra (%)", max_digits=5, decimal_places=2, default=Decimal("10"))
    comision_tarjeta_pct = models.DecimalField(
        "Comisión por pago con tarjeta (%)", max_digits=5, decimal_places=2, default=Decimal("5"),
        help_text="Se suma automáticamente a la factura cuando el método de pago es tarjeta. 0 = sin comisión.")
    dias_anticipacion_recordatorio = models.PositiveSmallIntegerField(
        "Avisar con cuántos días de anticipación", default=7)
    terminos_factura = models.TextField(
        "Términos y garantía (pie de factura, en inglés)", blank=True,
        default="Labor warranty: 12 months or 12,000 miles. Thank you for your business!")

    class Meta:
        verbose_name = "configuración"
        verbose_name_plural = "configuración"

    def __str__(self):
        return self.nombre_taller

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def actual(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


# ---------------------------------------------------------------------------
# Clientes y vehículos
# ---------------------------------------------------------------------------
class Cliente(models.Model):
    IDIOMAS = [("es", "Español"), ("en", "Inglés")]
    nombre = models.CharField(max_length=80)
    apellidos = models.CharField(max_length=120, blank=True)
    empresa = models.CharField(max_length=120, blank=True)
    telefono = models.CharField("Teléfono celular", max_length=30, blank=True,
                                help_text="Formato internacional, ej. +19565551234")
    whatsapp = models.CharField("WhatsApp", max_length=30, blank=True, help_text="Vacío = mismo que el celular")
    correo = models.EmailField(blank=True)
    direccion = models.CharField("Dirección", max_length=250, blank=True)
    idioma = models.CharField(max_length=2, choices=IDIOMAS, default="es")
    acepta_correo = models.BooleanField("Acepta correos", default=True)
    acepta_sms = models.BooleanField("Acepta SMS", default=False)
    acepta_whatsapp = models.BooleanField("Acepta WhatsApp", default=False)
    acepta_promociones = models.BooleanField("Acepta promociones", default=False,
                                             help_text="Consentimiento para mensajes de marketing.")
    fecha_consentimiento = models.DateTimeField(null=True, blank=True)
    notas = models.TextField(blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nombre", "apellidos"]

    def __str__(self):
        return self.nombre_completo

    @property
    def nombre_completo(self):
        return f"{self.nombre} {self.apellidos}".strip()

    @property
    def numero_whatsapp(self):
        return self.whatsapp or self.telefono

    def get_absolute_url(self):
        return reverse("cliente_detalle", args=[self.pk])

    def save(self, *args, **kwargs):
        if (self.acepta_sms or self.acepta_whatsapp or self.acepta_promociones) and not self.fecha_consentimiento:
            self.fecha_consentimiento = timezone.now()
        super().save(*args, **kwargs)

    def ordenes_facturadas_recientes(self, hoy=None):
        conf = Configuracion.actual()
        hoy = hoy or timezone.localdate()
        desde = sumar_meses(hoy, -conf.recurrente_meses)
        return Factura.objects.filter(orden__vehiculo__cliente=self, fecha__gte=desde).count()

    def es_recurrente(self, hoy=None):
        conf = Configuracion.actual()
        return self.ordenes_facturadas_recientes(hoy) >= conf.recurrente_min_ordenes

    def canales_permitidos(self, marketing=False):
        canales = []
        if marketing and not self.acepta_promociones:
            return canales
        if self.acepta_correo and self.correo:
            canales.append("correo")
        if self.acepta_sms and self.telefono:
            canales.append("sms")
        if self.acepta_whatsapp and self.numero_whatsapp:
            canales.append("whatsapp")
        return canales


VIN_CARACTERES = set("ABCDEFGHJKLMNPRSTUVWXYZ0123456789")


def validar_vin(valor):
    vin = valor.upper()
    if len(vin) != 17:
        raise ValidationError("El VIN debe tener 17 caracteres.")
    if not set(vin) <= VIN_CARACTERES:
        raise ValidationError("El VIN no puede contener las letras I, O ni Q, ni símbolos.")


def nuevo_token_qr():
    """Clave corta (96 bits al azar): entre más corto el enlace, más fácil de leer el código QR."""
    return secrets.token_urlsafe(12)


class Vehiculo(models.Model):
    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name="vehiculos")
    vin = models.CharField("VIN", max_length=17, unique=True, validators=[validar_vin])
    marca = models.CharField(max_length=40, default="BMW")
    modelo = models.CharField(max_length=60, help_text="Ej. 330i, X5 xDrive40i")
    anio = models.PositiveSmallIntegerField("Año")
    chasis = models.CharField("Código de chasis", max_length=10, blank=True, help_text="Ej. G20, F30, E46")
    motor = models.CharField(max_length=40, blank=True, help_text="Ej. B58, N55")
    color = models.CharField(max_length=30, blank=True)
    placas = models.CharField(max_length=15, blank=True)
    kilometraje = models.PositiveIntegerField("Odómetro actual", default=0)
    fecha_kilometraje = models.DateField("Fecha de la lectura", null=True, blank=True)
    notas = models.TextField(blank=True)
    activo = models.BooleanField(default=True, help_text="Desmarcar si el cliente vendió el auto.")
    token_historial = models.UUIDField(default=uuid.uuid4, unique=True, editable=False,
                                       help_text="Clave secreta del enlace público del historial de servicio.")
    # El QR lleva su propia clave para poder apagarlo o cambiarlo sin romper los enlaces ya enviados.
    token_qr = models.CharField(max_length=32, default=nuevo_token_qr, unique=True, editable=False,
                                help_text="Clave secreta del código QR del historial.")
    qr_activo = models.BooleanField(default=False, editable=False,
                                    help_text="El cliente puede ver el historial con el código QR.")
    qr_precios = models.BooleanField(default=True, editable=False,
                                     help_text="El historial del código QR muestra los importes.")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["marca", "modelo"]
        verbose_name = "vehículo"

    def __str__(self):
        return f"{self.anio} {self.marca} {self.modelo} ({self.placas or self.vin[-6:]})"

    def get_absolute_url(self):
        return reverse("vehiculo_detalle", args=[self.pk])

    def save(self, *args, **kwargs):
        self.vin = self.vin.upper().strip()
        self.placas = self.placas.upper().strip()
        super().save(*args, **kwargs)

    def registrar_lectura(self, lectura, fecha=None):
        if lectura and lectura >= self.kilometraje:
            self.kilometraje = lectura
            self.fecha_kilometraje = fecha or timezone.localdate()
            self.save(update_fields=["kilometraje", "fecha_kilometraje"])

    def uso_diario(self):
        """Promedio de distancia por día según las dos lecturas más separadas del historial."""
        lecturas = list(self.ordenes.exclude(kilometraje_entrada=0)
                        .order_by("fecha_entrada").values_list("fecha_entrada", "kilometraje_entrada"))
        if self.fecha_kilometraje:
            lecturas.append((self.fecha_kilometraje, self.kilometraje))
        if len(lecturas) < 2:
            return None
        (f0, k0), (f1, k1) = lecturas[0], lecturas[-1]
        dias = (f1 - f0).days
        if dias < 30 or k1 <= k0:
            return None
        return (k1 - k0) / dias

    def ordenes_historial(self, solo_terminadas=False):
        """Visitas del historial de servicio, de la más reciente a la más antigua (sin canceladas).
        Para el cliente (solo_terminadas) se muestran solo las órdenes terminadas o facturadas."""
        estatus = ([OrdenServicio.TERMINADA, OrdenServicio.FACTURADA] if solo_terminadas
                   else [e for e, _ in OrdenServicio.ESTATUS if e != OrdenServicio.CANCELADA])
        return (self.ordenes.filter(estatus__in=estatus)
                .select_related("factura", "presupuesto")
                .prefetch_related("renglones", "servicios"))

    def kilometraje_estimado(self, hoy=None):
        hoy = hoy or timezone.localdate()
        uso = self.uso_diario()
        if not uso or not self.fecha_kilometraje:
            return self.kilometraje
        return int(self.kilometraje + uso * (hoy - self.fecha_kilometraje).days)


# ---------------------------------------------------------------------------
# Catálogo de servicios programados
# ---------------------------------------------------------------------------
class TipoServicio(models.Model):
    nombre = models.CharField(max_length=80, unique=True)
    descripcion = models.CharField("Descripción", max_length=200, blank=True)
    intervalo_distancia = models.PositiveIntegerField("Intervalo en millas/km", null=True, blank=True)
    intervalo_meses = models.PositiveSmallIntegerField("Intervalo en meses", null=True, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "tipo de servicio"
        verbose_name_plural = "tipos de servicio"

    def __str__(self):
        return self.nombre

    @property
    def nombre_en(self):
        from .textos_cliente import SERVICIOS_EN

        return SERVICIOS_EN.get(self.nombre, self.nombre)


# ---------------------------------------------------------------------------
# Catálogo de servicios con precio (para presupuestos y órdenes)
# ---------------------------------------------------------------------------
class ServicioCatalogo(models.Model):
    CATEGORIAS = [
        ("mantenimiento", "Mantenimiento"),
        ("frenos", "Frenos"),
        ("diagnostico", "Diagnóstico y eléctrico"),
        ("motor", "Motor"),
        ("enfriamiento", "Enfriamiento y A/C"),
        ("transmision", "Transmisión y tracción"),
        ("suspension", "Suspensión y dirección"),
        ("llantas", "Llantas y alineación"),
        ("inspeccion", "Inspecciones"),
        ("otros", "Otros"),
    ]
    categoria = models.CharField("Categoría", max_length=20, choices=CATEGORIAS, default="mantenimiento")
    nombre = models.CharField("Nombre (español)", max_length=120, unique=True)
    nombre_en = models.CharField("Nombre en inglés", max_length=160,
                                 help_text="Así aparece en el presupuesto y la factura del cliente.")
    precio_mano_obra = models.DecimalField("Mano de obra (USD)", max_digits=10, decimal_places=2, default=0,
                                           help_text="Sin sales tax en Texas.")
    precio_partes = models.DecimalField("Partes y fluidos (USD)", max_digits=10, decimal_places=2, default=0,
                                        help_text="Estimado; paga sales tax. Deja 0 si el servicio no lleva partes.")
    notas = models.CharField("Notas internas", max_length=200, blank=True)
    tipo_servicio = models.ForeignKey(TipoServicio, on_delete=models.SET_NULL, null=True, blank=True,
                                      verbose_name="Servicio programado ligado",
                                      help_text="Al usarlo en una orden se marca este servicio para el próximo recordatorio.")
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["categoria", "nombre"]
        verbose_name = "servicio del catálogo"
        verbose_name_plural = "catálogo de servicios"

    def __str__(self):
        return self.nombre

    @property
    def precio_total(self):
        return redondear((self.precio_mano_obra or 0) + (self.precio_partes or 0))

    def como_dict(self):
        return {"id": self.pk, "nombre": self.nombre, "nombre_en": self.nombre_en, "categoria": self.categoria,
                "categoria_nombre": self.get_categoria_display(), "mano_obra": str(self.precio_mano_obra),
                "partes": str(self.precio_partes), "total": str(self.precio_total),
                "tipo_servicio": self.tipo_servicio_id, "orden_cat": self.orden_categoria}

    @property
    def orden_categoria(self):
        claves = [c for c, _ in self.CATEGORIAS]
        return claves.index(self.categoria) if self.categoria in claves else len(claves)


def calcular_totales(renglones, cliente, aplicar_descuento=True):
    """Desglose de partes, mano de obra, descuento recurrente y sales tax (órdenes y presupuestos)."""
    conf = Configuracion.actual()
    subt = {"parte": Decimal("0"), "mano_obra": Decimal("0"), "consumible": Decimal("0")}
    for r in renglones:
        subt[r.tipo] += r.importe
    descuento = Decimal("0")
    recurrente = cliente.es_recurrente()
    if aplicar_descuento and recurrente and conf.descuento_recurrente_pct:
        descuento = redondear(subt["mano_obra"] * conf.descuento_recurrente_pct / 100)
    base = subt["parte"] + subt["consumible"]
    if conf.gravar_mano_obra:
        base += subt["mano_obra"] - descuento
    impuesto = redondear(base * conf.tasa_sales_tax / 100)
    subtotal = sum(subt.values())
    total = subtotal - descuento + impuesto
    return {
        "partes": redondear(subt["parte"]),
        "mano_obra": redondear(subt["mano_obra"]),
        "consumibles": redondear(subt["consumible"]),
        "subtotal": redondear(subtotal),
        "descuento": descuento,
        "descuento_pct": conf.descuento_recurrente_pct if descuento else Decimal("0"),
        "base_gravable": redondear(base),
        "tasa": conf.tasa_sales_tax,
        "impuesto": impuesto,
        "total": redondear(total),
        "recurrente": recurrente,
    }


# ---------------------------------------------------------------------------
# Órdenes de servicio
# ---------------------------------------------------------------------------
class OrdenServicio(models.Model):
    ABIERTA, EN_PROCESO, TERMINADA, FACTURADA, CANCELADA = "abierta", "en_proceso", "terminada", "facturada", "cancelada"
    ESTATUS = [
        (ABIERTA, "Abierta"),
        (EN_PROCESO, "En proceso"),
        (TERMINADA, "Terminada"),
        (FACTURADA, "Facturada"),
        (CANCELADA, "Cancelada"),
    ]
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.PROTECT, related_name="ordenes")
    fecha_entrada = models.DateField(default=timezone.localdate)
    kilometraje_entrada = models.PositiveIntegerField("Odómetro de entrada", default=0)
    queja_cliente = models.TextField("Motivo de visita / queja del cliente", blank=True)
    diagnostico = models.TextField(blank=True)
    trabajo_realizado = models.TextField(blank=True)
    recomendaciones = models.TextField(blank=True, help_text="Trabajos sugeridos para la próxima visita.")
    servicios = models.ManyToManyField(TipoServicio, blank=True, related_name="ordenes",
                                       help_text="Servicios programados realizados; generan el próximo recordatorio.")
    tecnico = models.CharField("Técnico", max_length=80, blank=True)
    estatus = models.CharField(max_length=12, choices=ESTATUS, default=ABIERTA)
    aplicar_descuento_recurrente = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha_entrada", "-pk"]
        verbose_name = "orden de servicio"
        verbose_name_plural = "órdenes de servicio"

    def __str__(self):
        return f"Orden {self.folio}"

    @property
    def folio(self):
        return f"OS-{self.pk:05d}" if self.pk else "OS-nueva"

    @property
    def cliente(self):
        return self.vehiculo.cliente

    def get_absolute_url(self):
        return reverse("orden_detalle", args=[self.pk])

    @property
    def editable(self):
        return self.estatus not in (self.FACTURADA, self.CANCELADA)

    def calcular_totales(self):
        """Devuelve el desglose de la orden según las reglas de impuesto de la configuración."""
        return calcular_totales(self.renglones.all(), self.cliente, self.aplicar_descuento_recurrente)

    def fotos_historial(self):
        """Fotos de la visita: las de la orden y las del presupuesto del que salió (sin los bytes de la imagen)."""
        fotos = [("o", f) for f in self.fotos.defer("imagen", "miniatura")]
        p = getattr(self, "presupuesto", None)
        if p:
            fotos += [("e", f) for f in p.fotos.defer("imagen", "miniatura")]
        return fotos

    @transaction.atomic
    def facturar(self):
        if hasattr(self, "factura"):
            return self.factura
        if not self.renglones.exists():
            raise ValidationError("La orden no tiene renglones para facturar.")
        t = self.calcular_totales()
        factura = Factura.objects.create(
            orden=self,
            subtotal_partes=t["partes"],
            subtotal_mano_obra=t["mano_obra"],
            subtotal_consumibles=t["consumibles"],
            descuento=t["descuento"],
            base_gravable=t["base_gravable"],
            tasa_impuesto=t["tasa"],
            impuesto=t["impuesto"],
            total=t["total"],
        )
        self.estatus = self.FACTURADA
        self.save(update_fields=["estatus"])
        self.vehiculo.registrar_lectura(self.kilometraje_entrada, self.fecha_entrada)
        self.programar_recordatorios()
        return factura

    def programar_recordatorios(self):
        for servicio in self.servicios.filter(activo=True):
            Recordatorio.objects.filter(vehiculo=self.vehiculo, tipo_servicio=servicio,
                                        estatus__in=[Recordatorio.PENDIENTE, Recordatorio.ENVIADO]
                                        ).update(estatus=Recordatorio.COMPLETADO)
            fecha = sumar_meses(self.fecha_entrada, servicio.intervalo_meses) if servicio.intervalo_meses else None
            distancia = (self.kilometraje_entrada + servicio.intervalo_distancia
                         if servicio.intervalo_distancia and self.kilometraje_entrada else None)
            if fecha or distancia:
                Recordatorio.objects.create(vehiculo=self.vehiculo, tipo_servicio=servicio, orden_origen=self,
                                            fecha_objetivo=fecha, distancia_objetivo=distancia)


class RenglonOrden(models.Model):
    TIPOS = [("parte", "Parte"), ("mano_obra", "Mano de obra"), ("consumible", "Consumibles / shop supplies")]
    orden = models.ForeignKey(OrdenServicio, on_delete=models.CASCADE, related_name="renglones")
    tipo = models.CharField(max_length=12, choices=TIPOS, default="parte")
    descripcion = models.CharField("Descripción", max_length=200)
    numero_parte = models.CharField("No. de parte", max_length=40, blank=True)
    cantidad = models.DecimalField(max_digits=8, decimal_places=2, default=1,
                                   help_text="Para mano de obra: horas")
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["pk"]
        verbose_name = "renglón"
        verbose_name_plural = "renglones"

    def __str__(self):
        return self.descripcion

    @property
    def importe(self):
        return redondear((self.cantidad or 0) * (self.precio_unitario or 0))


# ---------------------------------------------------------------------------
# Presupuestos (estimates) para el cliente
# ---------------------------------------------------------------------------
class Presupuesto(models.Model):
    BORRADOR, ENVIADO, APROBADO, RECHAZADO, CONVERTIDO = "borrador", "enviado", "aprobado", "rechazado", "convertido"
    ESTATUS = [
        (BORRADOR, "Borrador"),
        (ENVIADO, "Enviado al cliente"),
        (APROBADO, "Aprobado"),
        (RECHAZADO, "Rechazado"),
        (CONVERTIDO, "Convertido en orden"),
    ]
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.PROTECT, related_name="presupuestos")
    fecha = models.DateField(default=timezone.localdate)
    vigencia_dias = models.PositiveSmallIntegerField("Válido por (días)", default=30)
    kilometraje = models.PositiveIntegerField("Odómetro", default=0)
    queja_cliente = models.TextField("Motivo / lo que pide el cliente", blank=True)
    trabajo_propuesto = models.TextField("Trabajo propuesto", blank=True,
                                         help_text="Aparece en el presupuesto en inglés; escríbelo como lo leerá el cliente.")
    notas = models.TextField("Notas internas", blank=True, help_text="No aparecen en el presupuesto del cliente.")
    estatus = models.CharField(max_length=12, choices=ESTATUS, default=BORRADOR)
    aplicar_descuento_recurrente = models.BooleanField(default=True)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False,
                             help_text="Clave secreta del enlace público para que el cliente vea su presupuesto.")
    orden = models.OneToOneField(OrdenServicio, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="presupuesto")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-pk"]

    def __str__(self):
        return f"Presupuesto {self.folio}"

    @property
    def folio(self):
        return f"EST-{self.pk:05d}" if self.pk else "EST-nuevo"

    @property
    def cliente(self):
        return self.vehiculo.cliente

    @property
    def valido_hasta(self):
        return self.fecha + timedelta(days=self.vigencia_dias)

    @property
    def vencido(self):
        return self.estatus in (self.BORRADOR, self.ENVIADO) and timezone.localdate() > self.valido_hasta

    @property
    def editable(self):
        return self.estatus != self.CONVERTIDO

    def get_absolute_url(self):
        return reverse("presupuesto_detalle", args=[self.pk])

    def calcular_totales(self):
        return calcular_totales(self.renglones.all(), self.cliente, self.aplicar_descuento_recurrente)

    @transaction.atomic
    def convertir_en_orden(self):
        """Crea una orden de servicio con los mismos renglones. Si ya se convirtió, devuelve esa orden."""
        if self.orden_id:
            return self.orden
        if not self.renglones.exists():
            raise ValidationError("El presupuesto no tiene renglones.")
        orden = OrdenServicio.objects.create(
            vehiculo=self.vehiculo, kilometraje_entrada=self.kilometraje or self.vehiculo.kilometraje_estimado(),
            queja_cliente=self.queja_cliente, diagnostico=self.trabajo_propuesto,
            aplicar_descuento_recurrente=self.aplicar_descuento_recurrente)
        RenglonOrden.objects.bulk_create([
            RenglonOrden(orden=orden, tipo=r.tipo, descripcion=r.descripcion, numero_parte=r.numero_parte,
                         cantidad=r.cantidad, precio_unitario=r.precio_unitario)
            for r in self.renglones.all()])
        self.orden = orden
        self.estatus = self.CONVERTIDO
        self.save(update_fields=["orden", "estatus"])
        return orden


class RenglonPresupuesto(models.Model):
    presupuesto = models.ForeignKey(Presupuesto, on_delete=models.CASCADE, related_name="renglones")
    tipo = models.CharField(max_length=12, choices=RenglonOrden.TIPOS, default="parte")
    descripcion = models.CharField("Descripción", max_length=200)
    numero_parte = models.CharField("No. de parte", max_length=40, blank=True)
    cantidad = models.DecimalField(max_digits=8, decimal_places=2, default=1,
                                   help_text="Para mano de obra: horas")
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["pk"]
        verbose_name = "renglón de presupuesto"
        verbose_name_plural = "renglones de presupuesto"

    def __str__(self):
        return self.descripcion

    @property
    def importe(self):
        return redondear((self.cantidad or 0) * (self.precio_unitario or 0))


class RespuestaPresupuesto(models.Model):
    """Lo que el cliente contesta desde el enlace del presupuesto: aprobar, rechazar o solo un comentario."""
    APROBADO, RECHAZADO, COMENTARIO = "aprobado", "rechazado", "comentario"
    ACCIONES = [(APROBADO, "Aprobó"), (RECHAZADO, "Rechazó"), (COMENTARIO, "Comentó")]
    presupuesto = models.ForeignKey(Presupuesto, on_delete=models.CASCADE, related_name="respuestas")
    accion = models.CharField(max_length=12, choices=ACCIONES)
    nombre = models.CharField("Nombre de quien responde", max_length=120, blank=True)
    comentario = models.TextField(blank=True)
    total = models.DecimalField("Total al momento de responder", max_digits=12, decimal_places=2, null=True, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]
        verbose_name = "respuesta del cliente"
        verbose_name_plural = "respuestas del cliente"

    def __str__(self):
        return f"{self.get_accion_display()} {self.presupuesto.folio}"


class FotoPresupuesto(models.Model):
    """Foto del vehículo dentro de un presupuesto. Se guarda en la base de datos (Neon) porque el disco de
    Render Free se borra en cada despliegue. Se comprime a JPEG al subirla (~150-300 KB por foto)."""
    presupuesto = models.ForeignKey(Presupuesto, on_delete=models.CASCADE, related_name="fotos")
    imagen = models.BinaryField()
    miniatura = models.BinaryField()
    ancho = models.PositiveIntegerField(default=0)
    alto = models.PositiveIntegerField(default=0)
    nota = models.CharField("Nota para el cliente", max_length=300, blank=True,
                            help_text="Qué está mal o qué se necesita. Se muestra al cliente (en inglés).")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]
        verbose_name = "foto de presupuesto"
        verbose_name_plural = "fotos de presupuesto"

    def __str__(self):
        return f"Foto {self.pk} de {self.presupuesto.folio}"

    @property
    def peso_kb(self):
        return round(len(self.imagen or b"") / 1024)


class FotoOrden(models.Model):
    """Foto del trabajo dentro de una orden de servicio (antes, durante o después). Igual que las fotos del
    presupuesto: se guarda comprimida en la base de datos y forma parte del historial del vehículo."""
    orden = models.ForeignKey(OrdenServicio, on_delete=models.CASCADE, related_name="fotos")
    imagen = models.BinaryField()
    miniatura = models.BinaryField()
    ancho = models.PositiveIntegerField(default=0)
    alto = models.PositiveIntegerField(default=0)
    nota = models.CharField("Nota para el cliente", max_length=300, blank=True,
                            help_text="Qué se ve en la foto. Aparece en el historial del cliente (en inglés).")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]
        verbose_name = "foto de orden"
        verbose_name_plural = "fotos de órdenes"

    def __str__(self):
        return f"Foto {self.pk} de {self.orden.folio}"

    @property
    def peso_kb(self):
        return round(len(self.imagen or b"") / 1024)


class FotoVehiculo(models.Model):
    """Foto principal del auto (una por vehículo), para reconocerlo en el catálogo. Va en su propia tabla para que
    las consultas de vehículos no carguen la imagen. Al cambiarla se crea otra: así cambia el enlace y el navegador
    no muestra la foto anterior que tenía guardada."""
    vehiculo = models.OneToOneField(Vehiculo, on_delete=models.CASCADE, related_name="foto")
    imagen = models.BinaryField()
    miniatura = models.BinaryField()
    ancho = models.PositiveIntegerField(default=0)
    alto = models.PositiveIntegerField(default=0)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "foto de vehículo"
        verbose_name_plural = "fotos de vehículos"

    def __str__(self):
        return f"Foto de {self.vehiculo}"


# ---------------------------------------------------------------------------
# Facturación (Texas: factura separada, tax sobre partes y consumibles)
# ---------------------------------------------------------------------------
class Factura(models.Model):
    METODOS = [("", "—"), ("efectivo", "Efectivo"), ("tarjeta", "Tarjeta de crédito"), ("cheque", "Cheque"),
               ("transferencia", "Transferencia / Zelle"), ("otro", "Otro")]
    orden = models.OneToOneField(OrdenServicio, on_delete=models.PROTECT, related_name="factura")
    fecha = models.DateField(default=timezone.localdate)
    subtotal_partes = models.DecimalField(max_digits=12, decimal_places=2)
    subtotal_mano_obra = models.DecimalField(max_digits=12, decimal_places=2)
    subtotal_consumibles = models.DecimalField(max_digits=12, decimal_places=2)
    descuento = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    base_gravable = models.DecimalField(max_digits=12, decimal_places=2)
    tasa_impuesto = models.DecimalField(max_digits=5, decimal_places=3)
    impuesto = models.DecimalField(max_digits=12, decimal_places=2)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False,
                             help_text="Clave secreta del enlace público para que el cliente vea su factura.")
    comision_tarjeta = models.DecimalField("Comisión por tarjeta", max_digits=12, decimal_places=2, default=0)
    comision_pct = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    pagada = models.BooleanField(default=False)
    metodo_pago = models.CharField(max_length=15, choices=METODOS, blank=True)
    fecha_pago = models.DateField(null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-pk"]

    def __str__(self):
        return f"Factura {self.folio}"

    @property
    def folio(self):
        return f"F-{self.pk:05d}"

    @property
    def subtotal(self):
        return self.subtotal_partes + self.subtotal_mano_obra + self.subtotal_consumibles

    @property
    def total_sin_comision(self):
        return self.total - self.comision_tarjeta

    def aplicar_comision(self):
        """Suma la comisión de tarjeta al total si el método es tarjeta; la quita si se cambia a otro método."""
        base = self.total_sin_comision
        if self.metodo_pago == "tarjeta":
            pct = Configuracion.actual().comision_tarjeta_pct
            if not self.comision_tarjeta:
                self.comision_pct = pct
                self.comision_tarjeta = redondear(base * pct / 100)
        else:
            self.comision_tarjeta = Decimal("0")
            self.comision_pct = Decimal("0")
        self.total = base + self.comision_tarjeta

    def get_absolute_url(self):
        return reverse("factura_detalle", args=[self.pk])


# ---------------------------------------------------------------------------
# Recordatorios, promociones y bitácora de mensajes
# ---------------------------------------------------------------------------
class Recordatorio(models.Model):
    PENDIENTE, ENVIADO, COMPLETADO, DESCARTADO = "pendiente", "enviado", "completado", "descartado"
    ESTATUS = [(PENDIENTE, "Pendiente"), (ENVIADO, "Enviado"), (COMPLETADO, "Completado"), (DESCARTADO, "Descartado")]
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.CASCADE, related_name="recordatorios")
    tipo_servicio = models.ForeignKey(TipoServicio, on_delete=models.CASCADE)
    orden_origen = models.ForeignKey(OrdenServicio, on_delete=models.SET_NULL, null=True, blank=True)
    fecha_objetivo = models.DateField(null=True, blank=True)
    distancia_objetivo = models.PositiveIntegerField(null=True, blank=True)
    estatus = models.CharField(max_length=12, choices=ESTATUS, default=PENDIENTE)
    enviado_en = models.DateTimeField(null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_objetivo"]

    def __str__(self):
        return f"{self.tipo_servicio} · {self.vehiculo}"

    def vence(self, hoy=None):
        """True si ya toca avisar, por fecha o por kilometraje estimado."""
        conf = Configuracion.actual()
        hoy = hoy or timezone.localdate()
        limite = hoy + timedelta(days=conf.dias_anticipacion_recordatorio)
        if self.fecha_objetivo and self.fecha_objetivo <= limite:
            return True
        if self.distancia_objetivo:
            margen = 500 if conf.unidad_distancia == "mi" else 800
            if self.vehiculo.kilometraje_estimado(hoy) >= self.distancia_objetivo - margen:
                return True
        return False


class Promocion(models.Model):
    titulo = models.CharField(max_length=120)
    mensaje = models.TextField(help_text="Puedes usar {nombre} y {descuento}.")
    descuento_pct = models.DecimalField("Descuento (%)", max_digits=5, decimal_places=2, default=Decimal("10"))
    codigo = models.CharField(max_length=20, blank=True, help_text="Código que el cliente menciona al llegar.")
    vigente_desde = models.DateField(default=timezone.localdate)
    vigente_hasta = models.DateField()
    solo_recurrentes = models.BooleanField(default=True)
    activa = models.BooleanField(default=True)
    ultimo_envio = models.DateTimeField(null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-vigente_desde"]
        verbose_name = "promoción"
        verbose_name_plural = "promociones"

    def __str__(self):
        return self.titulo

    def texto_para(self, cliente):
        texto = self.mensaje.replace("{nombre}", cliente.nombre).replace(
            "{descuento}", f"{Decimal(str(self.descuento_pct)).normalize():f}%")
        if self.codigo:
            texto += f"\nCódigo: {self.codigo}"
        texto += f"\nVálido hasta {self.vigente_hasta:%d/%m/%Y}."
        return texto

    def destinatarios(self):
        clientes = Cliente.objects.filter(acepta_promociones=True)
        if self.solo_recurrentes:
            clientes = [c for c in clientes if c.es_recurrente()]
        return list(clientes)


class Mensaje(models.Model):
    CANALES = [("correo", "Correo"), ("sms", "SMS"), ("whatsapp", "WhatsApp")]
    TIPOS = [("recordatorio", "Recordatorio"), ("promocion", "Promoción"), ("factura", "Factura"),
             ("presupuesto", "Presupuesto"), ("historial", "Historial de servicio"), ("otro", "Otro")]
    ESTATUS = [("enviado", "Enviado"), ("simulado", "Simulado (sin proveedor)"), ("error", "Error")]
    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name="mensajes")
    canal = models.CharField(max_length=10, choices=CANALES)
    tipo = models.CharField(max_length=12, choices=TIPOS, default="otro")
    destino = models.CharField(max_length=120)
    asunto = models.CharField(max_length=200, blank=True)
    cuerpo = models.TextField()
    estatus = models.CharField(max_length=10, choices=ESTATUS)
    detalle = models.CharField(max_length=300, blank=True)
    recordatorio = models.ForeignKey(Recordatorio, null=True, blank=True, on_delete=models.SET_NULL)
    promocion = models.ForeignKey(Promocion, null=True, blank=True, on_delete=models.SET_NULL, related_name="envios")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]

    def __str__(self):
        return f"{self.get_canal_display()} a {self.cliente} ({self.get_estatus_display()})"
