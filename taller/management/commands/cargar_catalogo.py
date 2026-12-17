from django.core.management.base import BaseCommand

from taller.catalogo_precios import SERVICIOS
from taller.models import Configuracion, ServicioCatalogo, TipoServicio

# Intervalos de referencia del taller (millas / meses). Ajustables en Configuración > Tipos de servicio.
CATALOGO = [
    ("Cambio de aceite y filtro", "Aceite sintético LL-01/LL-17FE+ y filtro", 10000, 12),
    ("Filtro de aire del motor", "", 30000, 36),
    ("Microfiltro de cabina", "", 15000, 24),
    ("Líquido de frenos", "Purga y cambio DOT 4", None, 24),
    ("Bujías", "Motores de 4/6 cilindros turbo", 60000, 72),
    ("Revisión de frenos", "Pastillas, discos y sensores", 15000, 12),
    ("Rotación y revisión de llantas", "", 7500, 6),
    ("Inspección general (vehicle check)", "Revisión de puntos de seguridad", None, 12),
    ("Refrigerante", "Cambio de anticongelante BMW", 100000, 72),
    ("Aceite de transmisión automática", "ZF 8HP: fluido y cárter con filtro", 60000, None),
    ("Inspección estatal de Texas", "Inspección anual de seguridad / emisiones", None, 12),
]


class Command(BaseCommand):
    help = "Crea la configuración inicial y el catálogo base de servicios programados."

    def handle(self, *args, **opts):
        Configuracion.actual()
        creados = 0
        for nombre, desc, dist, meses in CATALOGO:
            tipo, nuevo = TipoServicio.objects.get_or_create(
                nombre=nombre, defaults={"descripcion": desc, "intervalo_distancia": dist, "intervalo_meses": meses})
            creados += nuevo
            if nuevo:
                # Base nueva: liga los servicios del catálogo de precios con su servicio programado.
                ligar = [n for _, n, _, _, _, t in SERVICIOS if t == nombre]
                ServicioCatalogo.objects.filter(nombre__in=ligar, tipo_servicio=None).update(tipo_servicio=tipo)
        self.stdout.write(self.style.SUCCESS(f"Catálogo listo ({creados} servicios nuevos)."))
