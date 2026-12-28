"""Textos de la página pública del presupuesto en inglés (por defecto) y español.
Lo que escribe el taller (descripciones, notas de fotos, trabajo propuesto) se muestra tal cual."""

TEXTOS = {
    "en": {
        "lang": "en", "otro_idioma": "es", "otro_idioma_nombre": "Español",
        "estimate": "Estimate", "prepared_for": "Prepared for", "vehicle": "Vehicle", "odometer": "Odometer",
        "estimated_total": "Estimated total", "valid_until": "Valid until", "approved": "✓ Approved",
        "declined": "Declined", "work_order": "Work order opened", "approve_or_decline": "Approve or decline",
        "download_pdf": "Download / print PDF", "call": "Call", "email_us": "Email us",
        "what_we_found": "What we found", "photo": "photo", "photos": "photos", "enlarge": "Enlarge photo",
        "vehicle_photo": "Vehicle photo", "your_request": "Your request", "recommended_work": "Recommended work",
        "parts_and_labor": "Parts and labor", "description": "Description", "qty": "Qty", "amount": "Amount",
        "parts": "Parts", "labor": "Labor", "shop_supplies": "Shop supplies", "loyal_discount": "Loyal customer discount",
        "sales_tax": "Sales tax",
        "disclaimer": "This is an estimate, not an invoice. Any additional parts or labor found during the repair "
                      "will be quoted and approved by you before any work is done.",
        "thanks_approved": "Thank you! Your estimate is approved. We'll contact you shortly to schedule the work.",
        "thanks_declined": "Got it, this estimate was declined. If you have questions or want changes, "
                           "send us a comment below.",
        "thanks_comment": "Thanks! We received your message and will get back to you soon.",
        "questions_or_changes": "Questions or changes?", "your_answer": "Your answer", "your_name": "Your name",
        "comments": "Comments or questions", "optional": "(optional)",
        "comments_placeholder": "e.g. Please go ahead with the brakes, I'll wait on the gasket.",
        "approve_estimate": "✓ Approve estimate", "decline": "Decline", "send_comment": "Send comment only",
        "confirm_approve": "Approve estimate {folio} for {total}?", "confirm_decline": "Decline estimate {folio}?",
        "questions": "Questions?",
        "converted_text": "This estimate was approved and a work order is open. You can still send us a message.",
        "your_message": "Your message", "send_message": "Send message", "comment": "Comment",
        "write_first": "Please write your comment here first", "privacy": "Privacy",
        "close": "Close", "previous": "Previous", "next": "Next", "fecha_hora": "m/d/Y g:i A",
    },
    "es": {
        "lang": "es", "otro_idioma": "en", "otro_idioma_nombre": "English",
        "estimate": "Presupuesto", "prepared_for": "Preparado para", "vehicle": "Vehículo", "odometer": "Odómetro",
        "estimated_total": "Total estimado", "valid_until": "Válido hasta", "approved": "✓ Aprobado",
        "declined": "Rechazado", "work_order": "Orden de trabajo abierta", "approve_or_decline": "Aprobar o rechazar",
        "download_pdf": "Descargar / imprimir PDF", "call": "Llamar al", "email_us": "Escríbenos",
        "what_we_found": "Lo que encontramos", "photo": "foto", "photos": "fotos", "enlarge": "Ampliar foto",
        "vehicle_photo": "Foto del vehículo", "your_request": "Lo que nos pidió",
        "recommended_work": "Trabajo recomendado", "parts_and_labor": "Partes y mano de obra",
        "description": "Descripción", "qty": "Cant.", "amount": "Importe", "parts": "Partes", "labor": "Mano de obra",
        "shop_supplies": "Consumibles", "loyal_discount": "Descuento cliente frecuente", "sales_tax": "Impuesto (sales tax)",
        "disclaimer": "Esto es un presupuesto, no una factura. Si durante la reparación encontramos partes o trabajo "
                      "adicional, se lo cotizaremos y usted lo aprobará antes de hacerlo.",
        "thanks_approved": "¡Gracias! Su presupuesto quedó aprobado. Le contactaremos pronto para programar el trabajo.",
        "thanks_declined": "Entendido, el presupuesto quedó rechazado. Si tiene preguntas o quiere cambios, "
                           "envíenos un comentario abajo.",
        "thanks_comment": "¡Gracias! Recibimos su mensaje y le responderemos pronto.",
        "questions_or_changes": "¿Preguntas o cambios?", "your_answer": "Su respuesta", "your_name": "Su nombre",
        "comments": "Comentarios o preguntas", "optional": "(opcional)",
        "comments_placeholder": "Ej.: Adelante con los frenos, el empaque lo dejamos para después.",
        "approve_estimate": "✓ Aprobar presupuesto", "decline": "Rechazar", "send_comment": "Solo enviar comentario",
        "confirm_approve": "¿Aprobar el presupuesto {folio} por {total}?",
        "confirm_decline": "¿Rechazar el presupuesto {folio}?", "questions": "¿Preguntas?",
        "converted_text": "Este presupuesto fue aprobado y ya hay una orden de trabajo. Puede enviarnos un mensaje.",
        "your_message": "Su mensaje", "send_message": "Enviar mensaje", "comment": "Comentario",
        "write_first": "Primero escriba aquí su comentario", "privacy": "Privacidad",
        "close": "Cerrar", "previous": "Anterior", "next": "Siguiente", "fecha_hora": "d/m/Y g:i A",
    },
}


def textos(idioma):
    return TEXTOS.get(idioma, TEXTOS["en"])


# Servicios programados que trae el sistema, para la página en inglés. Los que agregue el taller salen tal cual.
SERVICIOS_EN = {
    "Cambio de aceite y filtro": "Engine oil and filter change",
    "Filtro de aire del motor": "Engine air filter",
    "Microfiltro de cabina": "Cabin microfilter",
    "Líquido de frenos": "Brake fluid",
    "Bujías": "Spark plugs",
    "Revisión de frenos": "Brake inspection",
    "Rotación y revisión de llantas": "Tire rotation and inspection",
    "Inspección general (vehicle check)": "General inspection (vehicle check)",
    "Refrigerante": "Coolant",
    "Aceite de transmisión automática": "Automatic transmission fluid",
    "Inspección estatal de Texas": "Texas state inspection",
}

TEXTOS_HISTORIAL = {
    "en": {
        "lang": "en", "otro_idioma": "es", "otro_idioma_nombre": "Español",
        "title": "Service history", "subtitle": "Complete record of the service performed on this vehicle",
        "owner": "Owner", "vehicle": "Vehicle", "plate": "Plate", "engine": "Engine", "odometer": "Odometer",
        "visits": "Service visits", "first_visit": "First visit", "last_visit": "Last visit",
        "last_odometer": "Last recorded odometer", "invested": "Total invested", "photos": "Photos",
        "download_pdf": "Download / print PDF", "call": "Call", "email_us": "Email us",
        "upcoming": "Upcoming maintenance", "service": "Service", "due": "Due", "or": "or",
        "record": "Service record", "repair_order": "Repair order", "invoice": "Invoice",
        "concern": "Customer concern", "diagnosis": "Diagnosis", "work": "Work performed",
        "parts_labor": "Parts and labor", "scheduled": "Scheduled maintenance", "recommended": "Recommended",
        "parts": "Parts", "labor": "Labor", "shop_supplies": "Shop supplies", "qty": "Qty", "total": "Total",
        "no_visits": "There are no completed services on record for this vehicle yet.",
        "issued": "Report generated on", "enlarge": "Enlarge photo", "vehicle_photo": "Vehicle photo",
        "close": "Close", "previous": "Previous", "next": "Next", "privacy": "Privacy", "fecha": "m/d/Y",
        "disclaimer": "This report reflects the service records of {taller} for this vehicle. "
                      "Work performed at other shops is not included.",
        "qr_off_title": "This QR code is not active",
        "qr_off_text": "Please contact us and we will gladly share your vehicle's service history with you.",
    },
    "es": {
        "lang": "es", "otro_idioma": "en", "otro_idioma_nombre": "English",
        "title": "Historial de servicio", "subtitle": "Registro completo del servicio realizado a este vehículo",
        "owner": "Propietario", "vehicle": "Vehículo", "plate": "Placas", "engine": "Motor", "odometer": "Odómetro",
        "visits": "Visitas de servicio", "first_visit": "Primera visita", "last_visit": "Última visita",
        "last_odometer": "Último odómetro registrado", "invested": "Total invertido", "photos": "Fotos",
        "download_pdf": "Descargar / imprimir PDF", "call": "Llamar al", "email_us": "Escríbenos",
        "upcoming": "Próximos mantenimientos", "service": "Servicio", "due": "Vence", "or": "o",
        "record": "Registro de servicios", "repair_order": "Orden de servicio", "invoice": "Factura",
        "concern": "Motivo de la visita", "diagnosis": "Diagnóstico", "work": "Trabajo realizado",
        "parts_labor": "Partes y mano de obra", "scheduled": "Mantenimiento programado", "recommended": "Recomendado",
        "parts": "Partes", "labor": "Mano de obra", "shop_supplies": "Consumibles", "qty": "Cant.", "total": "Total",
        "no_visits": "Todavía no hay servicios terminados registrados para este vehículo.",
        "issued": "Reporte generado el", "enlarge": "Ampliar foto", "vehicle_photo": "Foto del vehículo",
        "close": "Cerrar", "previous": "Anterior", "next": "Siguiente", "privacy": "Privacidad", "fecha": "d/m/Y",
        "disclaimer": "Este reporte refleja los registros de servicio de {taller} para este vehículo. "
                      "No incluye trabajos hechos en otros talleres.",
        "qr_off_title": "Este código QR no está activo",
        "qr_off_text": "Comuníquese con nosotros y con gusto le compartiremos el historial de servicio de su vehículo.",
    },
}


def textos_historial(idioma):
    from .models import Configuracion

    tx = dict(TEXTOS_HISTORIAL.get(idioma, TEXTOS_HISTORIAL["en"]))
    tx["disclaimer"] = tx["disclaimer"].format(taller=Configuracion.actual().nombre_taller)
    return tx


CORREO_QR = {
    "en": {
        "asunto": "Your vehicle's service QR code - {auto}",
        "saludo": "Dear {cliente},",
        "intro": "{taller} has sent you the service QR code for your {auto} (VIN {vin}).",
        "uso": "Scan it with your phone's camera to view your vehicle's complete service history: work performed, "
               "parts installed, photos and upcoming maintenance. It is available in English and Spanish.",
        "boton": "View my service history",
        "movil": "Reading this on your phone? Just tap the button.",
        "guardar": "This code is personal to your vehicle. Keep this email: the same code will always show your "
                   "latest service record. Anyone you share it with will be able to see this history.",
        "cierre": "If you have any questions, simply reply to this email or give us a call.",
        "firma": "Sincerely,", "enlace": "View your service history here:",
    },
    "es": {
        "asunto": "Código QR de servicio de su auto - {auto}",
        "saludo": "Estimado(a) {cliente}:",
        "intro": "{taller} le ha enviado el código QR de servicio de su {auto} (VIN {vin}).",
        "uso": "Escanéelo con la cámara de su celular para consultar el historial completo de servicio de su "
               "vehículo: trabajos realizados, partes instaladas, fotos y próximos mantenimientos. Está disponible "
               "en español e inglés.",
        "boton": "Ver mi historial de servicio",
        "movil": "¿Está leyendo este correo en su celular? Solo toque el botón.",
        "guardar": "Este código es exclusivo de su vehículo. Conserve este correo: el mismo código siempre mostrará "
                   "su historial más reciente. Cualquier persona con quien lo comparta podrá ver este historial.",
        "cierre": "Si tiene alguna pregunta, responda a este correo o llámenos.",
        "firma": "Atentamente,", "enlace": "Consulte su historial de servicio aquí:",
    },
}


def correo_qr(v, enlace, idioma):
    """Asunto, texto plano y HTML del correo formal que entrega el código QR del auto."""
    from django.utils.html import escape

    from . import qr
    from .models import Configuracion

    taller = Configuracion.actual().nombre_taller
    datos = {"cliente": v.cliente.nombre_completo, "auto": f"{v.anio} {v.marca} {v.modelo}", "vin": v.vin,
             "taller": taller}
    t = {k: x.format(**datos) for k, x in CORREO_QR[idioma].items()}
    destino = f"{enlace}?lang={idioma}"
    texto = "\n\n".join([t["saludo"], t["intro"], t["uso"], f"{t['enlace']}\n{destino}", t["guardar"], t["cierre"],
                         f"{t['firma']}\n{taller}"])
    e = {k: escape(x) for k, x in t.items()}
    html = (f"<p>{e['saludo']}</p><p>{e['intro']}</p><p>{e['uso']}</p>{qr.tabla_html(enlace)}"
            f'<p style="text-align:center;margin:18px 0 8px"><a href="{escape(destino)}" style="display:inline-block;'
            "background:#0035a3;color:#ffffff;text-decoration:none;font-weight:bold;padding:13px 26px;"
            f'border-radius:10px">{e["boton"]}</a></p>'
            f'<p style="text-align:center;color:#667085;font-size:13px;margin:0 0 20px">{e["movil"]}</p>'
            f"<p>{e['guardar']}</p><p>{e['cierre']}</p><p>{e['firma']}<br><b>{escape(taller)}</b></p>")
    return t["asunto"], texto, html
