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


TIPO_CORTO = {"parte": "Parte", "mano_obra": "Mano de obra", "consumible": "Consumibles"}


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
                            title=f"Factura {factura.folio}")
    st = getSampleStyleSheet()
    chico = st["Normal"].clone("chico", fontSize=9, leading=11)
    nombre = st["Normal"].clone("nombre", fontSize=13, leading=15, spaceAfter=3)
    elems = []

    logo = Image(str(LOGO), width=1.05 * inch, height=1.05 * inch * 910 / 1042) if LOGO.exists() else ""
    encabezado = [
        [logo, [Paragraph(f"<b>{e(conf.nombre_taller)}</b>", nombre),
                Paragraph(f"{e(conf.direccion)}<br/>{e(conf.telefono)} {e(conf.correo)}<br/>"
                          + (f"Sales tax permit: {e(conf.permiso_sales_tax)}" if conf.permiso_sales_tax else ""), chico)],
         Paragraph(f"<b><font size=15>INVOICE / FACTURA</font></b><br/>No. <b>{factura.folio}</b><br/>"
                   f"Fecha: {factura.fecha:%m/%d/%Y}<br/>Orden: {orden.folio}", chico)],
    ]
    t = Table(encabezado, colWidths=[1.25 * inch, 3.05 * inch, 3.0 * inch])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (0, 0), 0)]))
    franja = Table([["", "", ""]], colWidths=[7.3 * inch / 3] * 3, rowHeights=[4])
    franja.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), CELESTE), ("BACKGROUND", (1, 0), (1, 0), AZUL),
                                ("BACKGROUND", (2, 0), (2, 0), ROJO), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    elems += [t, Spacer(1, 8), franja, Spacer(1, 12)]

    datos = [
        [Paragraph("<br/>".join(x for x in ["<b>Cliente</b>", e(c.nombre_completo), e(c.empresa), e(c.direccion),
                                             e(f"{c.telefono} {c.correo}".strip())] if x), chico),
         Paragraph(f"<b>Vehículo</b><br/>{v.anio} {e(v.marca)} {e(v.modelo)} {e(v.chasis)}<br/>VIN: {v.vin}<br/>"
                   f"Placas: {v.placas or '—'}<br/>Odómetro: {orden.kilometraje_entrada:,} {conf.unidad_distancia}",
                   chico)],
    ]
    t = Table(datos, colWidths=[3.65 * inch, 3.65 * inch])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, colors.grey), ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.grey),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    elems += [t, Spacer(1, 10)]

    if orden.queja_cliente or orden.trabajo_realizado:
        texto = ""
        if orden.queja_cliente:
            texto += f"<b>Motivo de visita:</b> {e(orden.queja_cliente)}<br/>"
        if orden.trabajo_realizado:
            texto += f"<b>Trabajo realizado:</b> {e(orden.trabajo_realizado)}"
        elems += [Paragraph(texto, chico), Spacer(1, 8)]

    filas = [["Tipo", "Descripción", "No. parte", "Cant.", "Precio", "Importe"]]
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

    tot = [["Partes", dinero(factura.subtotal_partes)],
           ["Mano de obra", dinero(factura.subtotal_mano_obra)],
           ["Consumibles", dinero(factura.subtotal_consumibles)]]
    if factura.descuento:
        tot.append(["Descuento cliente recurrente", f"-{dinero(factura.descuento)}"])
    tot += [[f"Sales tax {factura.tasa_impuesto:g}% sobre {dinero(factura.base_gravable)}", dinero(factura.impuesto)],
            ["TOTAL", dinero(factura.total)]]
    t = Table(tot, colWidths=[2.6 * inch, 1.2 * inch], hAlign="RIGHT")
    t.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 9),
                           ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("FONTSIZE", (0, -1), (-1, -1), 11),
                           ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black)]))
    elems += [t, Spacer(1, 6)]
    estado = f"PAGADA ({factura.get_metodo_pago_display()}, {factura.fecha_pago:%m/%d/%Y})" \
        if factura.pagada and factura.fecha_pago else ("PAGADA" if factura.pagada else "PENDIENTE DE PAGO")
    elems.append(Paragraph(f"<b>Estado:</b> {estado}", chico))
    if not conf.gravar_mano_obra:
        elems.append(Paragraph("La mano de obra de reparación se factura por separado y no causa sales tax.", chico))
    if orden.recomendaciones:
        elems += [Spacer(1, 8), Paragraph(f"<b>Recomendaciones:</b> {e(orden.recomendaciones)}", chico)]
    if conf.terminos_factura:
        elems += [Spacer(1, 12), Paragraph(e(conf.terminos_factura), chico)]
    doc.build(elems)
    return buf.getvalue()
