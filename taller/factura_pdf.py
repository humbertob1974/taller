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


def generar_pdf(factura):
    conf = Configuracion.actual()
    orden = factura.orden
    v = orden.vehiculo
    c = v.cliente
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=0.6 * inch, rightMargin=0.6 * inch,
                            topMargin=0.6 * inch, bottomMargin=0.6 * inch,
                            title=f"Invoice {factura.folio}")
    st = getSampleStyleSheet()
    chico = st["Normal"].clone("chico", fontSize=9, leading=11)
    nombre = st["Normal"].clone("nombre", fontSize=13, leading=15, spaceAfter=3)
    elems = []

    logo = Image(str(LOGO), width=1.05 * inch, height=1.05 * inch * 910 / 1042) if LOGO.exists() else ""
    encabezado = [
        [logo, [Paragraph(f"<b>{e(conf.nombre_taller)}</b>", nombre),
                Paragraph(f"{e(conf.direccion)}<br/>{e(conf.telefono)} {e(conf.correo)}<br/>"
                          + (f"Sales tax permit: {e(conf.permiso_sales_tax)}" if conf.permiso_sales_tax else ""), chico)],
         Paragraph(f"<b><font size=15>INVOICE</font></b><br/>No. <b>{factura.folio}</b><br/>"
                   f"Date: {factura.fecha:%m/%d/%Y}<br/>Work order: {orden.folio}", chico)],
    ]
    t = Table(encabezado, colWidths=[1.25 * inch, 3.05 * inch, 3.0 * inch])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (0, 0), 0)]))
    franja = Table([["", "", ""]], colWidths=[7.3 * inch / 3] * 3, rowHeights=[4])
    franja.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), CELESTE), ("BACKGROUND", (1, 0), (1, 0), AZUL),
                                ("BACKGROUND", (2, 0), (2, 0), ROJO), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    elems += [t, Spacer(1, 8), franja, Spacer(1, 12)]

    datos = [
        [Paragraph("<br/>".join(x for x in ["<b>Bill to</b>", e(c.nombre_completo), e(c.empresa), e(c.direccion),
                                             e(f"{c.telefono} {c.correo}".strip())] if x), chico),
         Paragraph(f"<b>Vehicle</b><br/>{v.anio} {e(v.marca)} {e(v.modelo)} {e(v.chasis)}<br/>VIN: {v.vin}<br/>"
                   f"Plate: {v.placas or '—'}<br/>Odometer: {orden.kilometraje_entrada:,} {conf.unidad_distancia}",
                   chico)],
    ]
    t = Table(datos, colWidths=[3.65 * inch, 3.65 * inch])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, colors.grey), ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.grey),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    elems += [t, Spacer(1, 10)]

    if orden.queja_cliente or orden.trabajo_realizado:
        texto = ""
        if orden.queja_cliente:
            texto += f"<b>Customer concern:</b> {e(orden.queja_cliente)}<br/>"
        if orden.trabajo_realizado:
            texto += f"<b>Work performed:</b> {e(orden.trabajo_realizado)}"
        elems += [Paragraph(texto, chico), Spacer(1, 8)]

    filas = [["Type", "Description", "Part #", "Qty/Hrs", "Price", "Amount"]]
    for r in orden.renglones.all():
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
    elems += [t, Spacer(1, 10)]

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
    estado = f"PAID ({PAGO_EN.get(factura.metodo_pago, '')}, {factura.fecha_pago:%m/%d/%Y})" \
        if factura.pagada and factura.fecha_pago else ("PAID" if factura.pagada else "BALANCE DUE")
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
        if factura.fecha_pago:
            canvas.setFont("Helvetica-Bold", 14)
            canvas.drawCentredString(0, -56, f"{factura.fecha_pago:%m/%d/%Y}")
        canvas.restoreState()

    doc.build(elems, onFirstPage=sello, onLaterPages=sello)
    return buf.getvalue()
