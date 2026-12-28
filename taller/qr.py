"""Código QR del historial de servicio: imagen PNG, SVG para pantalla/impresión y tabla HTML para correos."""
from io import BytesIO

from reportlab.graphics.barcode import qrencoder

MARGEN = 4  # módulos blancos alrededor; el estándar pide 4 para que cualquier celular lo lea


def matriz(texto):
    """Cuadrícula de True (negro) / False (blanco), con el margen incluido."""
    qr = qrencoder.QRCode(None, qrencoder.QRErrorCorrectLevel.M)
    qr.addData(texto)
    qr.make()
    n = qr.getModuleCount()
    lado = n + 2 * MARGEN
    return [[MARGEN <= f < MARGEN + n and MARGEN <= c < MARGEN + n and bool(qr.isDark(f - MARGEN, c - MARGEN))
             for c in range(lado)] for f in range(lado)]


def _tramos(fila):
    """Agrupa los módulos seguidos del mismo color: [(oscuro, inicio, largo), ...]."""
    tramos, inicio = [], 0
    for i in range(1, len(fila) + 1):
        if i == len(fila) or fila[i] != fila[inicio]:
            tramos.append((fila[inicio], inicio, i - inicio))
            inicio = i
    return tramos


def png(texto, lado_minimo=1000):
    from PIL import Image

    m = matriz(texto)
    n = len(m)
    img = Image.new("L", (n, n), 255)
    img.putdata([0 if x else 255 for fila in m for x in fila])
    escala = -(-lado_minimo // n)
    salida = BytesIO()
    img.resize((n * escala, n * escala), Image.NEAREST).save(salida, "PNG", optimize=True)
    return salida.getvalue()


def svg(texto):
    m = matriz(texto)
    n = len(m)
    trazos = "".join(f"M{c} {f}h{largo}v1h-{largo}z" for f, fila in enumerate(m)
                     for oscuro, c, largo in _tramos(fila) if oscuro)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges" role="img" '
            f'aria-label="QR"><path fill="#fff" d="M0 0h{n}v{n}H0z"/><path d="{trazos}"/></svg>')


def tabla_html(texto, modulo=6):
    """El QR dibujado con celdas de tabla. En el correo se usa así y no como imagen porque EmailJS no manda
    adjuntos, Gmail no muestra imágenes data: y una imagen alojada en Render Free fallaría si el sistema
    está dormido cuando el cliente abre el correo."""
    m = matriz(texto)
    n = len(m)
    filas = ["<tr>" + f'<td width="{modulo}" height="{modulo}"></td>' * n + "</tr>"]  # fija el ancho de columnas
    for fila in m[1:]:
        filas.append(f'<tr height="{modulo}">' + "".join(
            f'<td{f" colspan={largo}" if largo > 1 else ""}{" bgcolor=#000000" if oscuro else ""}></td>'
            for oscuro, _, largo in _tramos(fila)) + "</tr>")
    return (f'<table role="presentation" align="center" width="{n * modulo}" cellpadding="0" cellspacing="0" border="0" '
            f'bgcolor="#ffffff" style="border-collapse:collapse;table-layout:fixed;width:{n * modulo}px;'
            f'background:#ffffff;font-size:0;line-height:0;margin:0 auto">{"".join(filas)}</table>')
