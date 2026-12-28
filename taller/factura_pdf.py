"""Genera la factura en PDF (formato carta) con ReportLab."""
from io import BytesIO
from xml.sax.saxutils import escape as e

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from pathlib import Path

from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

LOGO = Path(__file__).resolve().parent / "static" / "taller" / "logo-grande.png"
AZUL, CELESTE, ROJO = colors.HexColor("#0035a3"), colors.HexColor("#00a8ee"), colors.HexColor("#fe0016")

from .models import Configuracion


TIPO_CORTO = {"parte": "Parts", "mano_obra": "Labor", "consumible": "Shop supplies"}
PAGO_EN = {"efectivo": "Cash", "tarjeta": "Credit card", "cheque": "Check", "transferencia": "Transfer / Zelle", "otro": "Other"}


def pct(v):
    return f"{v.normalize():f}" if v == v.to_integral() else f"{v:g}"


def dinero(v):
    return f"${v:,.2f}"


def _estilos():
    st = getSampleStyleSheet()
    return st, st["Normal"].clone("chico", fontSize=9, leading=11), st["Normal"].clone("nombre", fontSize=13, leading=15, spaceAfter=3)


def _documento(buf, titulo):
    return SimpleDocTemplate(buf, pagesize=letter, leftMargin=0.6 * inch, rightMargin=0.6 * inch,
                             topMargin=0.6 * inch, bottomMargin=0.6 * inch, title=titulo)


def _encabezado(conf, cuadro_derecho, chico, nombre):
    """Logo, datos del taller, cuadro con título/folio y la franja de colores de la marca."""
    logo = Image(str(LOGO), width=1.05 * inch, height=1.05 * inch * 910 / 1042) if LOGO.exists() else ""
    encabezado = [
        [logo, [Paragraph(f"<b>{e(conf.nombre_taller)}</b>", nombre),
                Paragraph(f"{e(conf.direccion)}<br/>{e(conf.telefono)} {e(conf.correo)}<br/>"
                          + (f"Sales tax permit: {e(conf.permiso_sales_tax)}" if conf.permiso_sales_tax else ""), chico)],
         Paragraph(cuadro_derecho, chico)],
    ]
    t = Table(encabezado, colWidths=[1.25 * inch, 3.05 * inch, 3.0 * inch])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (0, 0), 0)]))
    franja = Table([["", "", ""]], colWidths=[7.3 * inch / 3] * 3, rowHeights=[4])
    franja.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), CELESTE), ("BACKGROUND", (1, 0), (1, 0), AZUL),
                                ("BACKGROUND", (2, 0), (2, 0), ROJO), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    return [t, Spacer(1, 8), franja, Spacer(1, 12)]


def _cliente_vehiculo(conf, c, v, odometro, chico, titulo_cliente="Bill to"):
    datos = [
        [Paragraph("<br/>".join(x for x in [f"<b>{titulo_cliente}</b>", e(c.nombre_completo), e(c.empresa), e(c.direccion),
                                             e(f"{c.telefono} {c.correo}".strip())] if x), chico),
         Paragraph(f"<b>Vehicle</b><br/>{v.anio} {e(v.marca)} {e(v.modelo)} {e(v.chasis)}<br/>VIN: {v.vin}<br/>"
                   f"Plate: {v.placas or '—'}<br/>Odometer: {odometro:,} {conf.unidad_distancia}",
                   chico)],
    ]
    t = Table(datos, colWidths=[3.65 * inch, 3.65 * inch])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, colors.grey), ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.grey),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return [t, Spacer(1, 10)]


def _renglones(renglones, chico):
    filas = [["Type", "Description", "Part #", "Qty/Hrs", "Price", "Amount"]]
    for r in renglones:
        filas.append([TIPO_CORTO[r.tipo], Paragraph(e(r.descripcion), chico), r.numero_parte,
                      f"{r.cantidad:g}", dinero(r.precio_unitario), dinero(r.importe)])
    t = Table(filas, colWidths=[1.0 * inch, 2.9 * inch, 1.0 * inch, 0.6 * inch, 0.9 * inch, 0.9 * inch], repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0a0a0c")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return [t, Spacer(1, 10)]


def generar_pdf(factura):
    conf = Configuracion.actual()
    orden = factura.orden
    v = orden.vehiculo
    c = v.cliente
    buf = BytesIO()
    doc = _documento(buf, f"Invoice {factura.folio}")
    st, chico, nombre = _estilos()
    elems = _encabezado(conf, f"<b><font size=15>INVOICE</font></b><br/>No. <b>{factura.folio}</b><br/>"
                              f"Date: {factura.fecha:%m/%d/%Y}<br/>Work order: {orden.folio}", chico, nombre)
    elems += _cliente_vehiculo(conf, c, v, orden.kilometraje_entrada, chico)

    if orden.queja_cliente or orden.trabajo_realizado:
        texto = ""
        if orden.queja_cliente:
            texto += f"<b>Customer concern:</b> {e(orden.queja_cliente)}<br/>"
        if orden.trabajo_realizado:
            texto += f"<b>Work performed:</b> {e(orden.trabajo_realizado)}"
        elems += [Paragraph(texto, chico), Spacer(1, 8)]

    elems += _renglones(orden.renglones.all(), chico)

    tot = [["Parts", dinero(factura.subtotal_partes)],
           ["Labor", dinero(factura.subtotal_mano_obra)],
           ["Shop supplies", dinero(factura.subtotal_consumibles)]]
    if factura.descuento:
        tot.append(["Loyal customer discount", f"-{dinero(factura.descuento)}"])
    tot.append([f"Sales tax {factura.tasa_impuesto:g}% on {dinero(factura.base_gravable)}", dinero(factura.impuesto)])
    estilo = [("ALIGN", (1, 0), (1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 9)]
    if factura.comision_tarjeta:
        tot.append(["Subtotal", dinero(factura.total_sin_comision)])
        tot.append([f"Credit card processing fee ({pct(factura.comision_pct)}%)", dinero(factura.comision_tarjeta)])
        fila = len(tot) - 1
        estilo += [("TEXTCOLOR", (0, fila), (-1, fila), ROJO), ("FONTNAME", (0, fila), (-1, fila), "Helvetica-Bold")]
    tot.append(["TOTAL", dinero(factura.total)])
    estilo += [("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("FONTSIZE", (0, -1), (-1, -1), 11),
               ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black)]
    t = Table(tot, colWidths=[2.6 * inch, 1.2 * inch], hAlign="RIGHT")
    t.setStyle(TableStyle(estilo))
    elems += [t, Spacer(1, 6)]
    if factura.comision_tarjeta:
        aviso = st["Normal"].clone("aviso", fontSize=10, leading=13, textColor=ROJO, borderColor=ROJO, borderWidth=1,
                                   borderPadding=6, backColor=colors.HexColor("#fff1f2"))
        elems += [Spacer(1, 4), Paragraph(
            f"<b>PAID WITH CREDIT CARD.</b> A {pct(factura.comision_pct)}% credit card processing fee "
            f"({dinero(factura.comision_tarjeta)}) was added to this invoice.", aviso), Spacer(1, 10)]
    if factura.pagada:
        estado = "PAID"
        if factura.fecha_pago:
            estado += f" on {factura.fecha_pago:%m/%d/%Y}"
        if factura.metodo_pago:
            estado += f" \u2014 Payment method: {PAGO_EN.get(factura.metodo_pago, '')}"
    else:
        estado = "BALANCE DUE"
    elems.append(Paragraph(f"<b>Status:</b> {estado}", chico))
    if not conf.gravar_mano_obra:
        elems.append(Paragraph("Repair labor is separately stated and is not subject to Texas sales tax.", chico))
    if orden.recomendaciones:
        elems += [Spacer(1, 8), Paragraph(f"<b>Recommendations:</b> {e(orden.recomendaciones)}", chico)]
    if conf.terminos_factura:
        elems += [Spacer(1, 12), Paragraph(e(conf.terminos_factura), chico)]
    def sello(canvas, documento):
        if not factura.pagada:
            return
        canvas.saveState()
        w, h = letter
        canvas.translate(w / 2, h / 2)
        canvas.rotate(35)
        canvas.setFillColor(colors.Color(0.85, 0.0, 0.05, alpha=0.28))
        canvas.setStrokeColor(colors.Color(0.85, 0.0, 0.05, alpha=0.4))
        canvas.setLineWidth(6)
        canvas.roundRect(-190, -62, 380, 124, 18, stroke=1, fill=0)
        canvas.setFont("Helvetica-Bold", 110)
        canvas.drawCentredString(0, -38, "PAID")
        detalle = " \u00b7 ".join(x for x in [
            f"{factura.fecha_pago:%m/%d/%Y}" if factura.fecha_pago else "",
            PAGO_EN.get(factura.metodo_pago, "").upper()] if x)
        if detalle:
            canvas.setFont("Helvetica-Bold", 14)
            canvas.drawCentredString(0, -56, detalle)
        canvas.restoreState()

    doc.build(elems, onFirstPage=sello, onLaterPages=sello)
    return buf.getvalue()


def generar_pdf_presupuesto(p):
    """Presupuesto (estimate) en inglés con el mismo diseño de la factura."""
    conf = Configuracion.actual()
    v = p.vehiculo
    c = v.cliente
    t = p.calcular_totales()
    buf = BytesIO()
    doc = _documento(buf, f"Estimate {p.folio}")
    st, chico, nombre = _estilos()
    elems = _encabezado(conf, f"<b><font size=15>ESTIMATE</font></b><br/>No. <b>{p.folio}</b><br/>"
                              f"Date: {p.fecha:%m/%d/%Y}<br/>Valid until: {p.valido_hasta:%m/%d/%Y}", chico, nombre)
    elems += _cliente_vehiculo(conf, c, v, p.kilometraje, chico, titulo_cliente="Prepared for")

    if p.queja_cliente or p.trabajo_propuesto:
        texto = ""
        if p.queja_cliente:
            texto += f"<b>Customer request:</b> {e(p.queja_cliente)}<br/>"
        if p.trabajo_propuesto:
            texto += f"<b>Recommended work:</b> {e(p.trabajo_propuesto)}"
        elems += [Paragraph(texto, chico), Spacer(1, 8)]

    elems += _renglones(p.renglones.all(), chico)

    tot = [["Parts", dinero(t["partes"])], ["Labor", dinero(t["mano_obra"])],
           ["Shop supplies", dinero(t["consumibles"])]]
    if t["descuento"]:
        tot.append(["Loyal customer discount", f"-{dinero(t['descuento'])}"])
    tot.append([f"Sales tax {t['tasa']:g}% on {dinero(t['base_gravable'])}", dinero(t["impuesto"])])
    tot.append(["ESTIMATED TOTAL", dinero(t["total"])])
    tabla = Table(tot, colWidths=[2.6 * inch, 1.2 * inch], hAlign="RIGHT")
    tabla.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 9),
                               ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("FONTSIZE", (0, -1), (-1, -1), 11),
                               ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black)]))
    elems += [tabla, Spacer(1, 10)]
    if not conf.gravar_mano_obra:
        elems.append(Paragraph("Repair labor is separately stated and is not subject to Texas sales tax.", chico))
    elems += [Spacer(1, 6), Paragraph(
        f"This is an estimate, not an invoice. Prices are valid until {p.valido_hasta:%m/%d/%Y}. "
        "Additional parts or labor found during the repair will be quoted and approved by you before any work is done.",
        chico)]
    if conf.comision_tarjeta_pct:
        elems.append(Paragraph(f"Payments by credit card include a {pct(conf.comision_tarjeta_pct)}% processing fee.", chico))
    elems += [Spacer(1, 26), Paragraph("Customer approval: ______________________________ &nbsp;&nbsp; "
                                       "Date: ______________", chico)]
    if conf.terminos_factura:
        elems += [Spacer(1, 12), Paragraph(e(conf.terminos_factura), chico)]
    elems += _fotos_pdf(p, st, chico)
    doc.build(elems)
    return buf.getvalue()


def _fotos_pdf(p, st, chico):
    """Página(s) con las fotos del vehículo, dos por renglón, con la nota de cada una."""
    from reportlab.platypus import KeepTogether, PageBreak

    fotos = list(p.fotos.defer("miniatura"))
    if not fotos:
        return []
    ancho_celda = 3.55 * inch
    celdas = []
    for f in fotos:
        k = min(ancho_celda / max(f.ancho, 1), 2.7 * inch / max(f.alto, 1))
        img = Image(BytesIO(bytes(f.imagen)), width=f.ancho * k, height=f.alto * k)
        celdas.append([img, Paragraph(e(f.nota), chico)] if f.nota else [img])
    filas = [celdas[i:i + 2] + ([""] if len(celdas[i:i + 2]) == 1 else []) for i in range(0, len(celdas), 2)]
    tabla = Table(filas, colWidths=[ancho_celda + 0.1 * inch] * 2)
    tabla.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 12)]))
    titulo = st["Heading2"].clone("fotos", textColor=AZUL)
    return [PageBreak(), KeepTogether([Paragraph(f"Vehicle photos · {p.folio}", titulo), Spacer(1, 4)]), tabla]



ESTATUS_EN = {"abierta": "OPEN", "en_proceso": "IN PROGRESS", "terminada": "COMPLETED",
              "facturada": "INVOICED", "cancelada": "CANCELLED"}


def _seccion(titulo, texto, st, chico):
    """Bloque con título en azul de la marca y el texto en un recuadro suave."""
    cab = st["Normal"].clone("seccion", fontName="Helvetica-Bold", fontSize=9, textColor=colors.white)
    t = Table([[Paragraph(titulo.upper(), cab)], [Paragraph(e(texto).replace("\n", "<br/>"), chico)]],
              colWidths=[7.3 * inch])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), AZUL), ("BOX", (0, 0), (-1, -1), 0.5, AZUL),
                           ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#f4f7fc")),
                           ("TOPPADDING", (0, 0), (-1, 0), 3), ("BOTTOMPADDING", (0, 0), (-1, 0), 3),
                           ("TOPPADDING", (0, 1), (-1, 1), 4), ("BOTTOMPADDING", (0, 1), (-1, 1), 5)]))
    return [t, Spacer(1, 5)]


def generar_pdf_orden(orden):
    """Orden de servicio (repair order) en inglés con el diseño de la factura y espacios de firma."""
    from reportlab.platypus import KeepTogether

    conf = Configuracion.actual()
    v = orden.vehiculo
    c = v.cliente
    t = orden.calcular_totales()
    buf = BytesIO()
    doc = _documento(buf, f"Repair Order {orden.folio}")
    st, chico, nombre = _estilos()
    estatus = ESTATUS_EN.get(orden.estatus, orden.estatus.upper())
    color_est = "#fe0016" if orden.estatus == "cancelada" else "#0035a3"
    elems = _encabezado(conf, f"<b><font size=15>REPAIR ORDER</font></b><br/>No. <b>{orden.folio}</b><br/>"
                              f"Date in: {orden.fecha_entrada:%m/%d/%Y}<br/>"
                              f"Technician: {e(orden.tecnico) or '—'}<br/>"
                              f"Status: <font color='{color_est}'><b>{estatus}</b></font>", chico, nombre)

    # Cliente y vehículo, con más datos del auto que en la factura.
    extra = " · ".join(x for x in [f"Color: {e(v.color)}" if v.color else "", f"Engine: {e(v.motor)}" if v.motor else ""] if x)
    datos = [[
        Paragraph("<br/>".join(x for x in ["<b>Customer</b>", e(c.nombre_completo), e(c.empresa), e(c.direccion),
                                            e(c.telefono), e(c.correo)] if x), chico),
        Paragraph(f"<b>Vehicle</b><br/>{v.anio} {e(v.marca)} {e(v.modelo)} {e(v.chasis)}<br/>VIN: {v.vin}<br/>"
                  f"Plate: {e(v.placas) or '—'}" + (f"<br/>{extra}" if extra else "")
                  + f"<br/>Odometer in: <b>{orden.kilometraje_entrada:,} {conf.unidad_distancia}</b>", chico)]]
    tabla = Table(datos, colWidths=[3.65 * inch, 3.65 * inch])
    tabla.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, colors.grey), ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.grey),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    elems += [tabla, Spacer(1, 10)]

    for titulo, texto in [("Customer concern", orden.queja_cliente), ("Diagnosis", orden.diagnostico),
                          ("Work performed", orden.trabajo_realizado)]:
        if texto:
            elems += _seccion(titulo, texto, st, chico)

    renglones = list(orden.renglones.all())
    if renglones:
        elems += _renglones(renglones, chico)
        tot = [["Parts", dinero(t["partes"])], ["Labor", dinero(t["mano_obra"])],
               ["Shop supplies", dinero(t["consumibles"])]]
        if t["descuento"]:
            tot.append(["Loyal customer discount", f"-{dinero(t['descuento'])}"])
        tot.append([f"Sales tax {t['tasa']:g}% on {dinero(t['base_gravable'])}", dinero(t["impuesto"])])
        tot.append(["ESTIMATED TOTAL", dinero(t["total"])])
        tt = Table(tot, colWidths=[2.6 * inch, 1.2 * inch], hAlign="RIGHT")
        tt.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 9),
                                ("TOPPADDING", (0, 0), (-1, -2), 1), ("BOTTOMPADDING", (0, 0), (-1, -2), 1),
                                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("FONTSIZE", (0, -1), (-1, -1), 11),
                                ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black)]))
        elems += [tt, Spacer(1, 8)]
    else:
        elems += [Paragraph("<i>No parts or labor have been added to this order yet.</i>", chico), Spacer(1, 8)]

    servicios = ", ".join(s.nombre for s in orden.servicios.all())
    if servicios:
        elems += [Paragraph(f"<b>Scheduled maintenance:</b> {e(servicios)}", chico), Spacer(1, 4)]
    if orden.recomendaciones:
        elems += _seccion("Recommended for next visit", orden.recomendaciones, st, chico)

    # Autorización y firmas.
    aviso = ("I hereby authorize the repair work described above, together with the necessary parts and materials, "
             "and grant permission to operate the vehicle for testing and inspection. Any additional work will be "
             "quoted and approved by me before it is performed. An express mechanic's lien is acknowledged on the "
             "vehicle to secure the amount of repairs. The shop is not responsible for loss or damage to the vehicle "
             "or articles left in it in case of fire, theft or causes beyond its control.")
    if not conf.gravar_mano_obra:
        aviso += " Repair labor is separately stated and is not subject to Texas sales tax."
    if conf.comision_tarjeta_pct:
        aviso += f" Payments by credit card include a {pct(conf.comision_tarjeta_pct)}% processing fee."
    linea = "_" * 38
    firmas = Table([
        [Paragraph("<b>Customer authorization (drop-off)</b>", chico), Paragraph("<b>Vehicle received by customer (pick-up)</b>", chico)],
        [Paragraph(f"<br/>{linea}<br/>Signature", chico), Paragraph(f"<br/>{linea}<br/>Signature", chico)],
        [Paragraph("Date: ______________ &nbsp; Odometer: __________", chico),
         Paragraph("Date: ______________ &nbsp; Odometer: __________", chico)],
    ], colWidths=[3.65 * inch, 3.65 * inch])
    firmas.setStyle(TableStyle([("BOX", (0, 0), (0, -1), 0.5, colors.grey), ("BOX", (1, 0), (1, -1), 0.5, colors.grey),
                                ("LINEBELOW", (0, 0), (-1, 0), 2, CELESTE), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    bloque = [Spacer(1, 2), Paragraph("<b>AUTHORIZATION</b>", chico), Spacer(1, 2),
              Paragraph(aviso, chico.clone("legal", fontSize=8, leading=10)), Spacer(1, 8), firmas]
    if conf.terminos_factura:
        bloque += [Spacer(1, 8), Paragraph(e(conf.terminos_factura), chico)]
    elems.append(KeepTogether(bloque))

    def pie(canvas, documento):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.grey)
        canvas.drawString(0.6 * inch, 0.38 * inch, f"{conf.nombre_taller} · Repair Order {orden.folio}")
        canvas.drawRightString(letter[0] - 0.6 * inch, 0.38 * inch, f"Page {documento.page}")
        canvas.restoreState()

    doc.build(elems, onFirstPage=pie, onLaterPages=pie)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Historial de servicio del vehículo (Vehicle Service History)
# ---------------------------------------------------------------------------
def _canvas_con_total(conf, titulo):
    """Canvas que escribe "Page X of Y" en el pie (necesita saber el total de páginas al final)."""
    from reportlab.pdfgen import canvas as rl_canvas

    class Lienzo(rl_canvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._paginas = []

        def showPage(self):
            self._paginas.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._paginas)
            for estado in self._paginas:
                self.__dict__.update(estado)
                self.saveState()
                self.setStrokeColor(colors.HexColor("#d0d5dd"))
                self.setLineWidth(0.5)
                self.line(0.6 * inch, 0.52 * inch, letter[0] - 0.6 * inch, 0.52 * inch)
                self.setFont("Helvetica", 7.5)
                self.setFillColor(colors.grey)
                self.drawString(0.6 * inch, 0.38 * inch, f"{conf.nombre_taller} · {titulo}")
                self.drawRightString(letter[0] - 0.6 * inch, 0.38 * inch, f"Page {self._pageNumber} of {total}")
                self.restoreState()
                super().showPage()
            super().save()

    return Lienzo


INTERIOR = 7.3 * inch - 16  # ancho útil dentro de la tarjeta de cada visita (menos el margen interno)


def generar_pdf_historial(v, incluir_precios=True):
    """Reporte profesional en inglés con todas las visitas terminadas del auto, sus trabajos, partes y fotos."""
    from decimal import Decimal

    from django.utils import timezone
    from reportlab.platypus import CondPageBreak, KeepTogether

    from .models import FotoOrden, FotoPresupuesto, FotoVehiculo

    conf = Configuracion.actual()
    c = v.cliente
    visitas = list(v.ordenes_historial(solo_terminadas=True))
    hoy = timezone.localdate()
    buf = BytesIO()
    doc = _documento(buf, f"Service History {v.anio} {v.marca} {v.modelo}")
    doc.bottomMargin = 0.75 * inch
    st, chico, nombre = _estilos()
    etiqueta = st["Normal"].clone("etiqueta", fontName="Helvetica-Bold", fontSize=7, leading=9,
                                  textColor=colors.HexColor("#667085"))
    grande = st["Normal"].clone("grande", fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=AZUL)
    titulo_sec = st["Normal"].clone("titulo_sec", fontName="Helvetica-Bold", fontSize=11, leading=14,
                                    textColor=colors.HexColor("#0a0a0c"), spaceBefore=4, spaceAfter=6)
    blanco = st["Normal"].clone("blanco", fontName="Helvetica-Bold", fontSize=10, leading=12, textColor=colors.white)
    blanco_der = blanco.clone("blanco_der", alignment=2)
    nota_foto = chico.clone("nota_foto", fontSize=7.5, leading=9, textColor=colors.HexColor("#344054"))

    fechas = [o.fecha_entrada for o in visitas]
    elems = _encabezado(conf, "<b><font size=15>SERVICE HISTORY</font></b><br/>Vehicle maintenance report<br/>"
                              f"Issued: {hoy:%m/%d/%Y}<br/>Service visits: <b>{len(visitas)}</b>", chico, nombre)

    # Dueño y vehículo.
    extra = " · ".join(x for x in [f"Color: {e(v.color)}" if v.color else "", f"Engine: {e(v.motor)}" if v.motor else ""] if x)
    datos = [[
        Paragraph("<br/>".join(x for x in ["<b>Owner</b>", e(c.nombre_completo), e(c.empresa), e(c.direccion),
                                            e(c.telefono), e(c.correo)] if x), chico),
        Paragraph(f"<b>Vehicle</b><br/>{v.anio} {e(v.marca)} {e(v.modelo)} {e(v.chasis)}<br/>VIN: <b>{v.vin}</b><br/>"
                  f"Plate: {e(v.placas) or '—'}" + (f"<br/>{extra}" if extra else ""), chico)]]
    anchos = [3.65 * inch, 3.65 * inch]
    foto_auto = FotoVehiculo.objects.filter(vehiculo=v).defer("imagen").first()
    if foto_auto:  # tercera columna con la foto principal del auto, sin deformarla
        escala = min(2.2 * inch / (foto_auto.ancho or 4), 1.65 * inch / (foto_auto.alto or 3))
        datos[0].append(Image(BytesIO(bytes(foto_auto.miniatura)), width=(foto_auto.ancho or 4) * escala,
                              height=(foto_auto.alto or 3) * escala))
        anchos = [2.35 * inch, 2.6 * inch, 2.35 * inch]
    tabla = Table(datos, colWidths=anchos)
    tabla.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, colors.grey), ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.grey),
                               ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (2, 0), (2, 0), "CENTER"),
                               ("VALIGN", (2, 0), (2, 0), "MIDDLE")]))
    elems += [tabla, Spacer(1, 10)]

    # Resumen en cuadros.
    kpis = [("SERVICE VISITS", str(len(visitas))),
            ("FIRST VISIT", f"{min(fechas):%m/%d/%Y}" if fechas else "—"),
            ("LAST VISIT", f"{max(fechas):%m/%d/%Y}" if fechas else "—"),
            ("LAST RECORDED ODOMETER", f"{v.kilometraje:,} {conf.unidad_distancia}" if v.kilometraje else "—")]
    if incluir_precios:
        invertido = sum((o.factura.total for o in visitas if hasattr(o, "factura")), Decimal("0"))
        kpis.append(("TOTAL INVESTED", dinero(invertido)))
    ancho = 7.3 * inch / len(kpis)
    resumen = Table([[[Paragraph(a, etiqueta), Paragraph(b, grande)] for a, b in kpis]], colWidths=[ancho] * len(kpis))
    resumen.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f7fc")),
                                 ("LINEABOVE", (0, 0), (-1, 0), 2, AZUL),
                                 ("LINEAFTER", (0, 0), (-2, -1), 0.5, colors.HexColor("#d0d5dd")),
                                 ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    elems += [resumen, Spacer(1, 12)]

    # Próximos mantenimientos.
    proximos = list(v.recordatorios.filter(estatus__in=["pendiente", "enviado"]).select_related("tipo_servicio")
                    .order_by("fecha_objetivo"))
    if proximos:
        filas = [["Upcoming maintenance", "Due date", "Due at"]]
        for r in proximos:
            filas.append([Paragraph(e(r.tipo_servicio.nombre_en), chico),
                          f"{r.fecha_objetivo:%m/%d/%Y}" if r.fecha_objetivo else "—",
                          f"{r.distancia_objetivo:,} {conf.unidad_distancia}" if r.distancia_objetivo else "—"])
        t = Table(filas, colWidths=[4.3 * inch, 1.5 * inch, 1.5 * inch])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0a0a0c")),
                               ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 9),
                               ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                               ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                               ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        elems += [t, Spacer(1, 14)]

    elems.append(Paragraph("SERVICE RECORD", titulo_sec))
    if not visitas:
        elems.append(Paragraph("<i>There are no completed services on record for this vehicle yet.</i>", chico))

    for o in visitas:
        factura = o.factura if hasattr(o, "factura") else None
        izq = f"{o.fecha_entrada:%m/%d/%Y} &nbsp;·&nbsp; Repair order {o.folio}"
        der_partes = []
        if o.kilometraje_entrada:
            der_partes.append(f"{o.kilometraje_entrada:,} {conf.unidad_distancia}")
        if factura:
            der_partes.append(f"Invoice {factura.folio}" + (f" · {dinero(factura.total)}" if incluir_precios else ""))
        cab = Table([[Paragraph(izq, blanco), Paragraph(" &nbsp;·&nbsp; ".join(der_partes), blanco_der)]],
                    colWidths=[3.85 * inch, 3.45 * inch])
        cab.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), AZUL), ("LINEBELOW", (0, 0), (-1, -1), 2, CELESTE),
                                 ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                                 ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        cuerpo = []
        for titulo, texto in [("Customer concern", o.queja_cliente), ("Diagnosis", o.diagnostico),
                              ("Work performed", o.trabajo_realizado)]:
            if texto:
                cuerpo.append(Paragraph(f"<b>{titulo}:</b> {e(texto)}".replace("\n", "<br/>"), chico))
        renglones = list(o.renglones.all())
        if renglones:
            filas = [["Type", "Description", "Part #", "Qty/Hrs"] + (["Amount"] if incluir_precios else [])]
            for r in renglones:
                filas.append([TIPO_CORTO[r.tipo], Paragraph(e(r.descripcion), chico), r.numero_parte, f"{r.cantidad:g}"]
                             + ([dinero(r.importe)] if incluir_precios else []))
            anchos = ([0.95, 3.75, 1.05, 0.6, 0.72] if incluir_precios else [0.95, 4.47, 1.05, 0.6])
            t = Table(filas, colWidths=[a * inch for a in anchos], repeatRows=1)
            t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 8.5), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                                   ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#667085")),
                                   ("LINEBELOW", (0, 0), (-1, 0), 0.75, colors.HexColor("#0a0a0c")),
                                   ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.lightgrey),
                                   ("ALIGN", (3, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                   ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
            cuerpo += [Spacer(1, 4), t]
        servicios = ", ".join(s.nombre_en for s in o.servicios.all())
        if servicios:
            cuerpo += [Spacer(1, 4), Paragraph(f"<b>Scheduled maintenance:</b> {e(servicios)}", chico)]
        if o.recomendaciones:
            cuerpo += [Spacer(1, 2), Paragraph(f"<b><font color='#fe0016'>Recommended:</font></b> {e(o.recomendaciones)}", chico)]

        # Fotos de la visita (de la orden y del presupuesto del que salió): 3 por renglón, con su nota.
        fotos = list(FotoOrden.objects.filter(orden=o).only("miniatura", "ancho", "alto", "nota"))
        if hasattr(o, "presupuesto"):
            fotos += list(FotoPresupuesto.objects.filter(presupuesto=o.presupuesto).only("miniatura", "ancho", "alto", "nota"))
        filas_fotos = []
        if fotos:
            col = INTERIOR / 3
            celdas = []
            for f in fotos:
                k = min((col - 8) / max(f.ancho, 1), 1.6 * inch / max(f.alto, 1))
                img = Image(BytesIO(bytes(f.miniatura)), width=f.ancho * k, height=f.alto * k)
                celdas.append([img, Paragraph(e(f.nota), nota_foto)] if f.nota else [img])
            filas = [celdas[i:i + 3] + [""] * (3 - len(celdas[i:i + 3])) for i in range(0, len(celdas), 3)]
            t = Table(filas, colWidths=[col] * 3)
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                                   ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            filas_fotos = [[Spacer(1, 4), Paragraph(f"PHOTOS ({len(fotos)})", etiqueta), t]]  # una celda: el título no se separa

        # Tarjeta de la visita: el encabezado azul siempre queda junto al inicio del contenido; el resto puede
        # pasar a la siguiente página por renglones si la visita es muy larga.
        bloque = Table([[x] for x in cuerpo + filas_fotos] or [[""]], colWidths=[7.3 * inch])
        bloque.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#d0d5dd")),
                                    ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                                    ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                                    ("TOPPADDING", (0, 0), (-1, 0), 6), ("BOTTOMPADDING", (0, -1), (-1, -1), 7)]))
        elems += [CondPageBreak(2.4 * inch), cab, bloque]
        elems.append(Spacer(1, 14))

    # Cierre con certificación y firma.
    cierre = Table([[
        Paragraph(f"This report reflects the service records of <b>{e(conf.nombre_taller)}</b> for the vehicle "
                  f"VIN {v.vin} as of {hoy:%m/%d/%Y}. Work performed at other facilities is not included. "
                  "Odometer readings are as recorded at the time of each visit.", chico),
        Paragraph("<br/>______________________________<br/>Authorized signature &nbsp;&nbsp; Date", chico)]],
        colWidths=[4.6 * inch, 2.7 * inch])
    cierre.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, colors.grey), ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                                ("LINEABOVE", (0, 0), (-1, 0), 2, CELESTE), ("TOPPADDING", (0, 0), (-1, -1), 8),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    elems += [KeepTogether([Spacer(1, 6), cierre])]
    if conf.terminos_factura:
        elems += [Spacer(1, 8), Paragraph(e(conf.terminos_factura), chico)]

    doc.build(elems, canvasmaker=_canvas_con_total(conf, f"Service History · {v.anio} {v.marca} {v.modelo} · VIN {v.vin}"))
    return buf.getvalue()
