from .models import Configuracion


def taller(request):
    return {"conf": Configuracion.actual()}
