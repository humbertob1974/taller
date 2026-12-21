import uuid

import django.db.models.deletion
from django.db import migrations, models


def generar_tokens(apps, schema_editor):
    Vehiculo = apps.get_model("taller", "Vehiculo")
    for v in Vehiculo.objects.all().only("pk"):
        Vehiculo.objects.filter(pk=v.pk).update(token_historial=uuid.uuid4())


class Migration(migrations.Migration):

    dependencies = [
        ("taller", "0014_precargar_catalogo"),
    ]

    operations = [
        # El enlace público del historial necesita una clave única por vehículo: primero se agrega sin
        # restricción, se llena para los autos que ya existen y al final se marca como única.
        migrations.AddField(
            model_name="vehiculo",
            name="token_historial",
            field=models.UUIDField(null=True, editable=False),
        ),
        migrations.RunPython(generar_tokens, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="vehiculo",
            name="token_historial",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True,
                                   help_text="Clave secreta del enlace público del historial de servicio."),
        ),
        migrations.CreateModel(
            name="FotoOrden",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("imagen", models.BinaryField()),
                ("miniatura", models.BinaryField()),
                ("ancho", models.PositiveIntegerField(default=0)),
                ("alto", models.PositiveIntegerField(default=0)),
                ("nota", models.CharField(blank=True, max_length=300, verbose_name="Nota para el cliente",
                                          help_text="Qué se ve en la foto. Aparece en el historial del cliente (en inglés).")),
                ("creado", models.DateTimeField(auto_now_add=True)),
                ("orden", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="fotos",
                                            to="taller.ordenservicio")),
            ],
            options={"verbose_name": "foto de orden", "verbose_name_plural": "fotos de órdenes", "ordering": ["pk"]},
        ),
        migrations.AlterField(
            model_name="mensaje",
            name="tipo",
            field=models.CharField(choices=[("recordatorio", "Recordatorio"), ("promocion", "Promoción"),
                                            ("factura", "Factura"), ("presupuesto", "Presupuesto"),
                                            ("historial", "Historial de servicio"), ("otro", "Otro")],
                                   default="otro", max_length=12),
        ),
    ]
