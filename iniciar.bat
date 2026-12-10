@echo off
REM Arranque local en Windows: doble clic en iniciar.bat
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
pip install -q -r requirements.txt
python manage.py migrate
python manage.py cargar_catalogo
if not exist .usuario_creado (
  echo Crea el usuario administrador del sistema:
  python manage.py createsuperuser && type nul > .usuario_creado
)
echo Abre http://127.0.0.1:8000 en tu navegador
python manage.py runserver
