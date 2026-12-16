"""Procesa las fotos que se suben desde el celular: endereza, comprime y genera miniatura."""
from io import BytesIO

from django.core.exceptions import ValidationError
from PIL import Image, ImageOps

try:  # Fotos HEIC/HEIF (iPhone, algunos Android) cuando el navegador no las convierte a JPEG.
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:  # pragma: no cover
    pass

MAX_LADO = 1600       # px del lado mayor de la foto que ve el cliente
MAX_MINIATURA = 480
CALIDAD = 80
MAX_BYTES_SUBIDA = 30 * 1024 * 1024
MAX_FOTOS = 30        # por presupuesto


def _jpeg(img, lado, calidad):
    copia = img.copy()
    copia.thumbnail((lado, lado), Image.LANCZOS)
    buf = BytesIO()
    copia.save(buf, "JPEG", quality=calidad, optimize=True, progressive=True)
    return buf.getvalue(), copia.size


def procesar(archivo):
    """Devuelve (jpeg_grande, jpeg_miniatura, ancho, alto). Lanza ValidationError si no es una imagen."""
    if archivo.size and archivo.size > MAX_BYTES_SUBIDA:
        raise ValidationError("La foto pesa más de 30 MB.")
    try:
        img = Image.open(archivo)
        img.load()
    except Exception as exc:  # noqa: BLE001 - cualquier archivo que Pillow no entienda
        raise ValidationError("El archivo no es una foto válida (usa JPG, PNG o HEIC).") from exc
    img = ImageOps.exif_transpose(img)  # respeta la orientación con que se tomó la foto
    if img.mode not in ("RGB", "L"):
        fondo = Image.new("RGB", img.size, "white")
        rgba = img.convert("RGBA")
        fondo.paste(rgba, mask=rgba.split()[-1])
        img = fondo
    elif img.mode == "L":
        img = img.convert("RGB")
    grande, (ancho, alto) = _jpeg(img, MAX_LADO, CALIDAD)
    mini, _ = _jpeg(img, MAX_MINIATURA, 72)
    return grande, mini, ancho, alto
