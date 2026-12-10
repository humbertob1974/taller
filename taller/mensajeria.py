"""Envío de mensajes por correo, SMS y WhatsApp.

Cada canal tiene un adaptador. Sin credenciales configuradas, SMS y WhatsApp quedan
"simulados": se guardan en la bitácora pero no salen. El correo usa el backend de Django
(consola en desarrollo, SMTP si EMAIL_HOST está definido).
"""
import base64
from datetime import timedelta
import json
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import Configuracion, Mensaje, Recordatorio


def _twilio(destino, cuerpo, remitente):
    sid, token = settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN
    if not (sid and token and remitente):
        return "simulado", "Twilio sin configurar"
    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    datos = urllib.parse.urlencode({"To": destino, "From": remitente, "Body": cuerpo}).encode()
    req = urllib.request.Request(url, data=datos, method="POST")
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{sid}:{token}".encode()).decode())
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return "enviado", json.loads(resp.read()).get("sid", "")
    except urllib.error.HTTPError as e:
        return "error", f"Twilio {e.code}: {e.read()[:200].decode(errors='ignore')}"
    except urllib.error.URLError as e:
        return "error", f"Sin conexión con Twilio: {e.reason}"


def enviar(cliente, canal, asunto, cuerpo, tipo="otro", recordatorio=None, promocion=None):
    conf = Configuracion.actual()
    if canal == "correo":
        destino = cliente.correo
        firma = f"\n\n{conf.nombre_taller}\n{conf.telefono}\n{conf.direccion}".rstrip()
        try:
            send_mail(asunto, cuerpo + firma, settings.DEFAULT_FROM_EMAIL, [destino])
            smtp = settings.EMAIL_BACKEND.endswith("smtp.EmailBackend")
            estatus, detalle = ("enviado", "") if smtp else ("simulado", "Correo en consola (sin SMTP)")
        except Exception as e:  # noqa: BLE001 - se registra cualquier falla del servidor de correo
            estatus, detalle = "error", str(e)[:300]
    elif canal == "sms":
        destino = cliente.telefono
        texto = f"{conf.nombre_taller}: {cuerpo}\nResponde STOP para no recibir más mensajes."
        estatus, detalle = _twilio(destino, texto, settings.TWILIO_SMS_FROM)
        cuerpo = texto
    elif canal == "whatsapp":
        destino = cliente.numero_whatsapp
        remitente = settings.TWILIO_WHATSAPP_FROM
        estatus, detalle = _twilio(f"whatsapp:{destino}", f"{conf.nombre_taller}: {cuerpo}",
                                   f"whatsapp:{remitente}" if remitente else "")
    else:
        raise ValueError(f"Canal desconocido: {canal}")
    return Mensaje.objects.create(cliente=cliente, canal=canal, tipo=tipo, destino=destino or "", asunto=asunto,
                                  cuerpo=cuerpo, estatus=estatus, detalle=detalle,
                                  recordatorio=recordatorio, promocion=promocion)


def texto_recordatorio(rec):
    conf = Configuracion.actual()
    v, c = rec.vehiculo, rec.vehiculo.cliente
    partes = []
    if rec.fecha_objetivo:
        partes.append(f"alrededor del {rec.fecha_objetivo:%d/%m/%Y}")
    if rec.distancia_objetivo:
        partes.append(f"a las {rec.distancia_objetivo:,} {conf.unidad_distancia}")
    cuando = " o ".join(partes)
    return (f"Hola {c.nombre}, a su {v.anio} {v.marca} {v.modelo} le toca {rec.tipo_servicio.nombre.lower()} "
            f"{cuando}. Llámenos al {conf.telefono or 'taller'} para agendar su cita.")


def procesar_recordatorios(hoy=None, forzar_ids=None):
    """Envía los recordatorios que ya vencen. Devuelve (recordatorios_avisados, mensajes)."""
    hoy = hoy or timezone.localdate()
    qs = Recordatorio.objects.filter(estatus=Recordatorio.PENDIENTE, vehiculo__activo=True).select_related(
        "vehiculo__cliente", "tipo_servicio")
    if forzar_ids:
        qs = qs.filter(pk__in=forzar_ids)
    avisados, mensajes = 0, 0
    for rec in qs:
        if not forzar_ids and not rec.vence(hoy):
            continue
        cliente = rec.vehiculo.cliente
        canales = cliente.canales_permitidos()
        if not canales:
            continue
        cuerpo = texto_recordatorio(rec)
        for canal in canales:
            enviar(cliente, canal, f"Servicio programado: {rec.tipo_servicio.nombre}", cuerpo,
                   tipo="recordatorio", recordatorio=rec)
            mensajes += 1
        rec.estatus = Recordatorio.ENVIADO
        rec.enviado_en = timezone.now()
        rec.save(update_fields=["estatus", "enviado_en"])
        avisados += 1
    return avisados, mensajes


def enviar_promocion(promo):
    """Envía una promoción a sus destinatarios por todos sus canales con consentimiento."""
    clientes, mensajes = 0, 0
    for cliente in promo.destinatarios():
        canales = cliente.canales_permitidos(marketing=True)
        if not canales:
            continue
        for canal in canales:
            enviar(cliente, canal, promo.titulo, promo.texto_para(cliente), tipo="promocion", promocion=promo)
            mensajes += 1
        clientes += 1
    promo.ultimo_envio = timezone.now()
    promo.save(update_fields=["ultimo_envio"])
    return clientes, mensajes


def promociones_de_la_semana(hoy=None):
    """Promociones vigentes que no se han enviado en los últimos 6 días."""
    from .models import Promocion

    hoy = hoy or timezone.localdate()
    hace_6 = timezone.now() - timedelta(days=6)
    return [p for p in Promocion.objects.filter(activa=True, vigente_desde__lte=hoy, vigente_hasta__gte=hoy)
            if not p.ultimo_envio or p.ultimo_envio < hace_6]
