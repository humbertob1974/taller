from django.urls import path

from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("clientes/", views.clientes, name="clientes"),
    path("clientes/nuevo/", views.cliente_form, name="cliente_nuevo"),
    path("clientes/<int:pk>/", views.cliente_detalle, name="cliente_detalle"),
    path("clientes/<int:pk>/editar/", views.cliente_form, name="cliente_editar"),
    path("clientes/<int:cliente_pk>/vehiculo/nuevo/", views.vehiculo_form, name="vehiculo_nuevo"),
    path("vehiculos/", views.vehiculos, name="vehiculos"),
    path("vehiculos/<int:pk>/", views.vehiculo_detalle, name="vehiculo_detalle"),
    path("vehiculos/<int:pk>/editar/", views.vehiculo_form, name="vehiculo_editar"),
    path("vehiculos/<int:vehiculo_pk>/orden/nueva/", views.orden_nueva, name="orden_nueva"),
    path("ordenes/", views.ordenes, name="ordenes"),
    path("ordenes/<int:pk>/", views.orden_detalle, name="orden_detalle"),
    path("ordenes/<int:pk>/editar/", views.orden_editar, name="orden_editar"),
    path("ordenes/<int:pk>/facturar/", views.orden_facturar, name="orden_facturar"),
    path("facturas/", views.facturas, name="facturas"),
    path("facturas/<int:pk>/", views.factura_detalle, name="factura_detalle"),
    path("facturas/<int:pk>/pdf/", views.factura_pdf, name="factura_pdf"),
    path("facturas/<int:pk>/enviar/", views.factura_enviar, name="factura_enviar"),
    path("recordatorios/", views.recordatorios, name="recordatorios"),
    path("recordatorios/enviar/", views.recordatorios_enviar, name="recordatorios_enviar"),
    path("recordatorios/<int:pk>/descartar/", views.recordatorio_descartar, name="recordatorio_descartar"),
    path("promociones/", views.promociones, name="promociones"),
    path("promociones/<int:pk>/enviar/", views.promocion_enviar, name="promocion_enviar"),
    path("mensajes/", views.bitacora, name="bitacora"),
]
