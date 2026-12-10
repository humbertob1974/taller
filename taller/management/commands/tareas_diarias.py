from django.core.management.base import BaseCommand
from django.utils import timezone

from taller import mensajeria


class Command(BaseCommand):
    help = "Tarea programada: envía recordatorios que vencen (diario) y la promoción semanal (los lunes, o con --promos)."

    def add_arguments(self, parser):
        parser.add_argument("--promos", action="store_true", help="Enviar promociones vigentes sin esperar al lunes.")

    def handle(self, *args, **opts):
        avisados, n = mensajeria.procesar_recordatorios()
        self.stdout.write(f"Recordatorios: {avisados} vehículos avisados, {n} mensajes.")
        if opts["promos"] or timezone.localdate().weekday() == 0:
            for promo in mensajeria.promociones_de_la_semana():
                clientes, m = mensajeria.enviar_promocion(promo)
                self.stdout.write(f"Promoción '{promo}': {clientes} clientes, {m} mensajes.")
