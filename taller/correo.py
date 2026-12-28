"""Correos en HTML con el logo del taller incrustado."""
from email.mime.image import MIMEImage
from pathlib import Path

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils.html import escape, linebreaks, urlize

from .models import Configuracion

LOGO = Path(__file__).resolve().parent / "static" / "taller" / "logo.png"


def construir(asunto, texto, destinatarios, idioma="es", cuerpo_html=None):
    """cuerpo_html (ya escapado) reemplaza al texto en la versión HTML cuando se necesita otro diseño."""
    conf = Configuracion.actual()
    pie = " · ".join(x for x in [conf.direccion, conf.telefono, conf.sitio_web] if x)
    html = f"""<!DOCTYPE html><html lang="{idioma}"><body style="margin:0;background:#f4f6fa;font-family:Arial,Helvetica,sans-serif;color:#101828">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f6fa;padding:24px 0"><tr><td align="center">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width:600px;background:#fff;border-radius:14px;overflow:hidden;border:1px solid #e4e8ef">
<tr><td style="background:#0a0a0c;padding:22px;text-align:center"><img src="cid:logo" alt="{escape(conf.nombre_taller)}" width="150" style="display:block;margin:0 auto"></td></tr>
<tr><td style="height:4px;line-height:4px;font-size:0;background:linear-gradient(90deg,#00a8ee 0 33%,#0035a3 33% 66%,#fe0016 66%);background-color:#0035a3">&nbsp;</td></tr>
<tr><td style="padding:28px 32px;font-size:15px;line-height:1.6"><h2 style="margin:0 0 14px;font-size:19px">{escape(asunto)}</h2>{cuerpo_html or linebreaks(urlize(escape(texto)))}</td></tr>
<tr><td style="padding:16px 32px;background:#f9fafb;color:#667085;font-size:12px;text-align:center"><b>{escape(conf.nombre_taller)}</b><br>{escape(pie)}</td></tr>
</table></td></tr></table></body></html>"""
    firma = f"\n\n{conf.nombre_taller}\n{pie}".rstrip()
    msg = EmailMultiAlternatives(asunto, texto + firma, settings.DEFAULT_FROM_EMAIL, destinatarios)
    msg.attach_alternative(html, "text/html")
    msg.mixed_subtype = "related"
    if LOGO.exists():
        img = MIMEImage(LOGO.read_bytes())
        img.add_header("Content-ID", "<logo>")
        img.add_header("Content-Disposition", "inline", filename="logo.png")
        msg.attach(img)
    return msg
