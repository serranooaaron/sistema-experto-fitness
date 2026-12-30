"""Pruebas de la progresión del ciclo: duración según el perfil, avance semana a semana y descarga."""

import itertools
import re
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from engine.plan import armar_plan
from engine.progresion import AUMENTOS
from tests.test_motor import MOTOR, PERFIL_BASE
from utils.pdf_generator import generar_pdf

APP = Path(__file__).resolve().parent.parent / 'app.py'
LESIONES = ['dolor_lumbar', 'molestia_hombro', 'molestia_rodilla', 'molestia_muneca']
PERFIL = {**PERFIL_BASE, 'sueno': 8, 'estres': 'bajo'}


def plan(salud=(), autorizado=False, **cambios):
    return armar_plan({**PERFIL, **cambios}, salud, (), autorizado, motor=MOTOR)


def reglas(resultado):
    return {regla for regla, _ in resultado['traza']} & {'R49', 'R50', 'R51', 'R52'}


class TestReglas(unittest.TestCase):

    def test_la_duracion_depende_del_perfil(self):
        casos = [
            (dict(experiencia='principiante'), 6, 'R51'),
            (dict(experiencia='intermedio'), 5, 'R52'),
            (dict(experiencia='avanzado'), 5, 'R52'),
            (dict(experiencia='avanzado', estres='alto'), 4, 'R50'),
            (dict(experiencia='principiante', sueno=5), 4, 'R50'),
            (dict(experiencia='avanzado', salud=['hipertension'], autorizado=True), 4, 'R49'),
            # Con las dos cosas manda la condición de salud, y se declara una sola progresión
            (dict(experiencia='avanzado', estres='alto', salud=['hipertension'], autorizado=True), 4, 'R49'),
        ]
        for cambios, semanas, regla in casos:
            with self.subTest(cambios):
                resultado = plan(**cambios)
                self.assertEqual(len(resultado['progresion']['semanas']), semanas)
                self.assertEqual(reglas(resultado), {regla})

    def test_con_una_lesion_el_peso_sube_menos(self):
        for lesion, experiencia in itertools.product(LESIONES, ['principiante', 'avanzado']):
            with self.subTest(lesion=lesion, experiencia=experiencia):
                resultado = plan([lesion], experiencia=experiencia)
                sano = plan(experiencia=experiencia)
                self.assertIn('R53', {regla for regla, _ in resultado['traza']})
                self.assertNotIn('10 %', resultado['progresion']['pasos'][1])
                self.assertEqual({s['reserva'] for s in resultado['progresion']['semanas'][:-1]}, {'3'})
                self.assertEqual(len(resultado['progresion']['semanas']), len(sano['progresion']['semanas']))
                grupo = next(g for g in resultado['explicacion'] if g['titulo'] == 'Progresión')
                self.assertEqual(grupo['pasos'][-1]['regla'], 'R53')
                self.assertIn('ritmo cuidado', grupo['pasos'][-1]['conclusion'][0])

    def test_un_plan_bloqueado_no_trae_progresion(self):
        resultado = plan(salud=['hipertension'])
        self.assertNotIn('progresion', resultado)
        self.assertEqual(reglas(resultado), set())

    def test_la_explicacion_la_incluye(self):
        grupo = next(g for g in plan(experiencia='avanzado')['explicacion'] if g['titulo'] == 'Progresión')
        self.assertEqual(grupo['pasos'][-1]['conclusion'], ['Ciclo de 5 semanas, a ritmo normal'])


class TestSemanas(unittest.TestCase):

    def test_todos_los_perfiles_avanzan_y_descargan(self):
        perfiles = itertools.product(['principiante', 'intermedio', 'avanzado'], [3, 4, 6], [5, 8], [30, 65],
                                     [(), ('hipertension',)])
        for experiencia, dias, sueno, edad, salud in perfiles:
            with self.subTest(experiencia=experiencia, dias=dias, sueno=sueno, edad=edad, salud=salud):
                resultado = plan(salud, bool(salud), experiencia=experiencia, dias_disponibles=dias, sueno=sueno, edad=edad)
                *carga, descarga = resultado['progresion']['semanas']
                esquema = resultado['esquema']
                minimo, maximo = (int(n) for n in re.findall(r'\d+', esquema['repeticiones']))

                repeticiones = [int(s['repeticiones']) for s in carga]
                series = [int(s['series']) for s in carga]
                reserva = [int(s['reserva']) for s in carga]
                self.assertEqual((repeticiones[0], repeticiones[-1]), (minimo, maximo))
                self.assertEqual(repeticiones, sorted(repeticiones))
                self.assertEqual((series[0], series[-1]), (esquema['series_min'], esquema['series_max']))
                self.assertEqual(series, sorted(series))
                self.assertEqual(reserva, sorted(reserva, reverse=True))
                self.assertGreaterEqual(min(reserva), 3 if salud or sueno < 6 else 2)

                self.assertEqual([s['descarga'] for s in carga], [False] * len(carga))
                self.assertTrue(descarga['descarga'])
                self.assertLess(int(descarga['series']), series[0])
                self.assertEqual(int(descarga['repeticiones']), minimo)
                self.assertGreater(int(descarga['reserva'].split()[0]), reserva[0])

    def test_el_peso_sube_al_superar_el_rango_en_dos_sesiones(self):
        paso = plan(experiencia='avanzado')['progresion']['pasos'][1]
        self.assertIn('dos sesiones seguidas', paso)
        self.assertIn('1 o 2 repeticiones más que las de la semana', paso)
        self.assertIn('hasta 10 %', paso)

    def test_el_aumento_nunca_pasa_del_diez_por_ciento(self):
        for ritmo, texto in AUMENTOS.items():
            with self.subTest(ritmo):
                tope = max(int(n) for n in re.findall(r'\d+', texto))
                self.assertLessEqual(tope, 5 if ritmo == 'cuidado' else 10)


class TestPantallaYPdf(unittest.TestCase):

    def setUp(self):
        self.app = AppTest.from_file(str(APP), default_timeout=60).run()

    def test_muestra_la_tabla_y_los_pasos(self):
        next(c for c in self.app.checkbox if 'Ninguna' in c.label).check().run()
        self.app.button[0].click().run()
        self.assertFalse(self.app.exception)
        self.assertIn('📈 Progresión del ciclo', [s.value for s in self.app.subheader])
        tabla = next(t.value for t in self.app.table if 'En reserva' in t.value.columns)
        self.assertTrue(tabla.index[-1].endswith('(descarga)'))
        self.assertTrue(any('dos sesiones seguidas' in m.value for m in self.app.markdown))

    def test_el_pdf_crece_con_la_progresion(self):
        resultado = plan(experiencia='avanzado')
        con = generar_pdf(resultado)
        sin = generar_pdf({**resultado, 'progresion': None})
        self.assertTrue(con.startswith(b'%PDF'))
        self.assertGreater(len(con), len(sin))


if __name__ == '__main__':
    unittest.main()
