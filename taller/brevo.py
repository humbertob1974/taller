"""Backend de correo por la API HTTP de Brevo (plan gratuito: 300 correos al día).

Render Free bloquea los puertos SMTP (25, 465, 587), así que el correo sale por HTTPS.
Variables: BREVO_API_KEY y DEFAULT_FROM_EMAIL (remitente verificado en Brevo).
"""
import base64
import json
import os
import urllib.error
import urllib.request
from email.utils import parseaddr

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

URL = "https://api.brevo.com/v3/smtp/email"


def url_publica(ruta):
    host = os.environ.get("SITE_URL") or (
        f"https://{os.environ['RENDER_EXTERNAL_HOSTNAME']}" if os.environ.get("RENDER_EXTERNAL_HOSTNAME") else "")
    return f"{host.rstrip('/')}{ruta}" if host else ""


class BrevoBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        enviados = 0
        for msg in email_messages:
            nombre, correo = parseaddr(msg.from_email or settings.DEFAULT_FROM_EMAIL)
            datos = {
                "sender": {"email": correo, **({"name": nombre} if nombre else {})},
                "to": [{"email": parseaddr(d)[1]} for d in msg.to],
                "subject": msg.subject,
                "textContent": msg.body,
            }
            for contenido, tipo in getattr(msg, "alternatives", []):
                if tipo == "text/html":
                    logo = url_publica(settings.STATIC_URL.rstrip("/") + "/taller/logo.png") if settings.STATIC_URL.startswith("/") \
                        else url_publica("/static/taller/logo.png")
                    datos["htmlContent"] = contenido.replace("cid:logo", logo) if logo else contenido
            adjuntos = []
            for a in msg.attachments:
                if isinstance(a, tuple):  # (nombre, contenido, mimetype)
                    nombre_a, contenido, _ = a
                    if isinstance(contenido, str):
                        contenido = contenido.encode()
                    adjuntos.append({"name": nombre_a, "content": base64.b64encode(contenido).decode()})
                # Las imágenes incrustadas (logo) se sustituyen por su URL pública.
            if adjuntos:
                datos["attachment"] = adjuntos
            req = urllib.request.Request(URL, data=json.dumps(datos).encode(), method="POST")
            req.add_header("api-key", settings.BREVO_API_KEY)
            req.add_header("content-type", "application/json")
            req.add_header("accept", "application/json")
            try:
                with urllib.request.urlopen(req, timeout=20):
                    enviados += 1
            except urllib.error.HTTPError as e:
                detalle = e.read()[:300].decode(errors="ignore")
                if not self.fail_silently:
                    raise RuntimeError(f"Brevo rechazó el correo ({e.code}): {detalle}") from e
            except urllib.error.URLError as e:
                if not self.fail_silently:
                    raise RuntimeError(f"No hay conexión con Brevo: {e.reason}") from e
        return enviados
