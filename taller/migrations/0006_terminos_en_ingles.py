from django.db import migrations

ES = "Garantía de 12 meses o 12,000 millas en mano de obra. Gracias por su preferencia."
EN = "Labor warranty: 12 months or 12,000 miles. Thank you for your business!"


def traducir(apps, schema_editor):
    Configuracion = apps.get_model("taller", "Configuracion")
    Configuracion.objects.filter(terminos_factura=ES).update(terminos_factura=EN)


class Migration(migrations.Migration):
    dependencies = [("taller", "0005_etiquetas_config")]
    operations = [migrations.RunPython(traducir, migrations.RunPython.noop)]
