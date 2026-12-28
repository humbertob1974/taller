from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from . import mensajeria
from .models import (Cliente, Configuracion, Mensaje, OrdenServicio, Presupuesto, Promocion, Recordatorio,
                     RenglonOrden, TipoServicio, Vehiculo, validar_vin)


class Base(TestCase):
    def setUp(self):
        self.conf = Configuracion.actual()
        self.cliente = Cliente.objects.create(nombre="Ana", correo="ana@ejemplo.com", telefono="+19565550101",
                                              acepta_sms=True, acepta_promociones=True)
        self.v = Vehiculo.objects.create(cliente=self.cliente, vin="WBA8E9G50GNT12345", modelo="328i", anio=2016)
        self.aceite = TipoServicio.objects.create(nombre="Aceite", intervalo_distancia=10000, intervalo_meses=12)

    def orden(self, fecha=None, millas=50000, servicios=(), lineas=None):
        o = OrdenServicio.objects.create(vehiculo=self.v, fecha_entrada=fecha or timezone.localdate(),
                                         kilometraje_entrada=millas)
        o.servicios.set(servicios)
        for tipo, cant, precio in lineas or [("parte", 1, "100"), ("mano_obra", 2, "150"), ("consumible", 1, "10")]:
            RenglonOrden.objects.create(orden=o, tipo=tipo, descripcion="x", cantidad=Decimal(cant),
                                        precio_unitario=Decimal(precio))
        return o


class FacturaTexasTests(Base):
    def test_tax_solo_sobre_partes_y_consumibles(self):
        f = self.orden().facturar()
        self.assertEqual(f.base_gravable, Decimal("110.00"))
        self.assertEqual(f.impuesto, Decimal("9.08"))  # 110 * 8.25%
        self.assertEqual(f.total, Decimal("419.08"))   # 410 + 9.08
        self.assertEqual(f.orden.estatus, OrdenServicio.FACTURADA)

    def test_descuento_recurrente_en_tercera_visita(self):
        hoy = timezone.localdate()
        self.orden(hoy - timedelta(days=200)).facturar()
        self.orden(hoy - timedelta(days=100)).facturar()
        f = self.orden(hoy).facturar()
        self.assertEqual(f.descuento, Decimal("30.00"))  # 10% de 300 de mano de obra
        self.assertEqual(f.total, Decimal("389.08"))

    def test_no_factura_orden_vacia(self):
        o = OrdenServicio.objects.create(vehiculo=self.v)
        with self.assertRaises(ValidationError):
            o.facturar()

    def test_facturar_dos_veces_devuelve_la_misma(self):
        o = self.orden()
        self.assertEqual(o.facturar().pk, o.facturar().pk)


class RecordatorioTests(Base):
    def test_facturar_programa_siguiente_servicio(self):
        self.orden(fecha=date(2026, 1, 15), millas=40000, servicios=[self.aceite]).facturar()
        r = Recordatorio.objects.get()
        self.assertEqual(r.fecha_objetivo, date(2027, 1, 15))
        self.assertEqual(r.distancia_objetivo, 50000)
        self.v.refresh_from_db()
        self.assertEqual(self.v.kilometraje, 40000)

    def test_envio_cuando_vence_y_bitacora(self):
        hoy = timezone.localdate()
        self.orden(fecha=hoy - timedelta(days=362), servicios=[self.aceite]).facturar()
        avisados, mensajes = mensajeria.procesar_recordatorios()
        self.assertEqual((avisados, mensajes), (1, 2))  # correo + SMS
        self.assertEqual(Recordatorio.objects.get().estatus, Recordatorio.ENVIADO)
        sms = Mensaje.objects.get(canal="sms")
        self.assertEqual(sms.estatus, "simulado")
        self.assertIn("STOP", sms.cuerpo)

    def test_no_envia_si_no_vence(self):
        self.orden(servicios=[self.aceite]).facturar()
        self.assertEqual(mensajeria.procesar_recordatorios(), (0, 0))

    def test_vence_por_kilometraje_estimado(self):
        hoy = timezone.localdate()
        # 9,000 millas en 50 días = 180 mi/día; 100 días después ya pasó el objetivo de 49,000
        # aunque por fecha falten ~9 meses.
        self.orden(fecha=hoy - timedelta(days=150), millas=30000, lineas=[("mano_obra", 1, "10")]).facturar()
        self.orden(fecha=hoy - timedelta(days=100), millas=39000, servicios=[self.aceite]).facturar()
        r = Recordatorio.objects.get(estatus=Recordatorio.PENDIENTE)
        self.assertTrue(r.vence(hoy))

    def test_nuevo_servicio_completa_el_anterior(self):
        hoy = timezone.localdate()
        self.orden(fecha=hoy - timedelta(days=300), servicios=[self.aceite]).facturar()
        self.orden(fecha=hoy, millas=58000, servicios=[self.aceite]).facturar()
        self.assertEqual(Recordatorio.objects.filter(estatus=Recordatorio.PENDIENTE).count(), 1)
        self.assertEqual(Recordatorio.objects.filter(estatus=Recordatorio.COMPLETADO).count(), 1)


class PromocionTests(Base):
    def test_solo_recurrentes_con_consentimiento(self):
        otro = Cliente.objects.create(nombre="Luis", correo="luis@ejemplo.com", acepta_promociones=False)
        Vehiculo.objects.create(cliente=otro, vin="WBA8E9G50GNT99999", modelo="M3", anio=2020)
        p = Promocion.objects.create(titulo="Frenos", mensaje="Hola {nombre}, {descuento} off",
                                     descuento_pct=15, vigente_hasta=timezone.localdate() + timedelta(days=6))
        self.assertEqual(p.destinatarios(), [])  # Ana aún no es recurrente
        hoy = timezone.localdate()
        self.orden(hoy - timedelta(days=60)).facturar()
        self.orden(hoy - timedelta(days=30)).facturar()
        self.assertEqual(p.destinatarios(), [self.cliente])
        clientes, mensajes = mensajeria.enviar_promocion(p)
        self.assertEqual((clientes, mensajes), (1, 2))
        self.assertIn("Hola Ana, 15% off", Mensaje.objects.filter(tipo="promocion").first().cuerpo)
        self.assertEqual(mensajeria.promociones_de_la_semana(), [])  # ya se envió esta semana


class VinTests(TestCase):
    def test_vin_invalido(self):
        for vin in ["123", "WBA8E9G50GNT1234O"]:
            with self.assertRaises(ValidationError):
                validar_vin(vin)
        validar_vin("wba8e9g50gnt12345")


class VistasTests(Base):
    def test_flujo_completo_por_web(self):
        User.objects.create_user("admin", password="clave-segura-123", is_staff=True)
        self.client.login(username="admin", password="clave-segura-123")
        for url in ["/", "/clientes/?q=WBA8", f"/clientes/{self.cliente.pk}/", f"/vehiculos/{self.v.pk}/",
                    "/vehiculos/", "/vehiculos/?q=328", "/ordenes/nueva/", "/ordenes/nueva/?q=Ana", "/ordenes/", "/facturas/", "/recordatorios/", "/promociones/", "/mensajes/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        r = self.client.get(f"/vehiculos/{self.v.pk}/orden/nueva/")
        o = OrdenServicio.objects.latest("pk")
        self.assertRedirects(r, f"/ordenes/{o.pk}/editar/")
        datos = {"fecha_entrada": "2026-12-01", "kilometraje_entrada": "61000", "tecnico": "Beto",
                 "estatus": "terminada", "aplicar_descuento_recurrente": "on", "servicios": [self.aceite.pk],
                 "renglones-TOTAL_FORMS": "1", "renglones-INITIAL_FORMS": "0",
                 "renglones-0-tipo": "mano_obra", "renglones-0-descripcion": "Servicio",
                 "renglones-0-cantidad": "1", "renglones-0-precio_unitario": "160", "facturar": "1"}
        r = self.client.post(f"/ordenes/{o.pk}/editar/", datos)
        o.refresh_from_db()
        self.assertEqual(o.estatus, OrdenServicio.FACTURADA)
        self.assertRedirects(r, f"/facturas/{o.factura.pk}/")
        pdf = self.client.get(f"/facturas/{o.factura.pk}/pdf/")
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        self.assertEqual(self.client.get(f"/ordenes/{o.pk}/").status_code, 200)
        self.assertContains(self.client.get(f"/ordenes/{o.pk}/"), f"/ordenes/{o.pk}/pdf/")
        orden_pdf = self.client.get(f"/ordenes/{o.pk}/pdf/")
        self.assertEqual(orden_pdf["Content-Type"], "application/pdf")
        self.assertTrue(orden_pdf.content.startswith(b"%PDF"))
        self.assertEqual(self.client.get(f"/facturas/{o.factura.pk}/").status_code, 200)

    def test_requiere_login(self):
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_politica_de_privacidad_publica(self):
        r = self.client.get("/privacy-policy/")
        self.assertContains(r, "Privacy Policy")
        self.assertContains(r, "STOP")


class ConfiguracionVistasTests(Base):
    def setUp(self):
        super().setUp()
        User.objects.create_user("jefe", password="clave-segura-123", is_staff=True)
        self.client.login(username="jefe", password="clave-segura-123")

    def test_pantallas_de_configuracion(self):
        for url in ["/configuracion/", "/configuracion/servicios/", f"/configuracion/servicios/{self.aceite.pk}/",
                    "/configuracion/usuarios/", "/admin/", "/no-existe/"]:
            r = self.client.get(url)
            self.assertIn(r.status_code, (200, 404), url)

    def test_guardar_configuracion_y_crear_usuario(self):
        datos = {f: getattr(self.conf, f) for f in ["nombre_taller", "direccion", "telefono", "correo", "sitio_web",
                                                     "permiso_sales_tax", "unidad_distancia", "recurrente_min_ordenes",
                                                     "recurrente_meses", "dias_anticipacion_recordatorio",
                                                     "terminos_factura"]}
        datos.update(tasa_sales_tax="8.25", descuento_recurrente_pct="15", comision_tarjeta_pct="5")
        self.client.post("/configuracion/", datos)
        self.assertEqual(Configuracion.actual().descuento_recurrente_pct, Decimal("15"))
        self.client.post("/configuracion/usuarios/", {"username": "beto", "password1": "Taller-2026-xyz",
                                                      "password2": "Taller-2026-xyz"})
        self.assertFalse(User.objects.get(username="beto").is_staff)

    def test_personal_no_entra_a_configuracion(self):
        User.objects.create_user("beto", password="clave-segura-123")
        self.client.login(username="beto", password="clave-segura-123")
        self.assertEqual(self.client.get("/configuracion/").status_code, 302)


class CorreoTests(Base):
    def test_correo_html_con_logo(self):
        from django.core import mail
        from django.test import override_settings
        with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            mensajeria.enviar(self.cliente, "correo", "Prueba", "Hola Ana")
        m = mail.outbox[0]
        self.assertIn("cid:logo", m.alternatives[0][0])
        self.assertTrue(any(getattr(a, "get", lambda k: None)("Content-ID") == "<logo>" for a in m.attachments))


class ComisionTarjetaTests(Base):
    def test_comision_se_suma_y_se_quita(self):
        f = self.orden().facturar()  # total 419.08
        f.metodo_pago, f.pagada = "tarjeta", True
        f.aplicar_comision(); f.save()
        self.assertEqual(f.comision_tarjeta, Decimal("20.95"))
        self.assertEqual(f.total, Decimal("440.03"))
        f.aplicar_comision()  # no se duplica
        self.assertEqual(f.total, Decimal("440.03"))
        f.metodo_pago = "efectivo"; f.aplicar_comision()
        self.assertEqual((f.comision_tarjeta, f.total), (Decimal("0"), Decimal("419.08")))

    def test_pdf_pagado_con_tarjeta(self):
        from .factura_pdf import generar_pdf
        f = self.orden().facturar()
        f.metodo_pago, f.pagada, f.fecha_pago = "tarjeta", True, timezone.localdate()
        f.aplicar_comision(); f.save()
        self.assertTrue(generar_pdf(f).startswith(b"%PDF"))


class EnvioFacturaTests(Base):
    def setUp(self):
        super().setUp()
        User.objects.create_user("jefe", password="clave-segura-123", is_staff=True)
        self.client.login(username="jefe", password="clave-segura-123")
        self.f = self.orden().facturar()

    def test_sin_correo_configurado_avisa_y_no_finge(self):
        from django.test import override_settings
        with override_settings(CORREO_CONFIGURADO=False):
            r = self.client.post(f"/facturas/{self.f.pk}/enviar/", follow=True)
        self.assertContains(r, "NO se envió")
        self.assertFalse(Mensaje.objects.filter(tipo="factura", estatus="enviado").exists())

    def test_envio_por_emailjs_con_enlace(self):
        import json
        from unittest import mock
        from django.test import override_settings
        llamadas = []

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b"OK"

        def falso_urlopen(req, timeout=0):
            llamadas.append(json.loads(req.data))
            return Resp()

        with override_settings(CORREO_CONFIGURADO=True, CORREO_ADJUNTA_ARCHIVOS=False,
                               EMAIL_BACKEND="taller.emailjs.EmailJSBackend", EMAILJS_SERVICE_ID="svc",
                               EMAILJS_TEMPLATE_ID="tpl", EMAILJS_PUBLIC_KEY="pub", EMAILJS_PRIVATE_KEY="priv",
                               DEFAULT_FROM_EMAIL="22 ELEVEN <taller@gmail.com>"), \
                mock.patch("taller.emailjs.urllib.request.urlopen", falso_urlopen):
            r = self.client.post(f"/facturas/{self.f.pk}/enviar/", follow=True)
        self.assertContains(r, "Factura enviada")
        d = llamadas[0]
        self.assertEqual((d["service_id"], d["template_id"], d["user_id"], d["accessToken"]),
                         ("svc", "tpl", "pub", "priv"))
        p = d["template_params"]
        self.assertEqual(p["to_email"], "ana@ejemplo.com")
        enlace = f"/invoice/{self.f.token}/"
        self.assertIn(enlace, p["message_html"])
        self.assertLess(len(json.dumps(d)), 50_000)
        self.client.logout()
        pdf = self.client.get(enlace)
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertEqual(self.client.get("/invoice/00000000-0000-0000-0000-000000000000/").status_code, 404)


class PresupuestoTests(Base):
    def setUp(self):
        super().setUp()
        User.objects.create_user("jefe", password="clave-segura-123", is_staff=True)
        self.client.login(username="jefe", password="clave-segura-123")

    def crear(self):
        from .models import Presupuesto, RenglonPresupuesto
        p = Presupuesto.objects.create(vehiculo=self.v, kilometraje=60000, queja_cliente="Brakes noise")
        for tipo, cant, precio in [("parte", 1, "100"), ("mano_obra", 2, "150"), ("consumible", 1, "10")]:
            RenglonPresupuesto.objects.create(presupuesto=p, tipo=tipo, descripcion="Front pads", cantidad=Decimal(cant),
                                              precio_unitario=Decimal(precio))
        return p

    def test_totales_tax_solo_sobre_partes(self):
        t = self.crear().calcular_totales()
        self.assertEqual(t["base_gravable"], Decimal("110.00"))
        self.assertEqual(t["impuesto"], Decimal("9.08"))
        self.assertEqual(t["total"], Decimal("419.08"))

    def test_pantallas_pdf_y_enlace_publico(self):
        r = self.client.get(f"/vehiculos/{self.v.pk}/presupuesto/nuevo/")
        from .models import Presupuesto
        p = Presupuesto.objects.latest("pk")
        self.assertRedirects(r, f"/presupuestos/{p.pk}/editar/")
        datos = {"fecha": "2026-12-14", "vigencia_dias": "30", "kilometraje": "61000",
                 "aplicar_descuento_recurrente": "on", "queja_cliente": "Oil leak", "trabajo_propuesto": "Replace gasket",
                 "renglones-TOTAL_FORMS": "1", "renglones-INITIAL_FORMS": "0",
                 "renglones-0-tipo": "parte", "renglones-0-descripcion": "Valve cover gasket",
                 "renglones-0-cantidad": "1", "renglones-0-precio_unitario": "80"}
        self.assertRedirects(self.client.post(f"/presupuestos/{p.pk}/editar/", datos), f"/presupuestos/{p.pk}/")
        for url in ["/presupuestos/", "/presupuestos/?estatus=borrador", "/presupuestos/nuevo/",
                    f"/presupuestos/{p.pk}/", f"/clientes/{self.cliente.pk}/", f"/vehiculos/{self.v.pk}/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        pdf = self.client.get(f"/presupuestos/{p.pk}/pdf/")
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        self.client.logout()
        pagina = self.client.get(f"/estimate/{p.token}/")
        self.assertContains(pagina, "Estimate " + p.folio)
        self.assertTrue(self.client.get(f"/estimate/{p.token}/pdf/").content.startswith(b"%PDF"))
        self.assertEqual(self.client.get("/estimate/00000000-0000-0000-0000-000000000000/").status_code, 404)

    def test_aprobar_y_convertir_en_orden(self):
        p = self.crear()
        self.client.post(f"/presupuestos/{p.pk}/estatus/", {"estatus": "aprobado"})
        p.refresh_from_db()
        self.assertEqual(p.estatus, "aprobado")
        r = self.client.post(f"/presupuestos/{p.pk}/convertir/")
        p.refresh_from_db()
        self.assertEqual(p.estatus, "convertido")
        self.assertRedirects(r, f"/ordenes/{p.orden.pk}/editar/")
        self.assertEqual(p.orden.renglones.count(), 3)
        self.assertEqual(p.orden.queja_cliente, "Brakes noise")
        self.assertEqual(p.orden.calcular_totales()["total"], Decimal("419.08"))
        # Convertir otra vez no duplica la orden
        self.client.post(f"/presupuestos/{p.pk}/convertir/")
        self.assertEqual(OrdenServicio.objects.count(), 1)
        self.assertRedirects(self.client.get(f"/presupuestos/{p.pk}/editar/"), f"/presupuestos/{p.pk}/")

    def test_envio_por_emailjs_con_enlace(self):
        import json
        from unittest import mock
        from django.test import override_settings
        llamadas = []

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b"OK"

        def falso_urlopen(req, timeout=0):
            llamadas.append(json.loads(req.data))
            return Resp()

        p = self.crear()
        with override_settings(CORREO_CONFIGURADO=True, CORREO_ADJUNTA_ARCHIVOS=False,
                               EMAIL_BACKEND="taller.emailjs.EmailJSBackend", EMAILJS_SERVICE_ID="svc",
                               EMAILJS_TEMPLATE_ID="tpl", EMAILJS_PUBLIC_KEY="pub", EMAILJS_PRIVATE_KEY="priv",
                               DEFAULT_FROM_EMAIL="22 ELEVEN <taller@gmail.com>"), \
                mock.patch("taller.emailjs.urllib.request.urlopen", falso_urlopen):
            r = self.client.post(f"/presupuestos/{p.pk}/enviar/", follow=True)
        self.assertContains(r, "Presupuesto enviado")
        prm = llamadas[0]["template_params"]
        self.assertEqual(prm["to_email"], "ana@ejemplo.com")
        self.assertIn(f"/estimate/{p.token}/", prm["message_html"])
        self.assertIn("Estimate EST-", prm["subject"])
        p.refresh_from_db()
        self.assertEqual(p.estatus, "enviado")
        self.assertTrue(Mensaje.objects.filter(tipo="presupuesto", estatus="enviado").exists())

    def test_sin_correo_configurado_no_finge(self):
        from django.test import override_settings
        p = self.crear()
        with override_settings(CORREO_CONFIGURADO=False):
            r = self.client.post(f"/presupuestos/{p.pk}/enviar/", follow=True)
        self.assertContains(r, "NO se envió")
        p.refresh_from_db()
        self.assertEqual(p.estatus, "borrador")


def _imagen(fmt="JPEG", tam=(3000, 2000), modo="RGB"):
    from io import BytesIO
    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image
    buf = BytesIO()
    Image.new(modo, tam, (200, 30, 30) if modo == "RGB" else (200, 30, 30, 128)).save(buf, fmt)
    return SimpleUploadedFile(f"foto.{fmt.lower()}", buf.getvalue(), content_type=f"image/{fmt.lower()}")


class FotosPresupuestoTests(Base):
    crear = PresupuestoTests.crear

    def setUp(self):
        super().setUp()
        User.objects.create_user("jefe", password="clave-segura-123", is_staff=True)
        self.client.login(username="jefe", password="clave-segura-123")

    def test_subir_ver_nota_pdf_y_publico(self):
        from .models import FotoPresupuesto
        p = self.crear()
        r = self.client.post(f"/presupuestos/{p.pk}/fotos/", {"fotos": [_imagen(), _imagen("PNG", (800, 1200), "RGBA")],
                                                              "nota": "Brake pads worn"})
        self.assertRedirects(r, f"/presupuestos/{p.pk}/#fotos", fetch_redirect_response=False)
        fotos = list(p.fotos.all())
        self.assertEqual(len(fotos), 2)
        self.assertEqual(max(fotos[0].ancho, fotos[0].alto), 1600)  # se redujo
        self.assertTrue(bytes(fotos[1].imagen).startswith(b"\xff\xd8"))  # PNG convertido a JPEG
        self.assertEqual(fotos[0].nota, "Brake pads worn")
        # Subida con JavaScript (JSON) y archivo inválido
        from django.core.files.uploadedfile import SimpleUploadedFile
        r = self.client.post(f"/presupuestos/{p.pk}/fotos/", {"fotos": SimpleUploadedFile("x.jpg", b"no soy foto")},
                             headers={"X-Requested-With": "fetch"})
        self.assertEqual(r.status_code, 400)
        self.assertFalse(r.json()["ok"])
        # Nota y pantallas internas
        self.client.post(f"/presupuestos/fotos/{fotos[1].pk}/nota/", {"nota": "Oil leak at gasket"})
        self.assertEqual(FotoPresupuesto.objects.get(pk=fotos[1].pk).nota, "Oil leak at gasket")
        self.assertContains(self.client.get(f"/presupuestos/{p.pk}/"), "Oil leak at gasket")
        self.assertContains(self.client.get(f"/presupuestos/{p.pk}/editar/"), "Tomar foto")
        self.assertEqual(self.client.get(f"/presupuestos/fotos/{fotos[0].pk}/mini/")["Content-Type"], "image/jpeg")
        pdf = self.client.get(f"/presupuestos/{p.pk}/pdf/").content
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn(b"/Subtype /Image", pdf)
        # El cliente ve las fotos sin login, solo con el token correcto
        self.client.logout()
        pagina = self.client.get(f"/estimate/{p.token}/")
        self.assertContains(pagina, "Oil leak at gasket")
        self.assertContains(pagina, f"/estimate/{p.token}/photo/{fotos[0].pk}/thumb/")
        self.assertEqual(self.client.get(f"/estimate/{p.token}/photo/{fotos[0].pk}/")["Content-Type"], "image/jpeg")
        otro = self.crear()
        self.assertEqual(self.client.get(f"/estimate/{otro.token}/photo/{fotos[0].pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/presupuestos/fotos/{fotos[0].pk}/").status_code, 302)  # requiere login
        # Borrar
        self.client.login(username="jefe", password="clave-segura-123")
        self.client.post(f"/presupuestos/fotos/{fotos[0].pk}/borrar/")
        self.assertEqual(p.fotos.count(), 1)

    def test_correo_menciona_fotos(self):
        from unittest import mock
        from django.test import override_settings
        p = self.crear()
        self.client.post(f"/presupuestos/{p.pk}/fotos/", {"fotos": _imagen()})
        enviados = []
        with override_settings(CORREO_CONFIGURADO=True), \
                mock.patch("django.core.mail.EmailMessage.send", lambda m, *a, **k: enviados.append(m) or 1):
            self.client.post(f"/presupuestos/{p.pk}/enviar/")
        self.assertEqual(len(enviados), 1)
        self.assertIn("1 photo of your vehicle", enviados[0].body)
        self.assertIn(f"/estimate/{p.token}/", enviados[0].body)


class RespuestaClienteTests(Base):
    crear = PresupuestoTests.crear

    def test_cliente_aprueba_rechaza_y_comenta(self):
        from unittest import mock
        from django.test import override_settings
        from .models import Presupuesto
        p = self.crear()
        url = f"/estimate/{p.token}/"
        pagina = self.client.get(url)
        self.assertContains(pagina, "Approve estimate")
        enviados = []
        with override_settings(CORREO_CONFIGURADO=True, DEFAULT_FROM_EMAIL="Taller <taller@gmail.com>"), \
                mock.patch("django.core.mail.EmailMessage.send", lambda m, *a, **k: enviados.append(m) or 1):
            r = self.client.post(url + "respond/", {"accion": "aprobado", "nombre": "Ana", "comentario": "Go ahead"})
            self.assertRedirects(r, url + "?gracias=aprobado&lang=en#respond", fetch_redirect_response=False)
            self.client.post(url + "respond/", {"accion": "comentario", "comentario": ""})  # vacío: se ignora
            self.client.post(url + "respond/", {"accion": "comentario", "comentario": "Can you do it Friday?"})
        p.refresh_from_db()
        self.assertEqual(p.estatus, Presupuesto.APROBADO)
        self.assertEqual(p.respuestas.count(), 2)
        self.assertEqual(len(enviados), 2)
        self.assertEqual(enviados[0].to, ["taller@gmail.com"])
        self.assertIn("APROBÓ", enviados[0].subject)
        self.assertIn("Go ahead", enviados[0].body)
        self.assertContains(self.client.get(url + "?gracias=aprobado"), "Your estimate is approved")
        # El taller lo ve en el presupuesto
        User.objects.create_user("jefe", password="clave-segura-123")
        self.client.login(username="jefe", password="clave-segura-123")
        self.assertContains(self.client.get(f"/presupuestos/{p.pk}/"), "Can you do it Friday?")
        self.client.logout()
        # Rechazar
        self.client.post(url + "respond/", {"accion": "rechazado"})
        p.refresh_from_db()
        self.assertEqual(p.estatus, Presupuesto.RECHAZADO)
        # Convertido en orden: ya no puede aprobar/rechazar, solo comentar
        p.convertir_en_orden()
        self.client.post(url + "respond/", {"accion": "rechazado"})
        p.refresh_from_db()
        self.assertEqual(p.estatus, Presupuesto.CONVERTIDO)
        self.assertNotContains(self.client.get(url), "Approve estimate")
        self.assertEqual(self.client.post(f"/estimate/00000000-0000-0000-0000-000000000000/respond/",
                                          {"accion": "aprobado"}).status_code, 404)


class IdiomaClienteTests(Base):
    crear = PresupuestoTests.crear

    def test_boton_espanol_y_se_recuerda(self):
        p = self.crear()
        url = f"/estimate/{p.token}/"
        en = self.client.get(url)
        self.assertContains(en, "Approve estimate")
        self.assertContains(en, "?lang=es")
        es = self.client.get(url + "?lang=es")
        self.assertContains(es, "Aprobar presupuesto")
        self.assertContains(es, "Partes y mano de obra")
        self.assertContains(es, "?lang=en")
        self.assertContains(self.client.get(url), "Aprobar presupuesto")  # cookie recuerda el idioma
        r = self.client.post(url + "respond/", {"accion": "comentario", "comentario": "¿Lo tienen el viernes?", "lang": "es"})
        self.assertRedirects(r, url + "?gracias=comentario&lang=es#respond", fetch_redirect_response=False)
        self.assertContains(self.client.get(url + "?gracias=comentario&lang=es"), "Recibimos su mensaje")
        self.assertContains(self.client.get(url + "?lang=en"), "Approve estimate")


class FechaPagoTests(Base):
    def setUp(self):
        super().setUp()
        User.objects.create_user("jefe2", password="clave-segura-123", is_staff=True)
        self.client.login(username="jefe2", password="clave-segura-123")
        self.f = self.orden().facturar()

    def test_lista_muestra_fecha_y_metodo_de_pago(self):
        from datetime import date
        self.f.pagada, self.f.metodo_pago, self.f.fecha_pago = True, "efectivo", date(2026, 12, 16)
        self.f.save()
        r = self.client.get("/facturas/")
        self.assertContains(r, "16/12/2026")
        self.assertContains(r, "Efectivo")

    def test_desmarcar_pagada_borra_fecha(self):
        url = self.f.get_absolute_url()
        self.client.post(url, {"pagada": "on", "metodo_pago": "efectivo", "fecha_pago": ""})
        self.f.refresh_from_db()
        self.assertEqual(self.f.fecha_pago, timezone.localdate())
        self.client.post(url, {"metodo_pago": "efectivo", "fecha_pago": "2026-12-16"})
        self.f.refresh_from_db()
        self.assertIsNone(self.f.fecha_pago)


class CatalogoServiciosTests(Base):
    def setUp(self):
        super().setUp()
        User.objects.create_user("jefe", password="clave-segura-123", is_staff=True)
        User.objects.create_user("mecanico", password="clave-segura-123")
        self.client.login(username="jefe", password="clave-segura-123")

    def test_catalogo_precargado_con_precios_e_ingles(self):
        from .catalogo_precios import SERVICIOS
        from .models import ServicioCatalogo
        self.assertEqual(ServicioCatalogo.objects.count(), len(SERVICIOS))
        aceite = ServicioCatalogo.objects.get(nombre="Cambio de aceite sintético y filtro (BMW)")
        self.assertTrue(aceite.nombre_en.startswith("Synthetic oil"))
        self.assertEqual(aceite.precio_total, Decimal("140.00"))
        r = self.client.get("/catalogo/")
        self.assertContains(r, "Pastillas y discos delanteros")
        self.assertContains(r, "$590.00")

    def test_editor_de_presupuesto_y_orden_ofrecen_el_catalogo(self):
        from .models import Presupuesto
        p = Presupuesto.objects.create(vehiculo=self.v)
        r = self.client.get(f"/presupuestos/{p.pk}/editar/")
        self.assertContains(r, 'id="datos-catalogo"')
        self.assertContains(r, "Front brake pads, rotors")
        self.assertContains(r, 'id="renglon-vacio"')
        o = self.orden()
        r = self.client.get(f"/ordenes/{o.pk}/editar/")
        self.assertContains(r, "Synthetic oil")
        self.assertContains(r, "Servicio nuevo")

    def test_agregar_servicio_nuevo_desde_el_editor(self):
        from .models import ServicioCatalogo
        datos = {"nombre": "Cambio de faros LED", "nombre_en": "LED headlight replacement", "categoria": "otros",
                 "precio_mano_obra": "120", "precio_partes": "450"}
        self.client.logout()
        self.client.login(username="mecanico", password="clave-segura-123")
        r = self.client.post("/catalogo/agregar/", datos)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["servicio"]["total"], "570.00")
        self.assertTrue(ServicioCatalogo.objects.get(nombre="Cambio de faros LED").activo)
        r = self.client.post("/catalogo/agregar/", datos)  # duplicado
        self.assertEqual(r.status_code, 400)
        self.assertFalse(r.json()["ok"])

    def test_solo_administrador_edita_precios(self):
        from .models import ServicioCatalogo
        s = ServicioCatalogo.objects.get(nombre="Alineación de 4 ruedas")
        datos = {"categoria": s.categoria, "nombre": s.nombre, "nombre_en": s.nombre_en, "precio_mano_obra": "165",
                 "precio_partes": "0", "activo": "on"}
        self.client.post(f"/catalogo/{s.pk}/", datos)
        s.refresh_from_db()
        self.assertEqual(s.precio_mano_obra, Decimal("165"))
        self.client.logout()
        self.client.login(username="mecanico", password="clave-segura-123")
        r = self.client.get("/catalogo/")
        self.assertNotContains(r, "Nuevo servicio")
        datos["precio_mano_obra"] = "1"
        self.client.post(f"/catalogo/{s.pk}/", datos)
        s.refresh_from_db()
        self.assertEqual(s.precio_mano_obra, Decimal("165"))

    def test_guardar_renglones_agregados_desde_el_catalogo(self):
        from .models import Presupuesto
        p = Presupuesto.objects.create(vehiculo=self.v)
        # Simula lo que hace la pantalla: 4 renglones vacíos + 1 clonado (TOTAL_FORMS=5)
        datos = {"fecha": "2026-12-16", "vigencia_dias": 30, "kilometraje": 60000,
                 "renglones-TOTAL_FORMS": 5, "renglones-INITIAL_FORMS": 0}
        filas = [("mano_obra", "Front brake pads, rotors & wear sensor — labor", "260"),
                 ("parte", "Front brake pads, rotors & wear sensor — parts & fluids", "330")]
        for i, (tipo, desc, precio) in enumerate(filas):
            datos.update({f"renglones-{i}-tipo": tipo, f"renglones-{i}-descripcion": desc,
                          f"renglones-{i}-cantidad": "1", f"renglones-{i}-precio_unitario": precio})
        for i in (2, 3):  # renglones vacíos tal como los manda el navegador
            datos.update({f"renglones-{i}-tipo": "parte", f"renglones-{i}-cantidad": "1"})
        datos.update({"renglones-4-tipo": "parte", "renglones-4-descripcion": "Brake cleaner",
                      "renglones-4-cantidad": "1", "renglones-4-precio_unitario": "8"})
        r = self.client.post(f"/presupuestos/{p.pk}/editar/", datos)
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["formset"].errors)
        t = p.calcular_totales()
        self.assertEqual(t["mano_obra"], Decimal("260.00"))
        self.assertEqual(t["partes"], Decimal("338.00"))
        self.assertEqual(t["impuesto"], Decimal("27.89"))


class HistorialVehiculoTests(Base):
    def setUp(self):
        super().setUp()
        User.objects.create_user("jefe", password="clave-segura-123", is_staff=True)
        self.client.login(username="jefe", password="clave-segura-123")
        self.o1 = self.orden(fecha=date(2025, 3, 1), millas=40000)
        self.o1.trabajo_realizado = "Replaced front brake pads"
        self.o1.save()
        self.f1 = self.o1.facturar()
        self.abierta = self.orden(millas=52000)  # sigue abierta: no va al historial del cliente
        self.abierta.trabajo_realizado = "Trabajo pendiente secreto"
        self.abierta.save()

    def test_fotos_en_la_orden(self):
        r = self.client.post(f"/ordenes/{self.o1.pk}/fotos/", {"fotos": [_imagen()], "nota": "New pads installed"})
        self.assertRedirects(r, f"/ordenes/{self.o1.pk}/#fotos", fetch_redirect_response=False)
        foto = self.o1.fotos.get()
        self.assertEqual(foto.nota, "New pads installed")
        self.assertContains(self.client.get(f"/ordenes/{self.o1.pk}/"), "Fotos del trabajo")
        self.assertContains(self.client.get(f"/ordenes/{self.abierta.pk}/editar/"), "Tomar foto")
        self.assertEqual(self.client.get(f"/ordenes/fotos/{foto.pk}/mini/")["Content-Type"], "image/jpeg")
        self.client.post(f"/ordenes/fotos/{foto.pk}/nota/", {"nota": "After repair"})
        foto.refresh_from_db()
        self.assertEqual(foto.nota, "After repair")
        self.client.post(f"/ordenes/fotos/{foto.pk}/borrar/")
        self.assertFalse(self.o1.fotos.exists())

    def test_pantalla_pdf_y_pagina_publica(self):
        from .models import FotoPresupuesto, Presupuesto
        self.client.post(f"/ordenes/{self.o1.pk}/fotos/", {"fotos": [_imagen()], "nota": "New pads installed"})
        p = Presupuesto.objects.create(vehiculo=self.v, orden=self.o1, estatus=Presupuesto.CONVERTIDO)
        self.client.post(f"/presupuestos/{p.pk}/fotos/", {"fotos": [_imagen()], "nota": "Pads worn to 2 mm"})
        foto_o, foto_e = self.o1.fotos.get(), FotoPresupuesto.objects.get(presupuesto=p)

        interna = self.client.get(f"/vehiculos/{self.v.pk}/historial/")
        self.assertContains(interna, "New pads installed")
        self.assertContains(interna, "Pads worn to 2 mm")
        self.assertContains(interna, "aún no está terminada")  # la orden abierta se ve, con aviso
        self.assertContains(self.client.get("/historial/"), "Ver historial")

        pdf = self.client.get(f"/vehiculos/{self.v.pk}/historial/pdf/")
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertIn(b"/Subtype /Image", pdf.content)

        self.client.logout()
        token = self.v.token_historial
        pub = self.client.get(f"/vehicle-history/{token}/")
        self.assertContains(pub, "Replaced front brake pads")
        self.assertContains(pub, "New pads installed")
        self.assertContains(pub, "Pads worn to 2 mm")
        self.assertContains(pub, f"${self.f1.total:,.2f}")
        self.assertNotContains(pub, "Trabajo pendiente secreto")
        sin_precios = self.client.get(f"/vehicle-history/{token}/?prices=0")
        self.assertNotContains(sin_precios, f"${self.f1.total:,.2f}")
        self.assertContains(self.client.get(f"/vehicle-history/{token}/?lang=es"), "Historial de servicio")
        self.assertTrue(self.client.get(f"/vehicle-history/{token}/pdf/").content.startswith(b"%PDF"))
        self.assertEqual(self.client.get(f"/vehicle-history/{token}/photo/o/{foto_o.pk}/thumb/")["Content-Type"],
                         "image/jpeg")
        self.assertEqual(self.client.get(f"/vehicle-history/{token}/photo/e/{foto_e.pk}/").status_code, 200)
        # Con otro token (otro auto) las fotos no se ven; la pantalla interna pide login.
        otro = Vehiculo.objects.create(cliente=self.cliente, vin="WBA8E9G50GNT99999", modelo="M3", anio=2020)
        self.assertEqual(self.client.get(f"/vehicle-history/{otro.token_historial}/photo/o/{foto_o.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/vehiculos/{self.v.pk}/historial/").status_code, 302)

    def test_enviar_al_cliente_y_otras_direcciones(self):
        import json
        from unittest import mock
        from django.test import override_settings
        llamadas = []

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b"OK"

        def falso_urlopen(req, timeout=0):
            llamadas.append(json.loads(req.data))
            return Resp()

        url = f"/vehiculos/{self.v.pk}/historial/enviar/"
        ajustes = dict(CORREO_CONFIGURADO=True, CORREO_ADJUNTA_ARCHIVOS=False,
                       EMAIL_BACKEND="taller.emailjs.EmailJSBackend", EMAILJS_SERVICE_ID="svc",
                       EMAILJS_TEMPLATE_ID="tpl", EMAILJS_PUBLIC_KEY="pub", EMAILJS_PRIVATE_KEY="priv",
                       DEFAULT_FROM_EMAIL="22 ELEVEN <taller@gmail.com>")
        with override_settings(**ajustes), mock.patch("taller.emailjs.urllib.request.urlopen", falso_urlopen):
            r = self.client.post(url, {"al_cliente": "1", "otros": "malo@", "precios": "1"}, follow=True)
            self.assertContains(r, "Revisa estas direcciones")
            self.assertEqual(llamadas, [])
            r = self.client.post(url, {"al_cliente": "1", "otros": "Comprador@Ejemplo.com; seguro@ejemplo.com, ana@ejemplo.com",
                                       "nota": "For the sale of the car."}, follow=True)
        self.assertContains(r, "Historial enviado a ana@ejemplo.com, comprador@ejemplo.com, seguro@ejemplo.com")
        self.assertEqual([d["template_params"]["to_email"] for d in llamadas],
                         ["ana@ejemplo.com", "comprador@ejemplo.com", "seguro@ejemplo.com"])
        al_cliente, al_otro = llamadas[0]["template_params"], llamadas[1]["template_params"]
        enlace = f"/vehicle-history/{self.v.token_historial}/?prices=0"  # no marcó "incluir importes"
        self.assertIn(enlace, al_cliente["message_html"])
        self.assertIn("Hi Ana", al_cliente["message_html"])
        self.assertIn("For the sale of the car.", al_otro["message_html"])
        self.assertNotIn("Hi Ana", al_otro["message_html"])
        self.assertEqual(Mensaje.objects.filter(tipo="historial", estatus="enviado").count(), 3)

    def test_sin_correo_configurado_no_finge(self):
        from django.test import override_settings
        with override_settings(CORREO_CONFIGURADO=False):
            r = self.client.post(f"/vehiculos/{self.v.pk}/historial/enviar/", {"al_cliente": "1"}, follow=True)
        self.assertContains(r, "NO se envió")
        self.assertFalse(Mensaje.objects.filter(tipo="historial").exists())


class CodigoQRTests(Base):
    def setUp(self):
        super().setUp()
        User.objects.create_user("jefe", password="clave-segura-123")
        self.client.login(username="jefe", password="clave-segura-123")
        o = self.orden(fecha=date(2025, 3, 1), millas=40000)
        o.trabajo_realizado = "Replaced front brake pads"
        o.save()
        self.f = o.facturar()
        self.importe = f"${self.f.total:,.2f}"

    def url(self, extra=""):
        return f"/qr/{self.v.token_qr}/{extra}"

    def ajustar(self, accion):
        self.client.post(f"/vehiculos/{self.v.pk}/qr/ajustes/", {"accion": accion})
        self.v.refresh_from_db()

    def test_solo_abre_cuando_el_taller_lo_activa(self):
        r = self.client.get(self.url())
        self.assertContains(r, "not active", status_code=403)
        self.assertNotContains(r, "Replaced front brake pads", status_code=403)
        self.assertEqual(self.client.get(self.url("pdf/")).status_code, 404)
        self.ajustar("activar")
        r = self.client.get(self.url())
        self.assertContains(r, "Replaced front brake pads")
        self.assertContains(r, self.importe)
        self.assertNotContains(r, str(self.v.token_historial))  # el QR no revela el otro enlace
        self.assertTrue(self.client.get(self.url("pdf/")).content.startswith(b"%PDF"))
        self.ajustar("importes")
        self.assertNotContains(self.client.get(self.url("?prices=1")), self.importe)
        viejo = self.url()
        self.ajustar("nuevo")
        self.assertEqual(self.client.get(viejo).status_code, 404)
        self.assertEqual(self.client.get(self.url()).status_code, 403)
        # El enlace que ya se había mandado por correo no depende del QR.
        self.assertEqual(self.client.get(f"/vehicle-history/{self.v.token_historial}/").status_code, 200)

    def test_fotos_del_qr(self):
        from .models import FotoOrden
        self.client.post(f"/ordenes/{self.f.orden_id}/fotos/", {"fotos": [_imagen()]})
        foto = FotoOrden.objects.get()
        ruta = self.url(f"photo/o/{foto.pk}/thumb/")
        self.assertEqual(self.client.get(ruta).status_code, 404)
        self.ajustar("activar")
        self.assertContains(self.client.get(self.url()), ruta)
        self.assertEqual(self.client.get(ruta).status_code, 200)

    def test_idioma_del_celular_y_cambio(self):
        self.ajustar("activar")
        self.assertContains(self.client.get(self.url()), "Service history")
        self.assertContains(self.client.get(self.url(), headers={"accept-language": "es-MX,es"}), "Historial de servicio")
        aceite = TipoServicio.objects.create(nombre="Bujías")
        self.f.orden.servicios.add(aceite)
        self.assertContains(self.client.get(self.url("?lang=es")), "Bujías")
        self.assertContains(self.client.get(self.url("?lang=en")), "Spark plugs")
        self.assertContains(self.client.get(self.url(), headers={"accept-language": "es-MX"}), "Service history")

    def test_pantallas_internas(self):
        r = self.client.get("/vehiculos/")
        self.assertContains(r, "Enviar código QR de historial por email")
        self.assertContains(self.client.get(f"/vehiculos/{self.v.pk}/qr/"), "Scan to view your service history")
        self.assertTrue(self.client.get(f"/vehiculos/{self.v.pk}/qr/imagen/").content.startswith(b"\x89PNG"))
        self.client.logout()
        self.assertEqual(self.client.get(f"/vehiculos/{self.v.pk}/qr/").status_code, 302)

    def enviar(self, **datos):
        return self.client.post(f"/vehiculos/{self.v.pk}/qr/enviar/",
                                {"correo": "ana@ejemplo.com", "idioma": "en", "precios": "1", **datos}, follow=True)

    def test_enviar_por_correo_activa_el_qr(self):
        from django.core import mail
        from django.test import override_settings
        with override_settings(CORREO_CONFIGURADO=True, CORREO_ADJUNTA_ARCHIVOS=False):
            r = self.enviar(desde="catalogo")
            self.assertRedirects(r, "/vehiculos/")
            self.assertContains(r, "enviado a ana@ejemplo.com")
            self.enviar(idioma="es", precios="")
            self.assertContains(self.enviar(correo="malo@"), "escribe un correo válido")
        self.v.refresh_from_db()
        self.assertTrue(self.v.qr_activo)
        self.assertFalse(self.v.qr_precios)
        ingles, espanol = mail.outbox
        html = ingles.alternatives[0][0]
        self.assertIn("22 ELEVEN BAVARIAN MOTORWORKS has sent you the service QR code", html)
        self.assertIn(self.url("?lang=en"), html)
        self.assertLess(len(html) * 2, 45000)  # EmailJS: máx. 50 KB y el HTML va en dos variables
        self.assertIn("le ha enviado el código QR de servicio de su", espanol.body)
        self.assertEqual(Mensaje.objects.filter(tipo="historial", estatus="enviado").count(), 2)

    def test_no_se_activa_si_no_sale(self):
        from unittest import mock
        from django.test import override_settings
        with override_settings(CORREO_CONFIGURADO=False):
            self.assertContains(self.enviar(), "NO se envió")
        with override_settings(CORREO_CONFIGURADO=True), \
                mock.patch("django.core.mail.EmailMultiAlternatives.send", side_effect=RuntimeError("caído")):
            self.assertContains(self.enviar(), "caído")
        self.v.refresh_from_db()
        self.assertFalse(self.v.qr_activo)

    def test_no_envia_historial_vacio(self):
        from django.test import override_settings
        self.v = Vehiculo.objects.create(cliente=self.cliente, vin="WBA8E9G50GNT99999", modelo="M3", anio=2020)
        with override_settings(CORREO_CONFIGURADO=True):
            self.assertContains(self.enviar(), "historial vacío")


class FotoVehiculoTests(Base):
    def setUp(self):
        super().setUp()
        from django.contrib.auth.models import User
        self.client.force_login(User.objects.create_user("mecanico"))

    def datos(self, **extra):
        return {"cliente": self.cliente.pk, "vin": "WBA8E9G50GNT77777", "marca": "BMW", "modelo": "M3", "anio": 2020,
                "kilometraje": 100, "activo": "on", **extra}

    def test_alta_con_foto(self):
        self.client.post(f"/clientes/{self.cliente.pk}/vehiculo/nuevo/", self.datos(foto=_imagen()))
        v = Vehiculo.objects.get(vin="WBA8E9G50GNT77777")
        self.assertEqual(max(v.foto.ancho, v.foto.alto), 1600)
        self.assertContains(self.client.get("/vehiculos/"), f"/vehiculos/foto/{v.foto.pk}/mini/")
        self.assertEqual(self.client.get(f"/vehiculos/foto/{v.foto.pk}/mini/")["Content-Type"], "image/jpeg")
        # Editar sin elegir foto conserva la que ya tenía
        self.client.post(f"/vehiculos/{v.pk}/editar/", self.datos(color="Negro"))
        v2 = Vehiculo.objects.get(pk=v.pk)
        self.assertEqual((v2.color, v2.foto.pk), ("Negro", v.foto.pk))

    def test_alta_sin_foto_y_agregarla_despues(self):
        self.client.post(f"/clientes/{self.cliente.pk}/vehiculo/nuevo/", self.datos())
        v = Vehiculo.objects.get(vin="WBA8E9G50GNT77777")
        self.assertFalse(hasattr(v, "foto"))
        self.assertContains(self.client.get("/vehiculos/"), f"/vehiculos/{v.pk}/foto/")
        r = self.client.post(f"/vehiculos/{v.pk}/foto/", {"foto": _imagen(), "desde": "catalogo"})
        self.assertRedirects(r, "/vehiculos/")
        primera = Vehiculo.objects.get(pk=v.pk).foto.pk
        self.assertRedirects(self.client.post(f"/vehiculos/{v.pk}/foto/", {"foto": _imagen("PNG")}), f"/vehiculos/{v.pk}/")
        self.assertNotEqual(Vehiculo.objects.get(pk=v.pk).foto.pk, primera)  # enlace nuevo: no queda la foto en caché
        self.client.post(f"/vehiculos/{v.pk}/foto/borrar/")
        self.assertFalse(hasattr(Vehiculo.objects.get(pk=v.pk), "foto"))

    def test_error_en_vin_no_pierde_la_foto(self):
        url = f"/clientes/{self.cliente.pk}/vehiculo/nuevo/"
        r = self.client.post(url, self.datos(vin="CORTO", foto=_imagen()))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'name="foto_previa"')
        self.client.post(url, self.datos(foto_previa=r.context["foto_previa"]))
        self.assertTrue(Vehiculo.objects.get(vin="WBA8E9G50GNT77777").foto.pk)

    def test_doble_clic_en_guardar(self):
        from unittest import mock

        url = f"/clientes/{self.cliente.pk}/vehiculo/nuevo/"
        self.client.post(url, self.datos(foto=_imagen()))
        v = Vehiculo.objects.get(vin="WBA8E9G50GNT77777")
        # El segundo envío llega después de guardado el primero
        self.assertRedirects(self.client.post(url, self.datos(foto=_imagen())), f"/vehiculos/{v.pk}/")
        # Los dos al mismo tiempo: la validación aún no ve el auto y la base de datos rechaza el segundo
        with mock.patch("taller.forms.VehiculoForm.validate_unique"):
            self.assertRedirects(self.client.post(url, self.datos(foto=_imagen())), f"/vehiculos/{v.pk}/")
        self.assertEqual(Vehiculo.objects.filter(vin=v.vin).count(), 1)
        # Un VIN que ya estaba registrado desde antes sí se avisa como error
        Vehiculo.objects.filter(pk=v.pk).update(creado=timezone.now() - timedelta(days=1))
        r = self.client.post(url, self.datos())
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context["form"].has_error("vin"))

    def test_archivo_invalido_y_login(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        malo = lambda: SimpleUploadedFile("x.jpg", b"no soy foto")  # noqa: E731
        r = self.client.post(f"/clientes/{self.cliente.pk}/vehiculo/nuevo/", self.datos(foto=malo()))
        self.assertContains(r, "no es una foto válida")
        self.assertFalse(Vehiculo.objects.filter(vin="WBA8E9G50GNT77777").exists())
        self.client.post(f"/vehiculos/{self.v.pk}/foto/", {"foto": _imagen()})
        foto = Vehiculo.objects.get(pk=self.v.pk).foto.pk
        self.client.post(f"/vehiculos/{self.v.pk}/foto/", {"foto": malo()})
        self.assertEqual(Vehiculo.objects.get(pk=self.v.pk).foto.pk, foto)  # un archivo malo no borra la anterior
        self.client.logout()
        self.assertEqual(self.client.get(f"/vehiculos/foto/{foto}/").status_code, 302)

    def test_foto_en_los_historiales_del_cliente(self):
        from .factura_pdf import generar_pdf_historial
        sin = generar_pdf_historial(self.v)
        self.client.post(f"/vehiculos/{self.v.pk}/foto/", {"foto": _imagen()})
        v = Vehiculo.objects.get(pk=self.v.pk)
        self.assertNotIn(b"/Subtype /Image /Type /XObject /Width 480", sin)
        self.assertIn(b"/Width 480", generar_pdf_historial(v))
        Vehiculo.objects.filter(pk=v.pk).update(qr_activo=True)
        otro = Vehiculo.objects.create(cliente=self.cliente, vin="WBA8E9G50GNT99999", modelo="M3", anio=2020,
                                       qr_activo=True)
        self.client.logout()
        for base, ajena in ((f"/vehicle-history/{v.token_historial}/", f"/vehicle-history/{otro.token_historial}/"),
                            (f"/qr/{v.token_qr}/", f"/qr/{otro.token_qr}/")):
            ruta = f"photo/v/{v.foto.pk}/"
            self.assertContains(self.client.get(base), base + ruta)
            self.assertEqual(self.client.get(base + ruta)["Content-Type"], "image/jpeg")
            self.assertEqual(self.client.get(ajena + ruta).status_code, 404)
        Vehiculo.objects.filter(pk=v.pk).update(qr_activo=False)
        self.assertEqual(self.client.get(f"/qr/{v.token_qr}/photo/v/{v.foto.pk}/").status_code, 404)


class BorrarClienteTests(Base):
    def setUp(self):
        super().setUp()
        self.client.force_login(User.objects.create_user("jefe", password="clave-segura-123"))
        self.url = f"/clientes/{self.cliente.pk}/borrar/"

    def test_borra_cliente_con_todo_lo_suyo(self):
        o = self.orden()
        p = Presupuesto.objects.create(vehiculo=self.v, orden=o)
        Presupuesto.objects.create(vehiculo=self.v)
        otro = Cliente.objects.create(nombre="Beto")
        r = self.client.get(self.url)  # abrir la página solo pregunta
        self.assertContains(r, "Sí, borrar")
        self.assertTrue(Cliente.objects.filter(pk=self.cliente.pk).exists())
        r = self.client.post(self.url, follow=True)
        self.assertContains(r, "Cliente borrado: Ana.")
        self.assertEqual(list(Cliente.objects.all()), [otro])
        self.assertFalse(Vehiculo.objects.exists() or OrdenServicio.objects.exists()
                         or Presupuesto.objects.filter(pk=p.pk).exists() or RenglonOrden.objects.exists())

    def test_con_factura_no_borra_nada(self):
        f = self.orden().facturar()
        Presupuesto.objects.create(vehiculo=self.v)
        self.orden()  # otra orden sin facturar
        r = self.client.post(self.url, follow=True)
        self.assertContains(r, "no se puede borrar")
        self.assertContains(r, f.folio)
        self.assertNotContains(r, "Sí, borrar")
        self.assertEqual((Cliente.objects.count(), Vehiculo.objects.count(), OrdenServicio.objects.count(),
                          Presupuesto.objects.count()), (1, 1, 2, 1))

    def test_requiere_sesion(self):
        self.client.logout()
        self.assertEqual(self.client.post(self.url).status_code, 302)
        self.assertTrue(Cliente.objects.filter(pk=self.cliente.pk).exists())
