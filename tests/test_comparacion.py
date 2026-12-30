"""Pruebas del plan completo, la comparación de escenarios y el plan que queda en pantalla."""

import itertools
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from engine.comparacion import comparar
from engine.plan import armar_plan
from tests.test_motor import MOTOR, PERFIL_BASE
from utils.pdf_generator import generar_pdf

APP = Path(__file__).resolve().parent.parent / 'app.py'
PERFIL = {**PERFIL_BASE, 'sueno': 8, 'estres': 'bajo'}


def plan(salud=(), nutricion=(), autorizado=False, **cambios):
    return armar_plan({**PERFIL, **cambios}, salud, nutricion, autorizado, motor=MOTOR)


class TestPlan(unittest.TestCase):

    def test_plan_completo_sirve_para_el_pdf(self):
        p = plan(['hipertension'], ['celiaquia'], True, experiencia='avanzado')
        self.assertEqual((p['bloqueos'], p['faltantes']), ([], []))
        self.assertEqual(p['estrategia'], 'Superávit calórico')
        self.assertTrue(generar_pdf(p).startswith(b'%PDF'))

    def test_un_bloqueo_no_trae_calorias_ni_rutina(self):
        p = plan(['dolor_pecho'])
        self.assertEqual(len(p['bloqueos']), 1)
        self.assertEqual(p['explicacion'][0]['titulo'], 'Por qué no hay plan')
        self.assertFalse({'metabolismo', 'rutina', 'esquema'} & set(p))

    def test_con_bajo_peso_las_calorias_siguen_al_motor(self):
        p = plan(peso=52.0, objetivo='perdidagrasa')
        self.assertEqual(p['metabolismo']['calorias_target'], p['metabolismo']['tdee'])


class TestComparacion(unittest.TestCase):

    def _cambios(self, a, b):
        return {dato: (x, y) for dato, x, y in comparar(a, b)['cambian']}

    def test_mas_dias_para_un_avanzado_cambian_el_esquema_y_no_las_calorias(self):
        c = comparar(plan(experiencia='avanzado'), plan(experiencia='avanzado', dias_disponibles=5))
        cambian = {dato: (x, y) for dato, x, y in c['cambian']}
        self.assertEqual(cambian['Esquema'], ('División Torso / Pierna (alto volumen)', 'Push / Pull / Legs'))
        self.assertEqual(cambian['Días de entrenamiento'], ('3', '5'))
        self.assertIn('Calorías', c['iguales'])
        self.assertEqual([r for r, _ in c['reglas']], ['R10', 'R16'])

    def test_otro_objetivo_cambia_la_nutricion_y_no_el_entrenamiento(self):
        c = comparar(plan(experiencia='intermedio'), plan(experiencia='intermedio', objetivo='perdidagrasa'))
        cambian = {dato: (x, y) for dato, x, y in c['cambian']}
        self.assertEqual(cambian['Estrategia calórica'], ('Superávit calórico', 'Déficit calórico'))
        self.assertIn('Esquema', c['iguales'])
        self.assertTrue(c['agrega'] and c['quita'])

    def test_dormir_poco_baja_las_series_de_la_semana(self):
        antes, despues = self._cambios(plan(experiencia='intermedio'),
                                       plan(experiencia='intermedio', sueno=5))['Series por semana']
        self.assertLess(int(despues.split()[0]), int(antes.split()[0]))

    def test_las_series_por_semana_cuentan_todos_los_ejercicios(self):
        p = plan()  # Fullbody Estándar: 3 series por ejercicio
        total = sum(len(s['ejercicios']) for s in p['rutina']['sesiones']) * 3
        self.assertEqual(self._cambios(p, plan(dias_disponibles=2))['Series por semana'][0], str(total))

    def test_dias_que_el_esquema_no_usa_solo_suman_un_aviso(self):
        c = comparar(plan(), plan(dias_disponibles=6))  # Fullbody entrena 3 días como máximo
        self.assertEqual(c['cambian'], [])
        self.assertEqual(len(c['agrega']), 1)
        self.assertIn('se entrenan 3 días', c['agrega'][0])

    def test_el_mismo_plan_no_tiene_diferencias(self):
        c = comparar(plan(['dolor_lumbar'], ['veganismo']), plan(['dolor_lumbar'], ['veganismo']))
        self.assertEqual((c['cambian'], c['agrega'], c['quita'], c['reglas']), ([], [], [], []))

    def test_comparar_en_un_sentido_y_en_el_otro_es_simetrico(self):
        for cambio in [dict(dias_disponibles=5), dict(objetivo='fuerza'), dict(sueno=5), dict(actividad='sedentario')]:
            with self.subTest(**cambio):
                a, b = plan(experiencia='avanzado'), plan(experiencia='avanzado', **cambio)
                ida, vuelta = comparar(a, b), comparar(b, a)
                self.assertEqual(ida['cambian'], [(d, y, x) for d, x, y in vuelta['cambian']])
                self.assertEqual((ida['agrega'], ida['quita']), (vuelta['quita'], vuelta['agrega']))

    def test_cualquier_par_de_planes_sin_bloqueo_se_puede_comparar(self):
        planes = [plan(['hipertension'], ['veganismo'], True, experiencia=e, objetivo=o, dias_disponibles=d, sueno=s)
                  for e, o, d, s in itertools.product(['principiante', 'intermedio', 'avanzado'],
                                                      ['hipertrofia', 'perdidagrasa', 'fuerza', 'mantenimiento'],
                                                      [2, 6], [4.0, 10.0])]
        for a, b in itertools.combinations(planes, 2):
            c = comparar(a, b)
            self.assertEqual(len(c['cambian']) + len(c['iguales']), 12)


class TestPantalla(unittest.TestCase):

    def setUp(self):
        self.app = AppTest.from_file(str(APP), default_timeout=30).run()
        self.app.checkbox(key='ninguna').check().run()
        self.app.button[0].click().run()

    def _hay_plan(self):
        self.assertEqual(len(self.app.exception), 0)
        return any('Plan Generado' in s.value for s in self.app.success)

    def _avisos(self):
        return ' '.join(w.value for w in self.app.warning)

    def test_el_plan_sigue_en_pantalla_y_avisa_si_cambian_los_datos(self):
        self.assertTrue(self._hay_plan())
        self.assertNotIn('Cambiaste datos', self._avisos())
        calorias = self.app.metric[0].value
        self.app.number_input[1].set_value(90.0).run()  # peso
        self.assertTrue(self._hay_plan())
        self.assertIn('Cambiaste datos', self._avisos())
        self.assertEqual(self.app.metric[0].value, calorias)
        self.app.button[0].click().run()
        self.assertNotIn('Cambiaste datos', self._avisos())
        self.assertNotEqual(self.app.metric[0].value, calorias)

    def test_si_cambian_las_respuestas_de_salud_el_plan_se_oculta(self):
        self.app.checkbox(key='dolor_pecho').check().run()
        self.assertFalse(self._hay_plan())
        self.assertIn('respuestas de salud', self._avisos())

    def test_un_error_al_generar_borra_el_plan_anterior(self):
        self.app.checkbox(key='dolor_pecho').check().run()
        self.app.button[0].click().run()  # contradice a "Ninguna de las anteriores"
        self.app.checkbox(key='dolor_pecho').uncheck().run()
        self.assertFalse(self._hay_plan())

    def test_comparar_muestra_que_cambia_sin_perder_el_plan(self):
        self.app.selectbox(key='comparar_dato').select('objetivo').run()
        self.app.selectbox(key='comparar_objetivo').select('perdidagrasa').run()
        self.assertTrue(self._hay_plan())
        tabla = next(t.value for t in self.app.table if 'Calorías' in t.value.index)
        self.assertEqual(list(tabla.columns), ['Tu plan: Hipertrofia', 'Con: Pérdida de grasa'])
        self.assertNotIn('Esquema', tabla.index)

    def test_la_comparacion_se_puede_descargar_junto_con_el_plan(self):
        def descargas():
            return [b.label for b in self.app.get('download_button')]
        self.assertEqual(descargas(), ['📄 Descargar plan en PDF'])
        self.app.selectbox(key='comparar_dato').select('dias_disponibles').run()
        self.app.selectbox(key='comparar_dias_disponibles').select(5).run()
        self.assertTrue(self._hay_plan())
        self.assertEqual(descargas(), ['📄 Descargar plan en PDF', '📄 Descargar el plan con esta comparación'])

    def test_no_ofrece_comparar_con_el_valor_actual(self):
        self.app.selectbox(key='comparar_dato').select('dias_disponibles').run()
        self.assertEqual(self.app.selectbox(key='comparar_dias_disponibles').options,
                         ['2 días', '4 días', '5 días', '6 días'])

    def test_generar_con_el_valor_comparado_no_compara_el_plan_consigo_mismo(self):
        self.app.selectbox(key='comparar_dato').select('experiencia').run()
        self.app.selectbox(key='comparar_experiencia').select('avanzado').run()
        self.app.selectbox(key='experiencia').select('avanzado').run()
        self.app.button[0].click().run()
        self.assertTrue(self._hay_plan())
        self.assertIsNone(self.app.selectbox(key='comparar_experiencia').value)
        self.assertFalse([t for t in self.app.table if 'Esquema' in t.value.index])

    def test_un_escenario_que_la_seguridad_impide_se_explica(self):
        self.app.checkbox(key='lesion_lumbar_grave').check().run()
        self.app.checkbox(key='autorizado').check().run()
        self.app.selectbox(key='experiencia').select('intermedio').run()
        self.app.button[0].click().run()
        self.assertTrue(self._hay_plan())
        self.app.selectbox(key='comparar_dato').select('experiencia').run()
        self.app.selectbox(key='comparar_experiencia').select('principiante').run()
        self.assertTrue(self._hay_plan())
        self.assertTrue(any('no arma un plan' in e.value for e in self.app.error))


if __name__ == '__main__':
    unittest.main()
