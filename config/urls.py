from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

admin.site.site_header = "22 ELEVEN BAVARIAN MOTORWORKS · Administración"
admin.site.site_title = "22 ELEVEN BAVARIAN MOTORWORKS"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("entrar/", auth_views.LoginView.as_view(template_name="taller/login.html"), name="login"),
    path("salir/", auth_views.LogoutView.as_view(), name="logout"),
    path("", include("taller.urls")),
]
