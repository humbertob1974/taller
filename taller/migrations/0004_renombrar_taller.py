from django.db import migrations

NOMBRE = "22 ELEVEN BAVARIAN MOTORWORKS"


def renombrar(apps, schema_editor):
    Configuracion = apps.get_model("taller", "Configuracion")
    conf, _ = Configuracion.objects.get_or_create(pk=1)
    conf.nombre_taller = NOMBRE
    conf.save(update_fields=["nombre_taller"])


class Migration(migrations.Migration):
    dependencies = [("taller", "0003_nombre_taller")]
    operations = [migrations.RunPython(renombrar, migrations.RunPython.noop)]
