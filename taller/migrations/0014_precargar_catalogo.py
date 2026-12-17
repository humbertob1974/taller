from decimal import Decimal

from django.db import migrations


def precargar(apps, schema_editor):
    from taller.catalogo_precios import SERVICIOS
    ServicioCatalogo = apps.get_model("taller", "ServicioCatalogo")
    TipoServicio = apps.get_model("taller", "TipoServicio")
    tipos = {t.nombre: t for t in TipoServicio.objects.all()}
    for cat, nombre, nombre_en, mano, partes, tipo in SERVICIOS:
        ServicioCatalogo.objects.get_or_create(nombre=nombre, defaults={
            "categoria": cat, "nombre_en": nombre_en, "precio_mano_obra": Decimal(mano),
            "precio_partes": Decimal(partes), "tipo_servicio": tipos.get(tipo)})


class Migration(migrations.Migration):
    dependencies = [("taller", "0013_catalogo_servicios")]
    operations = [migrations.RunPython(precargar, migrations.RunPython.noop)]
