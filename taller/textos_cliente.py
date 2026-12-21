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
    },
}


def textos_historial(idioma):
    from .models import Configuracion

    tx = dict(TEXTOS_HISTORIAL.get(idioma, TEXTOS_HISTORIAL["en"]))
    tx["disclaimer"] = tx["disclaimer"].format(taller=Configuracion.actual().nombre_taller)
    return tx
