# Sistema de administración del taller

Aplicación web (Python/Django) para un taller especializado en BMW que también atiende otras marcas.

## Qué hace (MVP)

- **Clientes**: datos de contacto, idioma y consentimiento por canal (correo, SMS, WhatsApp, promociones).
- **Vehículos**: VIN validado (17 caracteres, sin I/O/Q), marca, modelo, año, chasis (G20, F30…), motor, placas, odómetro.
- **Historial de servicios** por auto, con lo que se hizo, partes usadas y recomendaciones.
- **Órdenes de servicio** con renglones de partes, mano de obra y consumibles (shop supplies).
- **Facturas** en PDF con folio, reglas de Texas: partes y consumibles pagan sales tax (8.25% configurable);
  la mano de obra de reparación separada en la factura no paga. Registro de pago y envío por correo.
- **Cliente recurrente**: 2+ facturas en 12 meses → 10% de descuento automático en mano de obra (configurable).
- **Recordatorios de servicio programado**: al facturar, cada servicio marcado (aceite, frenos, microfiltro…)
  programa el siguiente por fecha y por millas. El sistema estima las millas actuales con el historial del auto.
- **Promociones semanales** para clientes recurrentes que aceptaron recibirlas.
- **Bitácora** de todo mensaje enviado.

## Arranque rápido (en tu computadora)

Requisito: Python 3.11 o más reciente.

- Mac/Linux: `./iniciar.sh`
- Windows: doble clic en `iniciar.bat`

La primera vez te pide crear el usuario administrador. Luego abre http://127.0.0.1:8000.
Para probar con datos ficticios: `python manage.py cargar_demo`.

Los datos del taller (nombre, dirección, sales tax permit, tasa, reglas de recurrente, términos de garantía)
se editan en **Configuración** (menú superior) → *Configuración*. Los intervalos de servicio, en *Tipos de servicio*.

## Envío de mensajes

Sin credenciales, todo funciona en modo **simulado**: los mensajes se guardan en la bitácora pero no salen.
Para activarlos, define estas variables de entorno antes de arrancar:

| Canal | Variables |
| --- | --- |
| Correo (SMTP: Google Workspace, Microsoft 365, Amazon SES…) | `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` |
| SMS (Twilio) | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_SMS_FROM` |
| WhatsApp (Twilio) | las de arriba + `TWILIO_WHATSAPP_FROM` |

Notas legales: en EE.UU. los SMS de negocio requieren registro A2P 10DLC y consentimiento del cliente; los SMS
incluyen "Responde STOP". WhatsApp requiere plantillas aprobadas por Meta para mensajes iniciados por el negocio.

## Tarea programada (recordatorios y promociones)

Ejecuta una vez al día, por ejemplo a las 9:00 AM:

```
python manage.py tareas_diarias
```

Envía los recordatorios que vencen y, los lunes, las promociones vigentes (`--promos` para forzarlas).
En Mac/Linux con `crontab -e`: `0 9 * * * cd /ruta/al/taller && .venv/bin/python manage.py tareas_diarias`.
En Windows: Programador de tareas.

## Producción

Variables: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`,
y `DB_ENGINE=postgres` con `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`. Servir con `gunicorn config.wsgi`.

## Pruebas

```
python manage.py test taller
```
