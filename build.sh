#!/usr/bin/env bash
# Comando de construcción en Render.
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py cargar_catalogo
python manage.py crear_admin
