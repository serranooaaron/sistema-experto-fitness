# recarga.py
# Evita que la app publicada quede mezclando versiones después de una actualización.
#
# Streamlit solo vigila los archivos mientras hay alguna sesión abierta. Si el código cambia cuando
# nadie está usando la app, vuelve a leer app.py pero sigue con engine/ y utils/ viejos en memoria,
# y falla al importar algo nuevo. Por eso app.py llama a descartar_modulos_viejos() antes de importarlos.

import importlib
import sys
from pathlib import Path
from threading import Lock

RAIZ = Path(__file__).resolve().parent
PAQUETES = ('engine', 'utils')

_version = None  # estado de los archivos con el que se cargaron los módulos que están en memoria
_candado = Lock()  # cada sesión corre en su propio hilo


def _version_en_disco(raiz):
    archivos = sorted(a for paquete in PAQUETES for a in (raiz / paquete).glob('*.py'))
    return tuple((str(a), a.stat().st_mtime_ns, a.stat().st_size) for a in archivos)


def descartar_modulos_viejos(raiz=RAIZ):
    """Si los archivos cambiaron, saca de memoria los módulos propios para que se vuelvan a importar."""
    global _version
    with _candado:
        actual = _version_en_disco(raiz)
        if actual == _version:
            return False
        for nombre in list(sys.modules):
            if nombre.split('.')[0] in PAQUETES:
                sys.modules.pop(nombre, None)
        importlib.invalidate_caches()
        _version = actual
        return True
