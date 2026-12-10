import uuid

from django.db import migrations, models


def llenar(apps, schema_editor):
    Factura = apps.get_model("taller", "Factura")
    for f in Factura.objects.all():
        f.token = uuid.uuid4()
        f.save(update_fields=["token"])


class Migration(migrations.Migration):
    dependencies = [("taller", "0008_comision_tarjeta")]
    operations = [
        migrations.AddField("factura", "token", models.UUIDField(null=True, editable=False)),
        migrations.RunPython(llenar, migrations.RunPython.noop),
        migrations.AlterField("factura", "token", models.UUIDField(
            default=uuid.uuid4, unique=True, editable=False,
            help_text="Clave secreta del enlace público para que el cliente vea su factura.")),
    ]
