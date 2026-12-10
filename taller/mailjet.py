"""Backend de correo por la API HTTP de Mailjet (plan gratuito: 200 correos al día, 6,000 al mes).

Render Free bloquea los puertos SMTP (25, 465, 587), así que el correo sale por HTTPS.
Variables: MAILJET_API_KEY, MAILJET_SECRET_KEY y DEFAULT_FROM_EMAIL (remitente verificado en Mailjet).
"""
import base64
import json
import urllib.error
import urllib.request
from email.utils import parseaddr

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

URL = "https://api.mailjet.com/v3.1/send"


def _b64(contenido):
    if isinstance(contenido, str):
        contenido = contenido.encode()
    return base64.b64encode(contenido).decode()


class MailjetBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        enviados = 0
        for msg in email_messages:
            nombre, correo = parseaddr(msg.from_email or settings.DEFAULT_FROM_EMAIL)
            m = {
                "From": {"Email": correo, **({"Name": nombre} if nombre else {})},
                "To": [{"Email": parseaddr(d)[1]} for d in msg.to],
                "Subject": msg.subject,
                "TextPart": msg.body,
            }
            for contenido, tipo in getattr(msg, "alternatives", []):
                if tipo == "text/html":
                    m["HTMLPart"] = contenido
            adjuntos, incrustados = [], []
            for a in msg.attachments:
                if isinstance(a, tuple):  # (nombre, contenido, mimetype)
                    nombre_a, contenido, tipo = a
                    adjuntos.append({"ContentType": tipo or "application/octet-stream", "Filename": nombre_a,
                                     "Base64Content": _b64(contenido)})
                elif a.get("Content-ID"):  # imagen incrustada (logo)
                    incrustados.append({"ContentType": a.get_content_type(), "Filename": a.get_filename() or "logo.png",
                                        "ContentID": a["Content-ID"].strip("<>"),
                                        "Base64Content": _b64(a.get_payload(decode=True))})
            if adjuntos:
                m["Attachments"] = adjuntos
            if incrustados:
                m["InlinedAttachments"] = incrustados
            req = urllib.request.Request(URL, data=json.dumps({"Messages": [m]}).encode(), method="POST")
            credenciales = f"{settings.MAILJET_API_KEY}:{settings.MAILJET_SECRET_KEY}".encode()
            req.add_header("Authorization", "Basic " + base64.b64encode(credenciales).decode())
            req.add_header("Content-Type", "application/json")
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    respuesta = json.loads(resp.read() or b"{}")
                estado = (respuesta.get("Messages") or [{}])[0].get("Status")
                if estado and estado != "success":
                    raise RuntimeError(f"Mailjet no aceptó el correo: {json.dumps(respuesta)[:300]}")
                enviados += 1
            except urllib.error.HTTPError as e:
                detalle = e.read()[:300].decode(errors="ignore")
                if not self.fail_silently:
                    raise RuntimeError(f"Mailjet rechazó el correo ({e.code}): {detalle}") from e
            except urllib.error.URLError as e:
                if not self.fail_silently:
                    raise RuntimeError(f"No hay conexión con Mailjet: {e.reason}") from e
        return enviados
