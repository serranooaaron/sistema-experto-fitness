"""Pruebas de la recarga de módulos cuando el código cambia con la app en marcha."""

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Corre en otro proceso: saca módulos de sys.modules y no tiene que afectar al resto de las pruebas
GUION = textwrap.dedent("""
    import sys
    from pathlib import Path
    raiz = Path(sys.argv[1])
    sys.path[:0] = [str(raiz), sys.argv[2]]
    from recarga import descartar_modulos_viejos

    def escribir(texto):
        (raiz / 'utils' / 'textos.py').write_text(texto)

    escribir("VIEJO = 1")
    assert descartar_modulos_viejos(raiz)
    from utils.textos import VIEJO
    import json

    # Sin cambios, los módulos quedan como están
    antes = sys.modules['utils.textos']
    assert not descartar_modulos_viejos(raiz)
    assert sys.modules['utils.textos'] is antes

    # Con un archivo cambiado, se importa la versión nueva
    escribir("VIEJO = 1; NUEVO = 2")
    assert descartar_modulos_viejos(raiz)
    from utils.textos import NUEVO
    assert NUEVO == 2

    # Un archivo agregado también cuenta, y lo que no es de la app no se toca
    (raiz / 'engine' / 'extra.py').write_text("from utils.textos import NUEVO")
    assert descartar_modulos_viejos(raiz)
    from engine.extra import NUEVO
    assert sys.modules['json'] is json
    print('listo')
""")


class TestRecarga(unittest.TestCase):

    def test_importa_la_version_nueva_sin_reiniciar(self):
        with tempfile.TemporaryDirectory() as carpeta:
            for paquete in ('engine', 'utils'):
                Path(carpeta, paquete).mkdir()
                Path(carpeta, paquete, '__init__.py').touch()
            r = subprocess.run([sys.executable, '-B', '-c', GUION, carpeta, str(RAIZ)], capture_output=True, text=True,
                               cwd=carpeta, env={**os.environ, 'PYTHONPATH': ''}, timeout=60)
            self.assertEqual(r.stdout.strip(), 'listo', r.stderr)

    def test_la_app_descarta_antes_de_importar_lo_propio(self):
        codigo = (RAIZ / 'app.py').read_text(encoding='utf-8')
        self.assertLess(codigo.index('\ndescartar_modulos_viejos()'), min(codigo.index('\nfrom engine'), codigo.index('\nfrom utils')))


if __name__ == '__main__':
    unittest.main()
