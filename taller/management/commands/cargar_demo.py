from datetime import timedelta
from decimal import Decimal

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from taller.models import Cliente, OrdenServicio, Promocion, RenglonOrden, TipoServicio, Vehiculo


class Command(BaseCommand):
    help = "Carga datos de ejemplo (clientes ficticios) para probar el sistema."

    def handle(self, *args, **opts):
        call_command("cargar_catalogo")
        if Cliente.objects.filter(correo__endswith="@ejemplo.com").exists():
            self.stdout.write("Los datos de ejemplo ya existen.")
            return
        hoy = timezone.localdate()
        aceite = TipoServicio.objects.get(nombre="Cambio de aceite y filtro")
        frenos = TipoServicio.objects.get(nombre="Revisión de frenos")
        micro = TipoServicio.objects.get(nombre="Microfiltro de cabina")

        ana = Cliente.objects.create(nombre="Ana", apellidos="García", telefono="+19565550101",
                                     correo="ana@ejemplo.com", acepta_sms=True, acepta_whatsapp=True,
                                     acepta_promociones=True)
        luis = Cliente.objects.create(nombre="Luis", apellidos="Martínez", telefono="+19565550102",
                                      correo="luis@ejemplo.com", acepta_promociones=False)
        x5 = Vehiculo.objects.create(cliente=ana, vin="5UXCR6C05N9K12345", modelo="X5 xDrive40i", anio=2022,
                                     chasis="G05", motor="B58", placas="ABC1234", color="Negro")
        f30 = Vehiculo.objects.create(cliente=luis, vin="WBA8E9G50GNT12345", modelo="328i", anio=2016,
                                      chasis="F30", motor="N20", placas="TX9988")
        rav = Vehiculo.objects.create(cliente=luis, vin="2T3P1RFV8KW012345", marca="Toyota", modelo="RAV4",
                                      anio=2019, placas="LRD456")

        def orden(v, dias, millas, servicios, renglones, estatus="facturar"):
            o = OrdenServicio.objects.create(vehiculo=v, fecha_entrada=hoy - timedelta(days=dias),
                                             kilometraje_entrada=millas, tecnico="Roberto",
                                             queja_cliente="Servicio de mantenimiento",
                                             trabajo_realizado="Se realizó el servicio indicado.")
            o.servicios.set(servicios)
            for tipo, desc, parte, cant, precio in renglones:
                RenglonOrden.objects.create(orden=o, tipo=tipo, descripcion=desc, numero_parte=parte,
                                            cantidad=Decimal(cant), precio_unitario=Decimal(precio))
            if estatus == "facturar":
                f = o.facturar()
                f.pagada, f.metodo_pago, f.fecha_pago = True, "tarjeta", o.fecha_entrada
                f.aplicar_comision()
                f.save()
            else:
                o.estatus = estatus
                o.save()
            return o

        servicio_aceite = [("parte", "Aceite BMW LL-01 0W-30 (7 qt)", "83212365950", "7", "13.50"),
                           ("parte", "Filtro de aceite", "11428575211", "1", "22.00"),
                           ("mano_obra", "Cambio de aceite y reinicio CBS", "", "0.8", "160"),
                           ("consumible", "Shop supplies", "", "1", "12.00")]
        orden(x5, 400, 18000, [aceite, micro], servicio_aceite + [("parte", "Microfiltro carbón activado", "64119382886", "1", "68.00")])
        orden(x5, 200, 26500, [aceite], servicio_aceite)
        orden(x5, 30, 31800, [aceite, frenos], servicio_aceite + [
            ("parte", "Pastillas delanteras", "34106888459", "1", "189.00"),
            ("parte", "Sensor de desgaste", "34356890780", "1", "32.00"),
            ("mano_obra", "Cambio de pastillas delanteras", "", "1.5", "160")])
        orden(f30, 350, 84000, [aceite], servicio_aceite)
        orden(rav, 2, 45200, [], [("mano_obra", "Diagnóstico de ruido en suspensión", "", "1", "160")],
              estatus=OrdenServicio.EN_PROCESO)
        Promocion.objects.create(titulo="Promoción de la semana: frenos",
                                 mensaje="Hola {nombre}, por ser cliente frecuente tienes {descuento} de descuento en "
                                         "revisión y cambio de frenos esta semana.",
                                 descuento_pct=15, codigo="FRENOS15", vigente_hasta=hoy + timedelta(days=6))
        self.stdout.write(self.style.SUCCESS("Datos de ejemplo cargados."))
