import base64
import binascii
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import mensajeria
from .factura_pdf import generar_pdf, generar_pdf_orden, generar_pdf_presupuesto
from .forms import (ClienteForm, OrdenForm, PagoForm, PresupuestoForm, PromocionForm, RenglonFormSet,
                    RenglonPresupuestoFormSet, VehiculoForm)
from .models import (Cliente, Factura, FotoPresupuesto, FotoVehiculo, Mensaje, OrdenServicio, Presupuesto,
                     Promocion, Recordatorio, Vehiculo)


def factura_publica(request, token):
    """PDF de la factura para el cliente, sin login, por enlace con clave secreta."""
    f = get_object_or_404(Factura, token=token)
    resp = HttpResponse(generar_pdf(f), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="Invoice-{f.folio}.pdf"'
    return resp


def presupuesto_publico(request, token):
    """Página del presupuesto para el cliente (en inglés), sin login, por enlace con clave secreta.
    Muestra los renglones, el total y las fotos del vehículo; tiene botón para descargar el PDF."""
    p = get_object_or_404(Presupuesto.objects.select_related("vehiculo__cliente"), token=token)
    from .textos_cliente import textos

    idioma = request.GET.get("lang") or request.COOKIES.get("idioma_cliente") or "en"
    tx = dict(textos(idioma))
    fotos = p.fotos.defer("imagen", "miniatura")
    t = p.calcular_totales()
    total = f"${t['total']:,.2f}"
    tx["confirm_approve"] = tx["confirm_approve"].format(folio=p.folio, total=total)
    tx["confirm_decline"] = tx["confirm_decline"].format(folio=p.folio)
    resp = render(request, "taller/presupuesto_publico.html", {
        "p": p, "t": t, "fotos": fotos, "respuestas": p.respuestas.all(), "tx": tx,
        "gracias": request.GET.get("gracias", "")})
    if request.GET.get("lang") in ("en", "es"):
        resp.set_cookie("idioma_cliente", tx["lang"], max_age=365 * 86400, samesite="Lax")
    return resp


@require_POST
def presupuesto_publico_responder(request, token):
    """El cliente aprueba, rechaza o deja un comentario desde su enlace. Se avisa al taller por correo."""
    from .models import RespuestaPresupuesto as R

    p = get_object_or_404(Presupuesto.objects.select_related("vehiculo__cliente"), token=token)
    accion = request.POST.get("accion")
    comentario = request.POST.get("comentario", "").strip()[:2000]
    nombre = request.POST.get("nombre", "").strip()[:120]
    url = reverse("presupuesto_publico", args=[p.token])
    if accion not in (R.APROBADO, R.RECHAZADO, R.COMENTARIO) or (accion == R.COMENTARIO and not comentario):
        return redirect(url + "#respond")
    if accion != R.COMENTARIO and not p.editable:  # ya se convirtió en orden: solo comentarios
        accion = R.COMENTARIO if comentario else None
        if not accion:
            return redirect(url)
    r = R.objects.create(presupuesto=p, accion=accion, nombre=nombre, comentario=comentario,
                         total=p.calcular_totales()["total"],
                         ip=(request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
                             or request.META.get("REMOTE_ADDR")) or None)
    if accion in (R.APROBADO, R.RECHAZADO):
        p.estatus = accion
        p.save(update_fields=["estatus"])
    _avisar_taller(request, p, r)
    idioma = "es" if request.POST.get("lang") == "es" else "en"
    return redirect(f"{url}?gracias={accion}&lang={idioma}#respond")


def _avisar_taller(request, p, r):
    """Correo al taller con la respuesta del cliente. Si el correo no está configurado o falla, no pasa nada:
    la respuesta queda guardada en el presupuesto de todos modos."""
    from email.utils import parseaddr

    from django.conf import settings

    from .correo import construir
    from .models import Configuracion

    destino = Configuracion.actual().correo or parseaddr(settings.DEFAULT_FROM_EMAIL)[1]
    if not settings.CORREO_CONFIGURADO or not destino or destino.endswith("@example.com"):
        return
    c, v = p.cliente, p.vehiculo
    titulo = {"aprobado": "APROBÓ", "rechazado": "RECHAZÓ", "comentario": "dejó un comentario en"}[r.accion]
    enlace = request.build_absolute_uri(reverse("presupuesto_detalle", args=[p.pk]))
    texto = (f"{c.nombre} {titulo} el presupuesto {p.folio} ({v.anio} {v.marca} {v.modelo}).\n\n"
             + (f"Total: ${r.total:,.2f}\n" if r.total is not None else "")
             + (f"Nombre que escribió: {r.nombre}\n" if r.nombre else "")
             + (f"\nComentario del cliente:\n{r.comentario}\n" if r.comentario else "")
             + f"\nVer el presupuesto:\n{enlace}")
    try:
        construir(f"{p.folio}: el cliente {titulo} el presupuesto", texto, [destino]).send()
    except Exception:  # noqa: BLE001 - el aviso es opcional
        pass


def presupuesto_publico_pdf(request, token):
    p = get_object_or_404(Presupuesto, token=token)
    resp = HttpResponse(generar_pdf_presupuesto(p), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="Estimate-{p.folio}.pdf"'
    return resp


def _respuesta_foto(foto, tamano):
    datos = foto.miniatura if tamano == "mini" else foto.imagen
    resp = HttpResponse(bytes(datos), content_type="image/jpeg")
    resp["Cache-Control"] = "private, max-age=2592000, immutable"  # la foto nunca cambia: el navegador la guarda
    return resp


def presupuesto_publico_foto(request, token, foto_pk, tamano="grande"):
    foto = get_object_or_404(FotoPresupuesto, pk=foto_pk, presupuesto__token=token)
    return _respuesta_foto(foto, tamano)


def privacidad(request):
    """Política de privacidad pública (sin login), requerida por los proveedores de correo y SMS."""
    return render(request, "taller/privacidad.html")


@login_required
def inicio(request):
    hoy = timezone.localdate()
    pendientes = Recordatorio.objects.filter(estatus=Recordatorio.PENDIENTE).select_related(
        "vehiculo__cliente", "tipo_servicio")
    por_vencer = [r for r in pendientes if r.vence(hoy)]
    inicio_mes = hoy.replace(day=1)
    ventas_mes = Factura.objects.filter(fecha__gte=inicio_mes).aggregate(t=Sum("total"))["t"] or 0
    por_cobrar = Factura.objects.filter(pagada=False)
    return render(request, "taller/inicio.html", {
        "ordenes_abiertas": OrdenServicio.objects.filter(
            estatus__in=[OrdenServicio.ABIERTA, OrdenServicio.EN_PROCESO, OrdenServicio.TERMINADA]
        ).select_related("vehiculo__cliente"),
        "por_vencer": por_vencer[:15],
        "num_por_vencer": len(por_vencer),
        "ventas_mes": ventas_mes,
        "por_cobrar": por_cobrar.aggregate(t=Sum("total"))["t"] or 0,
        "num_por_cobrar": por_cobrar.count(),
        "facturas": Factura.objects.select_related("orden__vehiculo__cliente")[:8],
        "num_clientes": Cliente.objects.count(),
        "num_vehiculos": Vehiculo.objects.filter(activo=True).count(),
    })


# ----------------------------------------------------------------- Clientes
@login_required
def clientes(request):
    q = request.GET.get("q", "").strip()
    qs = Cliente.objects.all()
    if q:
        qs = qs.filter(Q(nombre__icontains=q) | Q(apellidos__icontains=q) | Q(telefono__icontains=q)
                       | Q(correo__icontains=q) | Q(empresa__icontains=q) | Q(vehiculos__vin__icontains=q)
                       | Q(vehiculos__placas__icontains=q) | Q(vehiculos__modelo__icontains=q)).distinct()
    return render(request, "taller/clientes.html", {"clientes": qs.prefetch_related("vehiculos")[:200], "q": q})


@login_required
def cliente_form(request, pk=None):
    cliente = get_object_or_404(Cliente, pk=pk) if pk else None
    form = ClienteForm(request.POST or None, instance=cliente)
    if request.method == "POST" and form.is_valid():
        cliente = form.save()
        messages.success(request, "Cliente guardado.")
        if not pk:
            return redirect("vehiculo_nuevo", cliente_pk=cliente.pk)
        return redirect(cliente)
    return render(request, "taller/form.html", {
        "form": form, "titulo": f"Editar {cliente}" if cliente else "Nuevo cliente",
        "cancelar": cliente.get_absolute_url() if cliente else "/clientes/"})


@login_required
def cliente_detalle(request, pk):
    cliente = get_object_or_404(Cliente, pk=pk)
    return render(request, "taller/cliente_detalle.html", {
        "cliente": cliente,
        "vehiculos": cliente.vehiculos.all(),
        "facturas": Factura.objects.filter(orden__vehiculo__cliente=cliente).select_related("orden__vehiculo"),
        "presupuestos": Presupuesto.objects.filter(vehiculo__cliente=cliente).select_related("vehiculo")[:20],
        "mensajes": cliente.mensajes.all()[:20],
        "recurrente": cliente.es_recurrente(),
        "visitas": cliente.ordenes_facturadas_recientes(),
    })


@login_required
def cliente_borrar(request, pk):
    """Pide confirmación y borra al cliente con todo lo suyo. Si tiene facturas no se borra: son registros fiscales."""
    cliente = get_object_or_404(Cliente, pk=pk)
    facturas = Factura.objects.filter(orden__vehiculo__cliente=cliente)
    if request.method == "POST":
        nombre = cliente.nombre_completo
        try:
            with transaction.atomic():
                Presupuesto.objects.filter(vehiculo__cliente=cliente).delete()
                # Factura protege a su orden: si hay alguna, esto falla y no se borra nada.
                OrdenServicio.objects.filter(vehiculo__cliente=cliente).delete()
                cliente.delete()
        except ProtectedError:
            messages.error(request, f"{nombre} tiene facturas y no se puede borrar.")
            return redirect("cliente_borrar", pk=pk)
        messages.success(request, f"Cliente borrado: {nombre}.")
        return redirect("clientes")
    return render(request, "taller/cliente_borrar.html", {
        "cliente": cliente, "facturas": facturas, "vehiculos": cliente.vehiculos.all(),
        "num_ordenes": OrdenServicio.objects.filter(vehiculo__cliente=cliente).count(),
        "num_presupuestos": Presupuesto.objects.filter(vehiculo__cliente=cliente).count(),
        "num_mensajes": cliente.mensajes.count()})


# ---------------------------------------------------------------- Vehículos
@login_required
def vehiculos(request):
    q = request.GET.get("q", "").strip()
    qs = Vehiculo.objects.select_related("cliente", "foto").defer("foto__imagen", "foto__miniatura")
    if q:
        qs = qs.filter(Q(vin__icontains=q) | Q(placas__icontains=q) | Q(marca__icontains=q) | Q(modelo__icontains=q)
                       | Q(chasis__icontains=q) | Q(cliente__nombre__icontains=q) | Q(cliente__apellidos__icontains=q))
    return render(request, "taller/vehiculos.html", {"vehiculos": qs.order_by("cliente__nombre", "marca", "modelo")[:300],
                                                     "q": q})


def _foto_vehiculo_recibida(request):
    """Foto del auto que llegó con el formulario (cámara, galería o la que se conservó tras un error), ya procesada.
    Devuelve None si no se mandó ninguna. Lanza ValidationError si el archivo no es una foto."""
    from .fotos import procesar

    archivo = next((a for a in request.FILES.getlist("foto") if a.size), None)
    if archivo is None and request.POST.get("foto_previa"):
        try:
            archivo = ContentFile(base64.b64decode(request.POST["foto_previa"], validate=True))
        except (binascii.Error, ValueError) as exc:
            raise ValidationError("No se pudo leer la foto. Elígela otra vez.") from exc
    return procesar(archivo) if archivo is not None else None


@transaction.atomic
def _guardar_foto_vehiculo(vehiculo, procesada):
    grande, mini, ancho, alto = procesada
    FotoVehiculo.objects.filter(vehiculo=vehiculo).delete()
    return FotoVehiculo.objects.create(vehiculo=vehiculo, imagen=grande, miniatura=mini, ancho=ancho, alto=alto)


def _foto_vehiculo(vehiculo):
    """La foto del auto sin los bytes de la imagen, o None."""
    return FotoVehiculo.objects.defer("imagen", "miniatura").filter(vehiculo=vehiculo).first()


def _vehiculo_recien_guardado(form):
    """El auto que un envío repetido del mismo formulario (doble clic en Guardar) ya dio de alta, o None."""
    return Vehiculo.objects.filter(
        vin=form.data.get("vin", "").upper().strip(), cliente_id=form.cleaned_data.get("cliente"),
        creado__gte=timezone.now() - timedelta(minutes=5)).first()


@login_required
def vehiculo_form(request, pk=None, cliente_pk=None):
    vehiculo = get_object_or_404(Vehiculo, pk=pk) if pk else None
    titulo = f"Editar {vehiculo}" if vehiculo else "Nuevo vehículo"
    inicial = {"cliente": cliente_pk} if cliente_pk else {}
    form = VehiculoForm(request.POST or None, instance=vehiculo, initial=inicial)
    foto_nueva, error_foto = None, ""
    if request.method == "POST":
        try:
            foto_nueva = _foto_vehiculo_recibida(request)
        except ValidationError as exc:
            error_foto = exc.messages[0]
        if form.is_valid() and not error_foto:
            vehiculo = form.save(commit=False)
            if "kilometraje" in form.changed_data or not vehiculo.fecha_kilometraje:
                vehiculo.fecha_kilometraje = timezone.localdate()
            try:
                with transaction.atomic():
                    vehiculo.save()
                    if foto_nueva:
                        _guardar_foto_vehiculo(vehiculo, foto_nueva)
            except IntegrityError:
                # Dos envíos al mismo tiempo: ambos pasan la validación del VIN y la base rechaza el segundo.
                if not Vehiculo.objects.filter(vin=vehiculo.vin).exclude(pk=pk).exists():
                    raise
                form.add_error("vin", "Ya existe un vehículo con este VIN.")
            else:
                messages.success(request, "Vehículo guardado.")
                return redirect(vehiculo)
        if not pk and form.has_error("vin"):
            repetido = _vehiculo_recien_guardado(form)
            if repetido:
                messages.success(request, "Vehículo guardado.")
                return redirect(repetido)
    return render(request, "taller/vehiculo_form.html", {
        "form": form, "titulo": titulo, "foto": _foto_vehiculo(vehiculo) if pk else None, "error_foto": error_foto,
        # Si hubo un error en otro dato (p. ej. el VIN), la foto elegida no se pierde: regresa en la página.
        "foto_previa": base64.b64encode(foto_nueva[0]).decode() if foto_nueva else "",
        "cancelar": reverse("vehiculo_detalle", args=[pk]) if pk else "/clientes/"})


@login_required
@require_POST
def vehiculo_foto_subir(request, pk):
    """Agrega o cambia la foto del auto desde el catálogo o desde su ficha."""
    v = get_object_or_404(Vehiculo, pk=pk)
    try:
        foto = _foto_vehiculo_recibida(request)
        if foto is None:
            raise ValidationError("No se recibió ninguna foto.")
        _guardar_foto_vehiculo(v, foto)
        messages.success(request, f"Foto guardada: {v}.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    return redirect("vehiculos" if request.POST.get("desde") == "catalogo" else v)


@login_required
@require_POST
def vehiculo_foto_borrar(request, pk):
    v = get_object_or_404(Vehiculo, pk=pk)
    FotoVehiculo.objects.filter(vehiculo=v).delete()
    messages.success(request, "Foto eliminada.")
    return redirect(v)


@login_required
def vehiculo_foto_ver(request, foto_pk, tamano="grande"):
    return _respuesta_foto(get_object_or_404(FotoVehiculo, pk=foto_pk), tamano)


@login_required
def vehiculo_detalle(request, pk):
    v = get_object_or_404(Vehiculo.objects.select_related("cliente"), pk=pk)
    return render(request, "taller/vehiculo_detalle.html", {
        "v": v, "foto": _foto_vehiculo(v),
        "ordenes": v.ordenes.prefetch_related("renglones", "servicios").select_related("factura"),
        "recordatorios": v.recordatorios.exclude(estatus=Recordatorio.DESCARTADO).select_related("tipo_servicio"),
        "estimado": v.kilometraje_estimado(),
    })


# ------------------------------------------------------------------ Órdenes
@login_required
def ordenes(request):
    estatus = request.GET.get("estatus", "")
    qs = OrdenServicio.objects.select_related("vehiculo__cliente")
    if estatus:
        qs = qs.filter(estatus=estatus)
    return render(request, "taller/ordenes.html", {"ordenes": qs[:300], "estatus": estatus,
                                                   "opciones": OrdenServicio.ESTATUS})


@login_required
def orden_elegir_vehiculo(request):
    q = request.GET.get("q", "").strip()
    qs = Vehiculo.objects.filter(activo=True).select_related("cliente")
    if q:
        qs = qs.filter(Q(vin__icontains=q) | Q(placas__icontains=q) | Q(modelo__icontains=q) | Q(marca__icontains=q)
                       | Q(cliente__nombre__icontains=q) | Q(cliente__apellidos__icontains=q)
                       | Q(cliente__telefono__icontains=q))
    return render(request, "taller/orden_elegir.html", {"vehiculos": qs.order_by("cliente__nombre")[:100], "q": q,
                                                        "modo": request.resolver_match.url_name})


@login_required
def orden_nueva(request, vehiculo_pk):
    v = get_object_or_404(Vehiculo, pk=vehiculo_pk)
    orden = OrdenServicio.objects.create(vehiculo=v, kilometraje_entrada=v.kilometraje_estimado())
    return redirect("orden_editar", pk=orden.pk)


@login_required
def orden_editar(request, pk):
    orden = get_object_or_404(OrdenServicio, pk=pk)
    if not orden.editable:
        messages.warning(request, "La orden ya está facturada o cancelada; no se puede editar.")
        return redirect(orden)
    form = OrdenForm(request.POST or None, instance=orden)
    formset = RenglonFormSet(request.POST or None, instance=orden)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        form.save()
        formset.save()
        orden.vehiculo.registrar_lectura(orden.kilometraje_entrada, orden.fecha_entrada)
        messages.success(request, "Orden guardada.")
        if "facturar" in request.POST:
            return facturar_orden(request, orden)
        return redirect(orden)
    from .fotos import MAX_FOTOS
    return render(request, "taller/orden_editar.html", {"orden": orden, "form": form, "formset": formset,
                                                        "fotos": orden.fotos.defer("imagen", "miniatura"),
                                                        "max_fotos": MAX_FOTOS,
                                                        "catalogo": catalogo_para_editor(),
        "categorias_catalogo": ServicioCatalogo.CATEGORIAS})


@login_required
def orden_detalle(request, pk):
    orden = get_object_or_404(OrdenServicio.objects.select_related("vehiculo__cliente"), pk=pk)
    from .fotos import MAX_FOTOS
    return render(request, "taller/orden_detalle.html", {"orden": orden, "t": orden.calcular_totales(),
                                                         "fotos": orden.fotos.defer("imagen", "miniatura"),
                                                         "max_fotos": MAX_FOTOS})


@login_required
def orden_pdf(request, pk):
    orden = get_object_or_404(OrdenServicio.objects.select_related("vehiculo__cliente"), pk=pk)
    resp = HttpResponse(generar_pdf_orden(orden), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="Repair-Order-{orden.folio}.pdf"'
    return resp


def facturar_orden(request, orden):
    try:
        factura = orden.facturar()
    except ValidationError as e:
        messages.error(request, e.messages[0])
        return redirect("orden_editar", pk=orden.pk)
    messages.success(request, f"Factura {factura.folio} generada.")
    return redirect(factura)


@login_required
@require_POST
def orden_facturar(request, pk):
    return facturar_orden(request, get_object_or_404(OrdenServicio, pk=pk))


# ------------------------------------------------------------- Presupuestos
@login_required
def presupuestos(request):
    estatus = request.GET.get("estatus", "")
    qs = Presupuesto.objects.select_related("vehiculo__cliente").prefetch_related("renglones")
    if estatus:
        qs = qs.filter(estatus=estatus)
    lista = list(qs[:300])
    for p in lista:
        p.t = p.calcular_totales()
    return render(request, "taller/presupuestos.html", {"presupuestos": lista, "estatus": estatus,
                                                        "opciones": Presupuesto.ESTATUS})


@login_required
def presupuesto_nuevo(request, vehiculo_pk):
    v = get_object_or_404(Vehiculo, pk=vehiculo_pk)
    p = Presupuesto.objects.create(vehiculo=v, kilometraje=v.kilometraje_estimado())
    return redirect("presupuesto_editar", pk=p.pk)


@login_required
def presupuesto_editar(request, pk):
    p = get_object_or_404(Presupuesto.objects.select_related("vehiculo__cliente"), pk=pk)
    if not p.editable:
        messages.warning(request, "Este presupuesto ya se convirtió en orden; ya no se puede editar.")
        return redirect(p)
    form = PresupuestoForm(request.POST or None, instance=p)
    formset = RenglonPresupuestoFormSet(request.POST or None, instance=p)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        form.save()
        formset.save()
        messages.success(request, "Presupuesto guardado.")
        if "otro" in request.POST:
            return redirect("presupuesto_editar", pk=p.pk)
        return redirect(p)
    from .fotos import MAX_FOTOS
    return render(request, "taller/presupuesto_editar.html", {
        "p": p, "form": form, "formset": formset, "fotos": p.fotos.defer("imagen", "miniatura"), "max_fotos": MAX_FOTOS,
        "catalogo": catalogo_para_editor(),
        "categorias_catalogo": ServicioCatalogo.CATEGORIAS})


@login_required
def presupuesto_detalle(request, pk):
    p = get_object_or_404(Presupuesto.objects.select_related("vehiculo__cliente", "orden"), pk=pk)
    from .fotos import MAX_FOTOS
    return render(request, "taller/presupuesto_detalle.html", {
        "p": p, "t": p.calcular_totales(), "respuestas": p.respuestas.all(), "fotos": p.fotos.defer("imagen", "miniatura"), "max_fotos": MAX_FOTOS,
        "enlace_cliente": request.build_absolute_uri(reverse("presupuesto_publico", args=[p.token]))})


@login_required
def presupuesto_pdf(request, pk):
    p = get_object_or_404(Presupuesto, pk=pk)
    resp = HttpResponse(generar_pdf_presupuesto(p), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="Estimate-{p.folio}.pdf"'
    return resp


@login_required
@require_POST
def presupuesto_estatus(request, pk):
    p = get_object_or_404(Presupuesto, pk=pk)
    nuevo = request.POST.get("estatus")
    if p.editable and nuevo in (Presupuesto.APROBADO, Presupuesto.RECHAZADO, Presupuesto.BORRADOR):
        p.estatus = nuevo
        p.save(update_fields=["estatus"])
        messages.success(request, f"Presupuesto marcado como {p.get_estatus_display().lower()}.")
    return redirect(p)


@login_required
@require_POST
def presupuesto_convertir(request, pk):
    p = get_object_or_404(Presupuesto, pk=pk)
    try:
        orden = p.convertir_en_orden()
    except ValidationError as e:
        messages.error(request, e.messages[0])
        return redirect(p)
    messages.success(request, f"Se abrió la orden {orden.folio} con los renglones del presupuesto {p.folio}.")
    return redirect("orden_editar", pk=orden.pk)


@login_required
@require_POST
def presupuesto_enviar(request, pk):
    from django.conf import settings

    from .correo import construir
    from .models import Configuracion

    p = get_object_or_404(Presupuesto.objects.select_related("vehiculo__cliente"), pk=pk)
    c, v = p.cliente, p.vehiculo
    if not c.correo:
        messages.error(request, "El cliente no tiene correo registrado. Agrégalo en su ficha o imprime el presupuesto.")
        return redirect(p)
    if not p.renglones.exists():
        messages.error(request, "El presupuesto no tiene renglones; agrégalos antes de enviarlo.")
        return redirect(p)
    if not settings.CORREO_CONFIGURADO:
        messages.error(request, "El presupuesto NO se envió: el correo del sistema todavía no está configurado. "
                                "Ve a Configuración → Taller y facturación para ver cómo activarlo.")
        return redirect(p)
    t = p.calcular_totales()
    enlace = request.build_absolute_uri(reverse("presupuesto_publico", args=[p.token]))
    n_fotos = p.fotos.count()
    msg = construir(f"Estimate {p.folio} - {Configuracion.actual().nombre_taller}",
                    f"Hi {c.nombre},\n\nHere is your estimate {p.folio} for your {v.anio} {v.marca} {v.modelo}: "
                    f"${t['total']:,.2f} (valid until {p.valido_hasta:%m/%d/%Y}).\n\n"
                    + (f"We included {n_fotos} photo{'s' if n_fotos != 1 else ''} of your vehicle so you can see "
                       "what we found.\n\n" if n_fotos else "")
                    + f"View your estimate{' and photos' if n_fotos else ''} or print it here:\n{enlace}\n\n"
                    "You can approve or decline it, or send us your questions, right from that page. "
                    "You can also reply to this email or give us a call.",
                    [c.correo], idioma="en")
    if settings.CORREO_ADJUNTA_ARCHIVOS:
        msg.attach(f"Estimate-{p.folio}.pdf", generar_pdf_presupuesto(p), "application/pdf")
    try:
        msg.send()
    except Exception as e:  # noqa: BLE001 - se muestra al usuario cualquier falla del proveedor
        Mensaje.objects.create(cliente=c, canal="correo", tipo="presupuesto", destino=c.correo, asunto=msg.subject,
                               cuerpo=msg.body, estatus="error", detalle=str(e)[:300])
        messages.error(request, f"El presupuesto NO se envió. El servicio de correo respondió: {str(e)[:200]}")
        return redirect(p)
    Mensaje.objects.create(cliente=c, canal="correo", tipo="presupuesto", destino=c.correo, asunto=msg.subject,
                           cuerpo=msg.body, estatus="enviado")
    if p.estatus == Presupuesto.BORRADOR:
        p.estatus = Presupuesto.ENVIADO
        p.save(update_fields=["estatus"])
    messages.success(request, f"Presupuesto enviado a {c.correo}.")
    return redirect(p)


# --------------------------------------------------- Fotos del presupuesto
@login_required
@require_POST
def presupuesto_fotos_subir(request, pk):
    """Recibe una o varias fotos (cámara o galería del celular). Responde JSON si se sube con JavaScript."""
    from .fotos import MAX_FOTOS, procesar

    p = get_object_or_404(Presupuesto, pk=pk)
    ajax = request.headers.get("X-Requested-With") == "fetch"
    archivos = request.FILES.getlist("fotos")
    nota = request.POST.get("nota", "").strip()[:300]
    errores, nuevas = [], []
    if not archivos:
        errores.append("No se recibió ninguna foto.")
    for a in archivos:
        if p.fotos.count() >= MAX_FOTOS:
            errores.append(f"Máximo {MAX_FOTOS} fotos por presupuesto.")
            break
        try:
            grande, mini, ancho, alto = procesar(a)
        except ValidationError as exc:
            errores.append(f"{a.name}: {exc.messages[0]}")
            continue
        nuevas.append(FotoPresupuesto.objects.create(presupuesto=p, imagen=grande, miniatura=mini, ancho=ancho,
                                                     alto=alto, nota=nota))
    if ajax:
        return JsonResponse({"ok": not errores, "errores": errores, "subidas": len(nuevas)},
                            status=200 if nuevas or not errores else 400)
    for err in errores:
        messages.error(request, err)
    if nuevas:
        messages.success(request, f"{len(nuevas)} foto(s) agregada(s).")
    return redirect(reverse("presupuesto_detalle", args=[p.pk]) + "#fotos")


@login_required
def presupuesto_foto_ver(request, foto_pk, tamano="grande"):
    return _respuesta_foto(get_object_or_404(FotoPresupuesto, pk=foto_pk), tamano)


@login_required
@require_POST
def presupuesto_foto_nota(request, foto_pk):
    foto = get_object_or_404(FotoPresupuesto.objects.defer("imagen", "miniatura"), pk=foto_pk)
    foto.nota = request.POST.get("nota", "").strip()[:300]
    foto.save(update_fields=["nota"])
    if request.headers.get("X-Requested-With") == "fetch":
        return JsonResponse({"ok": True})
    messages.success(request, "Nota de la foto guardada.")
    return redirect(reverse("presupuesto_detalle", args=[foto.presupuesto_id]) + "#fotos")


@login_required
@require_POST
def presupuesto_foto_borrar(request, foto_pk):
    foto = get_object_or_404(FotoPresupuesto.objects.defer("imagen", "miniatura"), pk=foto_pk)
    pk = foto.presupuesto_id
    foto.delete()
    messages.success(request, "Foto eliminada.")
    return redirect(reverse("presupuesto_detalle", args=[pk]) + "#fotos")


# ----------------------------------------------------------------- Facturas
@login_required
def facturas(request):
    qs = Factura.objects.select_related("orden__vehiculo__cliente")
    if request.GET.get("pendientes"):
        qs = qs.filter(pagada=False)
    return render(request, "taller/facturas.html", {"facturas": qs[:300]})


@login_required
def factura_detalle(request, pk):
    f = get_object_or_404(Factura.objects.select_related("orden__vehiculo__cliente"), pk=pk)
    form = PagoForm(request.POST or None, instance=f)
    if request.method == "POST" and form.is_valid():
        f = form.save(commit=False)
        f.aplicar_comision()
        if f.pagada and not f.fecha_pago:
            f.fecha_pago = timezone.localdate()
        elif not f.pagada:
            f.fecha_pago = None
        f.save()
        messages.success(request, "Pago registrado.")
        return redirect(f)
    return render(request, "taller/factura_detalle.html", {"f": f, "orden": f.orden, "form": form})


@login_required
def factura_pdf(request, pk):
    f = get_object_or_404(Factura, pk=pk)
    resp = HttpResponse(generar_pdf(f), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{f.folio}.pdf"'
    return resp


@login_required
@require_POST
def factura_enviar(request, pk):
    f = get_object_or_404(Factura, pk=pk)
    c = f.orden.cliente
    if not c.correo:
        messages.error(request, "El cliente no tiene correo registrado.")
        return redirect(f)
    from django.conf import settings

    from .correo import construir

    def conf_nombre():
        return Configuracion.actual().nombre_taller

    enlace = request.build_absolute_uri(reverse("factura_publica", args=[f.token]))
    v = f.orden.vehiculo
    msg = construir(f"Invoice {f.folio} - {conf_nombre()}",
                    f"Hi {c.nombre},\n\nYour invoice {f.folio} for ${f.total:,.2f} for your {v.anio} {v.marca} {v.modelo} "
                    f"is ready.\n\nView or download it here:\n{enlace}\n\nThank you for trusting us with your vehicle.",
                    [c.correo], idioma="en")
    if settings.CORREO_ADJUNTA_ARCHIVOS:
        msg.attach(f"Invoice-{f.folio}.pdf", generar_pdf(f), "application/pdf")
    if not settings.CORREO_CONFIGURADO:
        messages.error(request, "La factura NO se envió: el correo del sistema todavía no está configurado. "
                                "Ve a Configuración → Taller y facturación para ver cómo activarlo.")
        return redirect(f)
    try:
        msg.send()
    except Exception as e:  # noqa: BLE001 - se muestra al usuario cualquier falla del proveedor
        Mensaje.objects.create(cliente=c, canal="correo", tipo="factura", destino=c.correo, asunto=msg.subject,
                               cuerpo=msg.body, estatus="error", detalle=str(e)[:300])
        messages.error(request, f"La factura NO se envió. El servicio de correo respondió: {str(e)[:200]}")
        return redirect(f)
    Mensaje.objects.create(cliente=c, canal="correo", tipo="factura", destino=c.correo, asunto=msg.subject,
                           cuerpo=msg.body, estatus="enviado")
    messages.success(request, f"Factura enviada a {c.correo}.")
    return redirect(f)


# -------------------------------------------------- Recordatorios y promos
@login_required
def recordatorios(request):
    hoy = timezone.localdate()
    pendientes = list(Recordatorio.objects.filter(estatus=Recordatorio.PENDIENTE).select_related(
        "vehiculo__cliente", "tipo_servicio"))
    for r in pendientes:
        r.ya_vence = r.vence(hoy)
    pendientes.sort(key=lambda r: (not r.ya_vence, r.fecha_objetivo or hoy))
    enviados = Recordatorio.objects.filter(estatus=Recordatorio.ENVIADO).select_related(
        "vehiculo__cliente", "tipo_servicio").order_by("-enviado_en")[:50]
    return render(request, "taller/recordatorios.html", {"pendientes": pendientes, "enviados": enviados})


@login_required
@require_POST
def recordatorios_enviar(request):
    ids = request.POST.getlist("ids") if "seleccion" in request.POST else []
    if "seleccion" in request.POST and not ids:
        messages.warning(request, "No marcaste ningún recordatorio.")
        return redirect("recordatorios")
    avisados, n = mensajeria.procesar_recordatorios(forzar_ids=[int(i) for i in ids] if ids else None)
    messages.success(request, f"{avisados} recordatorios enviados ({n} mensajes).")
    return redirect("recordatorios")


@login_required
@require_POST
def recordatorio_descartar(request, pk):
    r = get_object_or_404(Recordatorio, pk=pk)
    r.estatus = Recordatorio.DESCARTADO
    r.save(update_fields=["estatus"])
    return redirect(request.POST.get("next") or "recordatorios")


@login_required
def promociones(request):
    form = PromocionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Promoción creada.")
        return redirect("promociones")
    promos = list(Promocion.objects.all()[:50])
    for p in promos:
        p.num_destinatarios = len(p.destinatarios())
    return render(request, "taller/promociones.html", {"promos": promos, "form": form})


@login_required
@require_POST
def promocion_enviar(request, pk):
    p = get_object_or_404(Promocion, pk=pk)
    clientes, n = mensajeria.enviar_promocion(p)
    messages.success(request, f"Promoción enviada a {clientes} clientes ({n} mensajes).")
    return redirect("promociones")


@login_required
def bitacora(request):
    return render(request, "taller/bitacora.html", {"mensajes": Mensaje.objects.select_related("cliente")[:300]})


# ------------------------------------------------------------ Configuración
from django.contrib.admin.views.decorators import staff_member_required  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402

from .forms import ClaveForm, ConfiguracionForm, TipoServicioForm, UsuarioForm  # noqa: E402
from .models import Configuracion, TipoServicio  # noqa: E402


@staff_member_required(login_url="login")
def configuracion(request):
    form = ConfiguracionForm(request.POST or None, instance=Configuracion.actual())
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Configuración guardada.")
        return redirect("configuracion")
    from django.conf import settings
    return render(request, "taller/config_general.html", {
        "form": form, "seccion": "general", "correo_configurado": settings.CORREO_CONFIGURADO,
        "remitente": settings.DEFAULT_FROM_EMAIL})


@staff_member_required(login_url="login")
def tipos_servicio(request, pk=None):
    tipo = get_object_or_404(TipoServicio, pk=pk) if pk else None
    form = TipoServicioForm(request.POST or None, instance=tipo)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Servicio guardado.")
        return redirect("tipos_servicio")
    return render(request, "taller/config_servicios.html", {
        "form": form, "tipo": tipo, "tipos": TipoServicio.objects.all(), "seccion": "servicios"})


@staff_member_required(login_url="login")
def usuarios(request):
    form = UsuarioForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        u = form.save()
        messages.success(request, f"Usuario {u.username} creado.")
        return redirect("usuarios")
    return render(request, "taller/config_usuarios.html", {
        "form": form, "usuarios": User.objects.order_by("username"), "seccion": "usuarios"})


@staff_member_required(login_url="login")
def usuario_editar(request, pk):
    u = get_object_or_404(User, pk=pk)
    form = ClaveForm(u, request.POST or None)
    if request.method == "POST":
        if "estado" in request.POST:
            if u == request.user:
                messages.error(request, "No puedes desactivar tu propio usuario.")
            else:
                u.is_active = not u.is_active
                u.save(update_fields=["is_active"])
                messages.success(request, f"Usuario {'activado' if u.is_active else 'desactivado'}.")
            return redirect("usuarios")
        if form.is_valid():
            form.save()
            messages.success(request, f"Contraseña de {u.username} actualizada.")
            return redirect("usuarios")
    return render(request, "taller/config_usuario.html", {"form": form, "u": u, "seccion": "usuarios"})


# ------------------------------------------------------------- Catálogo de servicios con precio

from .forms import ServicioCatalogoForm  # noqa: E402
from .models import ServicioCatalogo  # noqa: E402


def catalogo_para_editor():
    """Servicios activos que se ofrecen al armar presupuestos y órdenes."""
    servicios = sorted(ServicioCatalogo.objects.filter(activo=True), key=lambda s: (s.orden_categoria, s.nombre))
    return [s.como_dict() for s in servicios]


@login_required
def catalogo(request, pk=None):
    servicio = get_object_or_404(ServicioCatalogo, pk=pk) if pk else None
    puede_editar = request.user.is_staff
    form = ServicioCatalogoForm(request.POST or None, instance=servicio) if puede_editar else None
    if request.method == "POST":
        if not puede_editar:
            messages.error(request, "Solo un administrador puede cambiar el catálogo.")
            return redirect("catalogo")
        if form.is_valid():
            s = form.save()
            messages.success(request, f"“{s.nombre}” guardado en el catálogo.")
            return redirect("catalogo")
    servicios = list(ServicioCatalogo.objects.select_related("tipo_servicio"))
    grupos = []
    for clave, nombre in ServicioCatalogo.CATEGORIAS:
        lista = [s for s in servicios if s.categoria == clave]
        if lista:
            grupos.append({"clave": clave, "nombre": nombre, "servicios": lista})
    return render(request, "taller/catalogo.html", {
        "grupos": grupos, "form": form, "servicio": servicio, "puede_editar": puede_editar,
        "total": len(servicios), "activos": sum(s.activo for s in servicios)})


@login_required
@require_POST
def catalogo_agregar(request):
    """Alta rápida desde la pantalla de presupuesto u orden (responde JSON)."""
    datos = request.POST.copy()
    datos.setdefault("activo", "on")
    form = ServicioCatalogoForm(datos)
    form.fields["tipo_servicio"].required = False
    if form.is_valid():
        s = form.save()
        return JsonResponse({"ok": True, "servicio": s.como_dict()})
    return JsonResponse({"ok": False, "errores": {k: [str(e) for e in v] for k, v in form.errors.items()}}, status=400)


# ----------------------------------------------------- Fotos de la orden
@login_required
@require_POST
def orden_fotos_subir(request, pk):
    """Fotos del trabajo (antes/después). Mismo flujo que las fotos del presupuesto."""
    from .fotos import MAX_FOTOS, procesar
    from .models import FotoOrden

    orden = get_object_or_404(OrdenServicio, pk=pk)
    ajax = request.headers.get("X-Requested-With") == "fetch"
    archivos = request.FILES.getlist("fotos")
    nota = request.POST.get("nota", "").strip()[:300]
    errores, nuevas = [], []
    if not archivos:
        errores.append("No se recibió ninguna foto.")
    for a in archivos:
        if orden.fotos.count() >= MAX_FOTOS:
            errores.append(f"Máximo {MAX_FOTOS} fotos por orden.")
            break
        try:
            grande, mini, ancho, alto = procesar(a)
        except ValidationError as exc:
            errores.append(f"{a.name}: {exc.messages[0]}")
            continue
        nuevas.append(FotoOrden.objects.create(orden=orden, imagen=grande, miniatura=mini, ancho=ancho, alto=alto,
                                               nota=nota))
    if ajax:
        return JsonResponse({"ok": not errores, "errores": errores, "subidas": len(nuevas)},
                            status=200 if nuevas or not errores else 400)
    for err in errores:
        messages.error(request, err)
    if nuevas:
        messages.success(request, f"{len(nuevas)} foto(s) agregada(s).")
    return redirect(reverse("orden_detalle", args=[orden.pk]) + "#fotos")


@login_required
def orden_foto_ver(request, foto_pk, tamano="grande"):
    from .models import FotoOrden
    return _respuesta_foto(get_object_or_404(FotoOrden, pk=foto_pk), tamano)


@login_required
@require_POST
def orden_foto_nota(request, foto_pk):
    from .models import FotoOrden

    foto = get_object_or_404(FotoOrden.objects.defer("imagen", "miniatura"), pk=foto_pk)
    foto.nota = request.POST.get("nota", "").strip()[:300]
    foto.save(update_fields=["nota"])
    if request.headers.get("X-Requested-With") == "fetch":
        return JsonResponse({"ok": True})
    messages.success(request, "Nota de la foto guardada.")
    return redirect(reverse("orden_detalle", args=[foto.orden_id]) + "#fotos")


@login_required
@require_POST
def orden_foto_borrar(request, foto_pk):
    from .models import FotoOrden

    foto = get_object_or_404(FotoOrden.objects.defer("imagen", "miniatura"), pk=foto_pk)
    pk = foto.orden_id
    foto.delete()
    messages.success(request, "Foto eliminada.")
    return redirect(reverse("orden_detalle", args=[pk]) + "#fotos")


# ------------------------------------------- Historial de servicio del vehículo
def _visitas(v, solo_terminadas):
    """Órdenes del historial con sus fotos (de la orden y del presupuesto del que salió)."""
    visitas = []
    for o in v.ordenes_historial(solo_terminadas):
        o.lista_fotos = o.fotos_historial()
        visitas.append(o)
    return visitas


def _resumen(v, visitas):
    from decimal import Decimal

    fechas = [o.fecha_entrada for o in visitas]
    return {
        "visitas": len(visitas),
        "primera": min(fechas) if fechas else None,
        "ultima": max(fechas) if fechas else None,
        "fotos": sum(len(o.lista_fotos) for o in visitas),
        "invertido": sum((o.factura.total for o in visitas if hasattr(o, "factura")), Decimal("0")),
        "proximos": list(v.recordatorios.filter(estatus__in=[Recordatorio.PENDIENTE, Recordatorio.ENVIADO])
                         .select_related("tipo_servicio").order_by("fecha_objetivo")),
    }


@login_required
def historial_elegir(request):
    """Buscar un auto para ver su historial (entrada del menú lateral)."""
    q = request.GET.get("q", "").strip()
    qs = Vehiculo.objects.select_related("cliente")
    if q:
        qs = qs.filter(Q(vin__icontains=q) | Q(placas__icontains=q) | Q(modelo__icontains=q) | Q(marca__icontains=q)
                       | Q(cliente__nombre__icontains=q) | Q(cliente__apellidos__icontains=q)
                       | Q(cliente__telefono__icontains=q))
    return render(request, "taller/orden_elegir.html", {"vehiculos": qs.order_by("cliente__nombre")[:100], "q": q,
                                                        "modo": "historial_elegir"})


@login_required
def vehiculo_historial(request, pk):
    v = get_object_or_404(Vehiculo.objects.select_related("cliente"), pk=pk)
    visitas = _visitas(v, solo_terminadas=False)
    return render(request, "taller/vehiculo_historial.html", {
        "v": v, "visitas": visitas, "r": _resumen(v, [o for o in visitas if o.estatus in ("terminada", "facturada")]),
        "enlace_cliente": request.build_absolute_uri(reverse("historial_publico", args=[v.token_historial])),
        "envios": v.cliente.mensajes.filter(tipo="historial")[:10],
    })


def _pdf_historial(v, precios):
    from .factura_pdf import generar_pdf_historial

    resp = HttpResponse(generar_pdf_historial(v, incluir_precios=precios), content_type="application/pdf")
    nombre = f"Service-History-{v.anio}-{v.marca}-{v.modelo}-{v.vin[-6:]}".replace(" ", "-")
    resp["Content-Disposition"] = f'inline; filename="{nombre}.pdf"'
    return resp


@login_required
def vehiculo_historial_pdf(request, pk):
    return _pdf_historial(get_object_or_404(Vehiculo.objects.select_related("cliente"), pk=pk),
                          request.GET.get("precios") != "0")


def _correos_extra(texto):
    """Separa y valida las direcciones extra (coma, punto y coma, espacio o renglón)."""
    import re

    from django.core.validators import validate_email

    buenos, malos = [], []
    for c in re.split(r"[\s,;]+", texto or ""):
        c = c.strip().strip("<>").lower()
        if not c:
            continue
        try:
            validate_email(c)
        except ValidationError:
            malos.append(c)
        else:
            if c not in buenos:
                buenos.append(c)
    return buenos, malos


@login_required
@require_POST
def vehiculo_historial_enviar(request, pk):
    from django.conf import settings

    from .correo import construir
    from .models import Configuracion

    v = get_object_or_404(Vehiculo.objects.select_related("cliente"), pk=pk)
    c = v.cliente
    volver = reverse("vehiculo_historial", args=[v.pk])
    extra, malos = _correos_extra(request.POST.get("otros", ""))
    if malos:
        messages.error(request, "No se envió nada. Revisa estas direcciones: " + ", ".join(malos))
        return redirect(volver + "#enviar")
    al_cliente = request.POST.get("al_cliente") == "1" and c.correo
    destinos = ([c.correo.lower()] if al_cliente else []) + [x for x in extra if x != (c.correo or "").lower()]
    if not destinos:
        messages.error(request, "Marca al cliente o escribe al menos una dirección de correo.")
        return redirect(volver + "#enviar")
    if len(destinos) > 10:
        messages.error(request, "Máximo 10 direcciones por envío.")
        return redirect(volver + "#enviar")
    if not settings.CORREO_CONFIGURADO:
        messages.error(request, "El historial NO se envió: el correo del sistema todavía no está configurado. "
                                "Ve a Configuración → Taller y facturación para ver cómo activarlo.")
        return redirect(volver + "#enviar")
    if not v.ordenes_historial(solo_terminadas=True).exists():
        messages.error(request, "Este auto todavía no tiene órdenes terminadas o facturadas para enviar.")
        return redirect(volver)

    precios = request.POST.get("precios") == "1"
    enlace = request.build_absolute_uri(reverse("historial_publico", args=[v.token_historial]))
    if not precios:
        enlace += "?prices=0"
    taller = Configuracion.actual().nombre_taller
    auto = f"{v.anio} {v.marca} {v.modelo}"
    nota = request.POST.get("nota", "").strip()[:1000]
    n = v.ordenes_historial(solo_terminadas=True).count()
    cuerpo = (f"{auto} (VIN {v.vin}): {n} service visit{'s' if n != 1 else ''} on record, with the work performed, "
              "parts installed and photos of each repair.\n\n"
              + (f"{nota}\n\n" if nota else "")
              + f"View, download or print the full service history here:\n{enlace}\n\n"
              "If you have any questions, just reply to this email or give us a call.")
    asunto = f"Service history - {auto} - {taller}"
    enviados, fallas = [], []
    for destino in destinos:
        if destino == (c.correo or "").lower():
            saludo = f"Hi {c.nombre},\n\nHere is the complete service history of your "
        else:
            saludo = f"Hello,\n\n{taller} is sharing the service history of the "
        msg = construir(asunto, saludo + cuerpo, [destino], idioma="en")
        if settings.CORREO_ADJUNTA_ARCHIVOS:
            from .factura_pdf import generar_pdf_historial
            msg.attach("Service-History.pdf", generar_pdf_historial(v, incluir_precios=precios), "application/pdf")
        try:
            msg.send()
        except Exception as e:  # noqa: BLE001 - se muestra al usuario cualquier falla del proveedor
            fallas.append(destino)
            Mensaje.objects.create(cliente=c, canal="correo", tipo="historial", destino=destino, asunto=asunto,
                                   cuerpo=msg.body, estatus="error", detalle=str(e)[:300])
            continue
        enviados.append(destino)
        Mensaje.objects.create(cliente=c, canal="correo", tipo="historial", destino=destino, asunto=asunto,
                               cuerpo=msg.body, estatus="enviado")
    if enviados:
        messages.success(request, "Historial enviado a " + ", ".join(enviados) + ".")
    if fallas:
        messages.error(request, "NO se pudo enviar a " + ", ".join(fallas) + ". Revisa la bitácora de Mensajes.")
    return redirect(volver)


def _texto_historial(request):
    from .textos_cliente import textos_historial

    idioma = request.GET.get("lang") or request.COOKIES.get("idioma_cliente") or "en"
    return textos_historial(idioma)


def _pagina_historial(request, v, tx, precios, base, extra_url=""):
    """Página del historial para el cliente. `base` es la ruta de donde cuelgan el PDF y las fotos."""
    visitas = _visitas(v, solo_terminadas=True)
    resp = render(request, "taller/historial_publico.html", {
        "v": v, "visitas": visitas, "r": _resumen(v, visitas), "tx": tx, "precios": precios,
        "foto_auto": _foto_vehiculo(v), "hoy": timezone.localdate(), "base": base, "extra_url": extra_url})
    return _recordar_idioma(request, resp, tx)


def _recordar_idioma(request, resp, tx):
    if request.GET.get("lang") in ("en", "es"):
        resp.set_cookie("idioma_cliente", tx["lang"], max_age=365 * 86400, samesite="Lax")
    return resp


def historial_publico(request, token):
    """Historial de servicio para el cliente (o quien él autorice), sin login, por enlace secreto."""
    v = get_object_or_404(Vehiculo.objects.select_related("cliente"), token_historial=token)
    precios = request.GET.get("prices") != "0"
    return _pagina_historial(request, v, _texto_historial(request), precios,
                             reverse("historial_publico", args=[token]), "" if precios else "prices=0")


def historial_publico_pdf(request, token):
    v = get_object_or_404(Vehiculo.objects.select_related("cliente"), token_historial=token)
    return _pdf_historial(v, request.GET.get("prices") != "0")


def _foto_historial(v, origen, foto_pk, tamano):
    """Foto del historial: 'v' = foto principal del auto, 'o' = foto de la orden, 'e' = foto del presupuesto.
    De las órdenes y presupuestos, solo los de órdenes terminadas del auto."""
    from .models import FotoOrden

    terminadas = [OrdenServicio.TERMINADA, OrdenServicio.FACTURADA]
    if origen == "v":
        foto = get_object_or_404(FotoVehiculo, pk=foto_pk, vehiculo=v)
    elif origen == "o":
        foto = get_object_or_404(FotoOrden, pk=foto_pk, orden__vehiculo=v, orden__estatus__in=terminadas)
    else:
        foto = get_object_or_404(FotoPresupuesto, pk=foto_pk, presupuesto__orden__vehiculo=v,
                                 presupuesto__orden__estatus__in=terminadas)
    return _respuesta_foto(foto, tamano)


def historial_publico_foto(request, token, origen, foto_pk, tamano="grande"):
    return _foto_historial(get_object_or_404(Vehiculo, token_historial=token), origen, foto_pk, tamano)


# ------------------------------------------------- Código QR del historial
def _idioma_qr(request):
    """Idioma elegido por el cliente; la primera vez, el de su celular (inglés si no es español)."""
    idioma = request.GET.get("lang") or request.COOKIES.get("idioma_cliente")
    if idioma not in ("en", "es"):
        idioma = "es" if request.headers.get("Accept-Language", "").strip().lower().startswith("es") else "en"
    return idioma


def historial_qr(request, token):
    """Lo que abre el cliente al leer el código QR de su auto. El taller decide si está activo y si muestra
    importes; ninguna de las dos cosas se puede cambiar desde la dirección."""
    from .textos_cliente import textos_historial

    v = get_object_or_404(Vehiculo.objects.select_related("cliente"), token_qr=token)
    tx = textos_historial(_idioma_qr(request))
    if not v.qr_activo:
        resp = _recordar_idioma(request, render(request, "taller/qr_inactivo.html", {"tx": tx}, status=403), tx)
    else:
        resp = _pagina_historial(request, v, tx, v.qr_precios, reverse("historial_qr", args=[token]))
    resp["Cache-Control"] = "private, no-store"  # si el taller lo desactiva, deja de verse de inmediato
    return resp


def historial_qr_pdf(request, token):
    v = get_object_or_404(Vehiculo.objects.select_related("cliente"), token_qr=token, qr_activo=True)
    return _pdf_historial(v, v.qr_precios)


def historial_qr_foto(request, token, origen, foto_pk, tamano="grande"):
    return _foto_historial(get_object_or_404(Vehiculo, token_qr=token, qr_activo=True), origen, foto_pk, tamano)


def _enlace_qr(request, v):
    return request.build_absolute_uri(reverse("historial_qr", args=[v.token_qr]))


@login_required
def vehiculo_qr(request, pk):
    from django.utils.safestring import mark_safe

    from . import qr

    v = get_object_or_404(Vehiculo.objects.select_related("cliente"), pk=pk)
    enlace = _enlace_qr(request, v)
    return render(request, "taller/vehiculo_qr.html", {
        "v": v, "enlace": enlace, "qr_svg": mark_safe(qr.svg(enlace)),  # noqa: S308 - lo genera el sistema
        "visitas": v.ordenes_historial(solo_terminadas=True).count()})


@login_required
def vehiculo_qr_png(request, pk):
    from . import qr

    v = get_object_or_404(Vehiculo, pk=pk)
    resp = HttpResponse(qr.png(_enlace_qr(request, v)), content_type="image/png")
    nombre = f"QR-{v.anio}-{v.marca}-{v.modelo}-{v.vin[-6:]}".replace(" ", "-")
    resp["Content-Disposition"] = f'attachment; filename="{nombre}.png"'
    return resp


@login_required
@require_POST
def vehiculo_qr_ajustes(request, pk):
    from .models import nuevo_token_qr

    v = get_object_or_404(Vehiculo, pk=pk)
    accion = request.POST.get("accion")
    if accion == "activar":
        v.qr_activo = True
        messages.success(request, "Código QR activado: el cliente ya puede ver su historial.")
    elif accion == "desactivar":
        v.qr_activo = False
        messages.success(request, "Código QR desactivado: quien lo lea ya no verá el historial.")
    elif accion == "importes":
        v.qr_precios = not v.qr_precios
        messages.success(request, "El historial del QR ahora " + ("muestra" if v.qr_precios else "NO muestra")
                         + " los importes.")
    elif accion == "nuevo":
        v.token_qr = nuevo_token_qr()
        v.qr_activo = False
        messages.success(request, "Se generó un código QR nuevo. El anterior ya no funciona. Actívalo o envíalo "
                                  "cuando quieras.")
    v.save(update_fields=["qr_activo", "qr_precios", "token_qr"])
    return redirect("vehiculo_qr", pk=v.pk)


@login_required
@require_POST
def vehiculo_qr_enviar(request, pk):
    """Manda al cliente el código QR por correo. Enviarlo lo activa."""
    from django.conf import settings
    from django.core.validators import validate_email

    from . import qr
    from .correo import construir
    from .textos_cliente import correo_qr

    v = get_object_or_404(Vehiculo.objects.select_related("cliente"), pk=pk)
    c = v.cliente
    volver = redirect("vehiculos" if request.POST.get("desde") == "catalogo" else reverse("vehiculo_qr", args=[v.pk]))
    destino = request.POST.get("correo", "").strip()
    try:
        validate_email(destino)
    except ValidationError:
        messages.error(request, "El código QR NO se envió: escribe un correo válido.")
        return volver
    if not v.ordenes_historial(solo_terminadas=True).exists():
        messages.error(request, "El código QR NO se envió: este auto todavía no tiene órdenes terminadas o "
                                "facturadas, y el cliente vería un historial vacío.")
        return volver
    if not settings.CORREO_CONFIGURADO:
        messages.error(request, "El código QR NO se envió: el correo del sistema todavía no está configurado. "
                                "Ve a Configuración → Taller y facturación para ver cómo activarlo.")
        return volver

    antes = (v.qr_activo, v.qr_precios)
    v.qr_activo, v.qr_precios = True, request.POST.get("precios") == "1"
    v.save(update_fields=["qr_activo", "qr_precios"])
    enlace = _enlace_qr(request, v)
    idioma = "es" if request.POST.get("idioma") == "es" else "en"
    asunto, texto, html = correo_qr(v, enlace, idioma)
    msg = construir(asunto, texto, [destino], idioma=idioma, cuerpo_html=html)
    if settings.CORREO_ADJUNTA_ARCHIVOS:
        msg.attach("Service-History-QR.png", qr.png(enlace), "image/png")
    registro = {"cliente": c, "canal": "correo", "tipo": "historial", "destino": destino, "asunto": asunto,
                "cuerpo": msg.body}
    try:
        msg.send()
    except Exception as e:  # noqa: BLE001 - se muestra al usuario cualquier falla del proveedor
        v.qr_activo, v.qr_precios = antes  # no salió: el QR queda como estaba
        v.save(update_fields=["qr_activo", "qr_precios"])
        Mensaje.objects.create(**registro, estatus="error", detalle=str(e)[:300])
        messages.error(request, f"El código QR NO se envió. El servicio de correo respondió: {str(e)[:200]}")
        return volver
    Mensaje.objects.create(**registro, estatus="enviado")
    messages.success(request, f"Código QR de {v.anio} {v.marca} {v.modelo} enviado a {destino}. Ya está activo.")
    return volver
