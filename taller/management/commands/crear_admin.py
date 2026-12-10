import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Crea el usuario administrador desde DJANGO_ADMIN_USER y DJANGO_ADMIN_PASSWORD si aún no existe."

    def handle(self, *args, **opts):
        usuario, clave = os.environ.get("DJANGO_ADMIN_USER"), os.environ.get("DJANGO_ADMIN_PASSWORD")
        if not (usuario and clave):
            self.stdout.write("DJANGO_ADMIN_USER/DJANGO_ADMIN_PASSWORD no definidos; no se crea administrador.")
            return
        User = get_user_model()
        if User.objects.filter(username=usuario).exists():
            self.stdout.write(f"El usuario {usuario} ya existe.")
            return
        User.objects.create_superuser(usuario, os.environ.get("DJANGO_ADMIN_EMAIL", ""), clave)
        self.stdout.write(self.style.SUCCESS(f"Administrador {usuario} creado."))
