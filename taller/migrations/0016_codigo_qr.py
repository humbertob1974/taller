from django.db import migrations, models

import taller.models


def generar_tokens(apps, schema_editor):
    Vehiculo = apps.get_model("taller", "Vehiculo")
    for v in Vehiculo.objects.all().only("pk"):
        Vehiculo.objects.filter(pk=v.pk).update(token_qr=taller.models.nuevo_token_qr())


class Migration(migrations.Migration):

    dependencies = [
        ("taller", "0015_historial_vehiculo"),
    ]

    operations = [
        # Igual que token_historial: se agrega sin restricción, se llena para los autos que ya existen
        # y al final se marca como única.
        migrations.AddField(
            model_name="vehiculo",
            name="token_qr",
            field=models.CharField(max_length=32, null=True, editable=False),
        ),
        migrations.RunPython(generar_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="vehiculo",
            name="token_qr",
            field=models.CharField(default=taller.models.nuevo_token_qr, editable=False, max_length=32, unique=True,
                                   help_text="Clave secreta del código QR del historial."),
        ),
        migrations.AddField(
            model_name="vehiculo",
            name="qr_activo",
            field=models.BooleanField(default=False, editable=False,
                                      help_text="El cliente puede ver el historial con el código QR."),
        ),
        migrations.AddField(
            model_name="vehiculo",
            name="qr_precios",
            field=models.BooleanField(default=True, editable=False,
                                      help_text="El historial del código QR muestra los importes."),
        ),
    ]
