"""Backend de correo por la API REST de EmailJS, conectado a la cuenta de Gmail del taller.

Render Free bloquea SMTP, así que el correo sale por HTTPS a EmailJS, que lo envía desde Gmail.
Plan gratuito de EmailJS: 200 correos al mes, sin archivos adjuntos y 50 KB por correo; por eso la
factura se manda como enlace seguro al PDF y el logo va como imagen pública.

Variables: EMAILJS_SERVICE_ID, EMAILJS_TEMPLATE_ID, EMAILJS_PUBLIC_KEY, EMAILJS_PRIVATE_KEY.
La plantilla de EmailJS debe usar: To Email {{to_email}}, Subject {{subject}}, From Name {{from_name}},
Reply To {{reply_to}} y como contenido {{{message_html}}}.
"""
import json
import os
import urllib.error
import urllib.request
from email.utils import parseaddr

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

URL = "https://api.emailjs.com/api/v1.0/email/send"


def url_publica(ruta):
    host = os.environ.get("SITE_URL") or (
        f"https://{os.environ['RENDER_EXTERNAL_HOSTNAME']}" if os.environ.get("RENDER_EXTERNAL_HOSTNAME") else "")
    return f"{host.rstrip('/')}{ruta}" if host else ""


class EmailJSBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        enviados = 0
        logo = url_publica("/static/taller/logo.png")
        for msg in email_messages:
            nombre, correo = parseaddr(msg.from_email or settings.DEFAULT_FROM_EMAIL)
            html = next((c for c, t in getattr(msg, "alternatives", []) if t == "text/html"), "")
            html = html.replace("cid:logo", logo) if logo else html.replace('<img src="cid:logo"', '<img alt=""')
            for destino in msg.to:
                datos = {
                    "service_id": settings.EMAILJS_SERVICE_ID,
                    "template_id": settings.EMAILJS_TEMPLATE_ID,
                    "user_id": settings.EMAILJS_PUBLIC_KEY,
                    "accessToken": settings.EMAILJS_PRIVATE_KEY,
                    "template_params": {
                        # Alias por si la plantilla usa otro nombre en "To Email" ({{email}}, {{to}}, etc.)
                        "to_email": parseaddr(destino)[1],
                        "email": parseaddr(destino)[1],
                        "to": parseaddr(destino)[1],
                        "user_email": parseaddr(destino)[1],
                        "recipient": parseaddr(destino)[1],
                        "to_name": parseaddr(destino)[0] or parseaddr(destino)[1],
                        "name": nombre or "",
                        "title": msg.subject,
                        "message": html or msg.body.replace("\n", "<br>"),
                        "subject": msg.subject,
                        "from_name": nombre or "",
                        "reply_to": correo,
                        "message_html": html or msg.body.replace("\n", "<br>"),
                        "message_text": msg.body,
                    },
                }
                req = urllib.request.Request(URL, data=json.dumps(datos).encode(), method="POST")
                req.add_header("Content-Type", "application/json")
                try:
                    with urllib.request.urlopen(req, timeout=20):
                        enviados += 1
                except urllib.error.HTTPError as e:
                    detalle = e.read()[:300].decode(errors="ignore")
                    if not self.fail_silently:
                        raise RuntimeError(f"EmailJS rechazó el correo ({e.code}): {detalle}") from e
                except urllib.error.URLError as e:
                    if not self.fail_silently:
                        raise RuntimeError(f"No hay conexión con EmailJS: {e.reason}") from e
        return enviados
