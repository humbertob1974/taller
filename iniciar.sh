#!/usr/bin/env bash
# Arranque local en Mac o Linux: ./iniciar.sh
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
python manage.py migrate
python manage.py cargar_catalogo
if [ ! -f .usuario_creado ]; then
  echo "Crea el usuario administrador del sistema:"
  python manage.py createsuperuser && touch .usuario_creado
fi
echo "Abre http://127.0.0.1:8000 en tu navegador"
python manage.py runserver
