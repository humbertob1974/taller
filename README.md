# 22 ELEVEN BAVARIAN MOTORWORKS · Sistema de administración del taller

Aplicación web (Python/Django) para un taller especializado en BMW que también atiende otras marcas.

## Qué hace (MVP)

- **Clientes**: datos de contacto, idioma y consentimiento por canal (correo, SMS, WhatsApp, promociones).
- **Vehículos**: VIN validado (17 caracteres, sin I/O/Q), marca, modelo, año, chasis (G20, F30…), motor, placas, odómetro.
- **Historial de servicios** por auto, con lo que se hizo, partes usadas y recomendaciones.
- **Código QR por auto**: desde *Vehículos* → *Enviar QR* se manda al cliente un correo formal con el código que abre
  su historial (celular y computadora, inglés y español). El taller lo activa, desactiva, imprime o reemplaza.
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
| Correo con EmailJS + Gmail (recomendado; funciona en Render Free; gratis 200 correos/mes, sin adjuntos: la factura va como enlace) | `EMAILJS_SERVICE_ID`, `EMAILJS_TEMPLATE_ID`, `EMAILJS_PUBLIC_KEY`, `EMAILJS_PRIVATE_KEY`, `DEFAULT_FROM_EMAIL` |
| Correo por SMTP (solo en servidores que no bloqueen el puerto 587; Render Free lo bloquea) | `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` |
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

## Publicarlo gratis para pruebas (Render + Neon + GitHub Actions)

| Pieza | Servicio gratuito | Límite a tomar en cuenta |
| --- | --- | --- |
| Sistema web | Render, plan Free | Se duerme tras 15 min sin uso; la primera visita tarda ~1 min en despertar |
| Base de datos | Neon, plan Free | 1 GB; no expira |
| Tarea diaria (recordatorios y promociones) | GitHub Actions en este repositorio | Corre a las 9:00 AM (centro) |

1. **Neon**: crea una cuenta en https://neon.tech, un proyecto llamado `taller` y copia la *connection string*
   (`postgresql://…?sslmode=require`).
2. **Render**: entra a https://render.com con tu cuenta de GitHub → *New* → *Blueprint* → elige este repositorio.
   Te pedirá `DATABASE_URL` (la de Neon), `DJANGO_ADMIN_USER` y `DJANGO_ADMIN_PASSWORD` (tu usuario del sistema).
   Al terminar te da una dirección `https://taller-xxxx.onrender.com`.
3. **GitHub**: en este repositorio → *Settings* → *Secrets and variables* → *Actions* → *New repository secret*:
   `DATABASE_URL` con la misma cadena de Neon. Para correo/SMS reales agrega también `EMAIL_*` y `TWILIO_*`.
   La tarea se puede lanzar a mano en *Actions* → *Tareas diarias del taller* → *Run workflow*.

En Render, las mismas variables `EMAIL_*` y `TWILIO_*` activan el envío de facturas por correo desde el sistema.

## Producción (servidor propio)

Variables: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`,
`DATABASE_URL`. Servir con `gunicorn config.wsgi` y programar `python manage.py tareas_diarias` una vez al día.

## Pruebas

```
python manage.py test taller
```
