"""Pruebas de los controles de salud previos al plan: derivar, pedir autorización o adaptar."""

import itertools
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from engine.calculations import calcular_metabolismo, objetivo_calorico
from engine.facts import AlertaSeguridad, EstrategiaNutricional
from engine.rules import CONDICIONES_CON_AUTORIZACION, FUERA_DE_ALCANCE, SINTOMAS_DE_ALARMA
from engine.routine import rutina_desde_hechos
from tests.test_motor import bloqueado, esquemas, inferir, pautas, reglas
from utils.helpers import RESTRICCIONES

APP = Path(__file__).resolve().parent.parent / 'app.py'
SIEMPRE_DERIVAN = [*SINTOMAS_DE_ALARMA, *FUERA_DE_ALCANCE]


def alertas(hechos):
    return [h for h in hechos if isinstance(h, AlertaSeguridad)]


def cuidados(hechos):
    return [h['texto'] for h in hechos if h.get('tema') == 'salud']


def peso_para(imc, altura=170):
    return imc * (altura / 100) ** 2


class TestDerivacion(unittest.TestCase):

    def test_sintomas_y_situaciones_fuera_de_alcance_derivan_aunque_haya_autorizacion(self):
        for tipo, autorizado in itertools.product(SIEMPRE_DERIVAN, [False, True]):
            with self.subTest(tipo=tipo, autorizado=autorizado):
                hechos = inferir(salud=[tipo], experiencia='avanzado', autorizado=autorizado)
                self.assertEqual(len(alertas(hechos)), 1)
                self.assertEqual(esquemas(hechos), [])
                self.assertEqual(pautas(hechos), [])

    def test_condicion_sin_autorizacion_deriva_en_cualquier_nivel(self):
        for tipo, exp, edad in itertools.product(
                CONDICIONES_CON_AUTORIZACION, ['principiante', 'intermedio', 'avanzado'], [25, 59, 75]):
            with self.subTest(tipo=tipo, exp=exp, edad=edad):
                hechos = inferir(salud=[tipo], experiencia=exp, edad=edad)
                self.assertTrue(bloqueado(hechos))
                self.assertEqual(esquemas(hechos), [])

    def test_cada_causa_suma_su_propio_aviso(self):
        hechos = inferir(salud=['dolor_pecho', 'embarazo', 'diabetes'])
        self.assertEqual({a['causa'] for a in alertas(hechos)}, {'dolor_pecho', 'embarazo', 'diabetes'})

    def test_una_lesion_lumbar_no_repite_el_aviso_de_las_reglas_especificas(self):
        principiante = inferir(salud=['lesion_lumbar_grave'])
        self.assertEqual(len(alertas(principiante)), 1)
        self.assertIn('R02', reglas(principiante))

    def test_toda_condicion_tiene_su_nombre_legible(self):
        for tipo in [*SIEMPRE_DERIVAN, *CONDICIONES_CON_AUTORIZACION]:
            self.assertIn(tipo, RESTRICCIONES)


class TestPlanConAutorizacion(unittest.TestCase):

    def test_adapta_series_y_repeticiones(self):
        for tipo in CONDICIONES_CON_AUTORIZACION:
            with self.subTest(tipo=tipo):
                hechos = inferir(salud=[tipo], experiencia='avanzado', dias_disponibles=5, autorizado=True)
                self.assertFalse(bloqueado(hechos))
                esquema = esquemas(hechos)[0]
                self.assertEqual(esquema['series_por_grupo'], '3 a 4 series')
                self.assertEqual(esquema['repeticiones'], '10 a 15 reps')
                self.assertEqual(len(cuidados(hechos)), 1)

    def test_la_rutina_usa_la_prescripcion_adaptada(self):
        hechos = inferir(salud=['hipertension'], experiencia='intermedio', dias_disponibles=4, autorizado=True)
        ejercicios = [e for s in rutina_desde_hechos(hechos, 4, 'intermedio')['sesiones'] for e in s['ejercicios']]
        self.assertEqual({e['series'] for e in ejercicios}, {'2 a 3 series'})
        self.assertNotIn('8 a 12 reps', {e['repeticiones'] for e in ejercicios})

    def test_con_fatiga_ademas_se_resta_una_sola_serie(self):
        hechos = inferir(salud=['hipertension'], experiencia='avanzado', dias_disponibles=5,
                         sueno=5, estres='alto', autorizado=True)
        self.assertEqual(esquemas(hechos)[0]['series_por_grupo'], '3 a 4 series')

    def test_el_fullbody_adaptativo_ya_es_conservador_y_no_cambia(self):
        hechos = inferir(salud=['diabetes'], edad=50, autorizado=True)
        self.assertEqual(esquemas(hechos)[0]['series_por_grupo'], '2 series')
        self.assertEqual(esquemas(hechos)[0]['repeticiones'], '12 a 15 reps')

    def test_la_autorizacion_sola_no_cambia_el_plan(self):
        con, sin = (inferir(experiencia='avanzado', autorizado=a) for a in (True, False))
        self.assertEqual(reglas(con), reglas(sin))

    def test_la_autorizacion_no_anula_los_bloqueos_por_lesion_lumbar(self):
        self.assertTrue(bloqueado(inferir(salud=['lesion_lumbar_grave'], autorizado=True)))
        self.assertTrue(bloqueado(inferir(salud=['lesion_lumbar_grave'], experiencia='avanzado', edad=61,
                                          objetivo='fuerza', autorizado=True)))

    def test_todo_perfil_autorizado_recibe_un_plan_completo(self):
        fallas = []
        for edad, act, exp, obj, dias, salud in itertools.product(
                [25, 45, 75], ['sedentario', 'fuerte'], ['principiante', 'intermedio', 'avanzado'],
                ['hipertrofia', 'perdidagrasa', 'fuerza', 'mantenimiento'], [3, 4],
                [['hipertension', 'diabetes'], ['lesion_lumbar_grave']]):
            hechos = inferir(salud, edad=edad, actividad=act, experiencia=exp, objetivo=obj,
                             dias_disponibles=dias, autorizado=True)
            if not bloqueado(hechos) and (len(esquemas(hechos)) != 1 or not pautas(hechos)):
                fallas.append((edad, act, exp, obj, dias, salud))
        self.assertEqual(fallas[:5], [], f'{len(fallas)} perfiles con problemas')


class TestBajoPeso(unittest.TestCase):

    def test_imc_menor_a_17_deriva_con_cualquier_objetivo(self):
        for objetivo in ['hipertrofia', 'perdidagrasa', 'fuerza', 'mantenimiento']:
            with self.subTest(objetivo=objetivo):
                self.assertTrue(bloqueado(inferir(peso=peso_para(16.9), objetivo=objetivo)))
                self.assertFalse(bloqueado(inferir(peso=peso_para(17.1), objetivo=objetivo)))

    def test_con_bajo_peso_perder_grasa_pasa_a_mantenimiento(self):
        peso = peso_para(18.4)
        hechos = inferir(peso=peso, objetivo='perdidagrasa')
        enfoques = [h['enfoque'] for h in hechos if isinstance(h, EstrategiaNutricional)]
        self.assertEqual(enfoques, ['mantenimiento_calorico'])
        self.assertNotIn('déficit', ' '.join(pautas(hechos)).lower())
        self.assertEqual(len(cuidados(hechos)), 1)
        m = calcular_metabolismo(25, peso, 170, 'Femenino', 'moderado', objetivo_calorico('perdidagrasa', hechos))
        self.assertEqual(m['calorias_target'], m['tdee'])

    def test_desde_18_5_el_deficit_sigue_igual(self):
        hechos = inferir(peso=peso_para(18.6), objetivo='perdidagrasa')
        self.assertIn('R11', reglas(hechos))
        self.assertNotIn('R42', reglas(hechos))
        self.assertEqual(objetivo_calorico('perdidagrasa', hechos), 'perdidagrasa')

    def test_bajo_peso_con_otro_objetivo_no_cambia_la_estrategia(self):
        hechos = inferir(peso=peso_para(18), objetivo='hipertrofia')
        self.assertIn('R12', reglas(hechos))
        self.assertEqual(objetivo_calorico('hipertrofia', hechos), 'hipertrofia')


class TestCuestionario(unittest.TestCase):
    """Recorre la interfaz: sin responder las preguntas de salud no hay plan."""

    def setUp(self):
        self.app = AppTest.from_file(str(APP), default_timeout=30).run()

    def _marcar(self, *claves):
        for clave in claves:
            self.app.checkbox(key=clave).check()
            self.app.run()

    def _generar(self):
        self.app.button[0].click().run()
        self.assertEqual(len(self.app.exception), 0)

    def _hay_plan(self):
        return any('Plan Generado' in s.value for s in self.app.success)

    def test_sin_responder_no_genera(self):
        self._generar()
        self.assertFalse(self._hay_plan())
        self.assertTrue(self.app.error)

    def test_ninguna_genera_el_plan(self):
        self._marcar('ninguna')
        self._generar()
        self.assertTrue(self._hay_plan())

    def test_el_plan_muestra_su_razonamiento_y_los_otros_esquemas(self):
        self._marcar('ninguna')
        self._generar()
        texto = ' '.join(m.value for m in self.app.markdown)
        self.assertIn('→ **Capacidad de recuperación baja** (R04)', texto)
        self.assertIn('- **Push / Pull / Legs:** nivel avanzado y 4 días o más por semana.', texto)

    def test_respuestas_contradictorias_piden_revisar(self):
        self._marcar('ninguna', 'dolor_pecho')
        self._generar()
        self.assertFalse(self._hay_plan())
        self.assertTrue(self.app.error)

    def test_sintoma_de_alarma_deriva(self):
        self._marcar('dolor_pecho')
        self._generar()
        self.assertFalse(self._hay_plan())
        self.assertTrue(any('pecho' in w.value for w in self.app.warning))
        texto = ' '.join(m.value for m in self.app.markdown)
        self.assertIn('Dolor de pecho → **No se arma un plan** (R37)', texto)
        self.assertNotIn('Push / Pull / Legs', texto)

    def test_presion_alta_genera_solo_con_autorizacion(self):
        self._marcar('hipertension')
        self._generar()
        self.assertFalse(self._hay_plan())
        self._marcar('autorizado')
        self._generar()
        self.assertTrue(self._hay_plan())

    def test_la_lesion_lumbar_grave_de_la_barra_lateral_tambien_pide_autorizacion(self):
        self._marcar('lesion_lumbar_grave', 'ninguna')
        self.assertTrue(self.app.checkbox(key='autorizado'))


if __name__ == '__main__':
    unittest.main()
