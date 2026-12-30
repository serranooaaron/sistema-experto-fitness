"""Pruebas de la explicación: de qué sale cada conclusión y qué haría falta para otro esquema."""

import itertools
import unittest

from engine.alternativas import ESQUEMAS, otros_esquemas
from engine.explicacion import explicar
from engine.rules import MotorFitnessNutricion
from tests.test_motor import MOTOR, PERFIL_BASE, bloqueado, esquemas, inferir, reglas


def explicacion(**perfil):
    """Corre el motor compartido y devuelve la explicación por título."""
    inferir(**perfil)
    return {grupo['titulo']: grupo['pasos'] for grupo in explicar(MOTOR)}


def reglas_de(pasos):
    return [p['regla'] for p in pasos]


class TestCadena(unittest.TestCase):

    def test_encadena_el_sueno_con_el_volumen(self):
        pasos = explicacion(experiencia='intermedio', sueno=5, estres='bajo')['Plan de entrenamiento']
        self.assertEqual(reglas_de(pasos), ['R33', 'R09', 'R15', 'R34'])
        self.assertIn('5 h de sueño', pasos[0]['apoyo'])
        self.assertEqual(pasos[0]['conclusion'], ['Fatiga acumulada'])
        self.assertIn('Fatiga acumulada', pasos[-1]['apoyo'])
        self.assertIn('2 a 3 series', pasos[-1]['conclusion'][0])

    def test_solo_muestra_los_datos_que_uso_la_regla(self):
        pasos = explicacion(experiencia='avanzado', dias_disponibles=5)['Plan de entrenamiento']
        self.assertEqual(pasos[0]['apoyo'], ['Nivel avanzado', '5 días por semana'])

    def test_no_mezcla_reglas_de_otra_conclusion(self):
        partes = explicacion(experiencia='avanzado', salud=['molestia_rodilla'], nutricion=['celiaquia'])
        self.assertFalse(set(reglas_de(partes['Plan de entrenamiento'])) & {'R12', 'R20', 'R26', 'R28'})
        self.assertEqual(reglas_de(partes['Ejercicios reemplazados']), ['R26', 'R28'])
        self.assertEqual(reglas_de(partes['Nutrición']), ['R12', 'R20'])

    def test_dos_causas_de_la_misma_conclusion_aparecen_las_dos(self):
        pasos = explicacion(edad=50, sueno=5, estres='bajo')['Plan de entrenamiento']  # fatiga y edad
        self.assertTrue({'R04', 'R04b'} <= set(reglas_de(pasos)))

    def test_la_recuperacion_baja_nombra_su_causa(self):
        def motivo(**perfil):
            return explicacion(**perfil)['Plan de entrenamiento'][0]['motivo']
        self.assertEqual(motivo(edad=45), 'Capacidad de recuperación baja por tener 40 años o más.')
        self.assertEqual(motivo(actividad='sedentario'),
                         'Capacidad de recuperación baja por una vida diaria sedentaria.')

    def test_el_veganismo_explica_las_reglas_vegetarianas(self):
        pasos = explicacion(nutricion=['veganismo'], objetivo='perdidagrasa')['Nutrición']
        self.assertEqual(pasos[0]['apoyo'], ['Veganismo'])
        self.assertTrue({'R30', 'R19', 'R32'} <= set(reglas_de(pasos)))

    def test_un_bloqueo_se_explica_solo_con_sus_causas(self):
        partes = explicacion(salud=['dolor_pecho', 'diabetes'])
        self.assertEqual(list(partes), ['Por qué no hay plan'])
        self.assertEqual(set(reglas_de(partes['Por qué no hay plan'])), {'R37', 'R39'})

    def test_reset_borra_la_explicacion_anterior(self):
        inferir(salud=['dolor_pecho'])
        MOTOR.reset()
        self.assertEqual(MOTOR.disparos, [])
        self.assertEqual(explicar(MOTOR), [])

    def test_en_todo_perfil_cada_paso_se_apoya_en_datos_o_en_un_paso_anterior(self):
        fallas = []
        for edad, act, exp, obj, dias, (sueno, estres), salud, nut in itertools.product(
                [25, 45], ['sedentario', 'fuerte'], ['principiante', 'intermedio', 'avanzado'],
                ['hipertrofia', 'perdidagrasa', 'fuerza'], [3, 5], [(5, 'alto'), (8, 'bajo')],
                [[], ['dolor_lumbar', 'molestia_muneca'], ['hipertension', 'diabetes']], [[], ['veganismo', 'celiaquia']]):
            hechos = inferir(salud, nut, True, edad=edad, actividad=act, experiencia=exp, objetivo=obj,
                             dias_disponibles=dias, sueno=sueno, estres=estres)
            grupos = explicar(MOTOR)
            datos = MOTOR.datos_cargados()
            for grupo in grupos:
                conocido = set(datos)
                for paso in grupo['pasos']:
                    if not paso['apoyo'] or not paso['conclusion'] or not set(paso['apoyo']) <= conocido:
                        fallas.append((grupo['titulo'], paso))
                    conocido |= set(paso['conclusion'])
            explicadas = {r for g in grupos for r in reglas_de(g['pasos'])}
            # Las reglas que no llegan a ninguna conclusión (R03 en un avanzado, por ejemplo) quedan solo en la traza
            if not explicadas <= reglas(hechos) or len(grupos) < 2:
                fallas.append(('reglas', explicadas - reglas(hechos)))
        self.assertEqual(fallas[:3], [], f'{len(fallas)} pasos con problemas')


class TestOtrosEsquemas(unittest.TestCase):

    def _otros(self, salud=(), autorizado=False, **cambios):
        return dict(otros_esquemas({**PERFIL_BASE, 'sueno': 8, 'estres': 'bajo', **cambios}, salud, autorizado))

    def test_intermedio_con_tres_dias_y_push_pull_legs(self):
        self.assertEqual(self._otros(experiencia='intermedio')['Push / Pull / Legs'],
                         ['nivel avanzado', '4 días o más por semana'])

    def test_avanzado_con_tres_dias_solo_necesita_mas_dias(self):
        self.assertEqual(self._otros(experiencia='avanzado')['Push / Pull / Legs'], ['4 días o más por semana'])

    def test_principiante_cansado_necesita_descansar(self):
        self.assertEqual(self._otros(sueno=5, estres='alto')['Fullbody Estándar'],
                         ['6 h o más de sueño', 'estrés bajo o moderado'])

    def test_no_ofrece_el_esquema_que_ya_tiene(self):
        otros = self._otros(experiencia='intermedio')
        self.assertNotIn('División Torso / Pierna', otros)
        self.assertEqual(len(otros), len(ESQUEMAS) - 1)

    def test_no_ofrece_lo_que_la_seguridad_impide(self):
        # Con una lesión lumbar grave un principiante no recibe plan: ningún Fullbody es alcanzable
        otros = self._otros(salud=['lesion_lumbar_grave'], autorizado=True, experiencia='intermedio')
        self.assertIsNone(otros['Fullbody Estándar'])
        self.assertIsNone(otros['Fullbody Adaptativo'])
        self.assertIsNotNone(otros['Push / Pull / Legs'])

    def test_el_catalogo_de_esquemas_coincide_con_el_motor(self):
        vistos = {esquemas(inferir(edad=edad, experiencia=exp, dias_disponibles=dias))[0]['esquema']
                  for edad, exp, dias in itertools.product(
                      [25, 45], ['principiante', 'intermedio', 'avanzado'], [3, 5])}
        self.assertEqual(vistos, set(ESQUEMAS))

    def test_todo_perfil_sin_bloqueo_puede_explicar_los_cinco_esquemas(self):
        motor = MotorFitnessNutricion()
        for edad, act, exp, dias, (sueno, estres) in itertools.product(
                [25, 60], ['sedentario', 'moderado'], ['principiante', 'avanzado'], [2, 6], [(5, 'alto'), (8, 'bajo')]):
            perfil = {**PERFIL_BASE, 'edad': edad, 'actividad': act, 'experiencia': exp,
                      'dias_disponibles': dias, 'sueno': sueno, 'estres': estres}
            with self.subTest(**perfil):
                otros = otros_esquemas(perfil, motor=motor)
                self.assertEqual([n for n, c in otros if not c], [])

    def test_los_umbrales_valen_para_todo_el_rango_que_anuncian(self):
        # "4 días o más", "6 h o más", "menos de 40 años": el esquema tiene que salir en todo ese rango
        for dias in [4, 5, 6]:
            self.assertEqual(esquemas(inferir(experiencia='avanzado', dias_disponibles=dias))[0]['esquema'],
                             'Push / Pull / Legs')
        for dias in [2, 3]:
            self.assertEqual(esquemas(inferir(experiencia='avanzado', dias_disponibles=dias))[0]['esquema'],
                             'División Torso / Pierna (alto volumen)')
        for edad, sueno, estres, act in itertools.product(
                [18, 39], [6, 10], ['bajo', 'moderado'], ['ligero', 'moderado', 'fuerte']):
            hechos = inferir(edad=edad, sueno=sueno, estres=estres, actividad=act)
            self.assertEqual(esquemas(hechos)[0]['esquema'], 'Fullbody Estándar')
        for edad in [40, 80]:
            self.assertEqual(esquemas(inferir(edad=edad))[0]['esquema'], 'Fullbody Adaptativo')


if __name__ == '__main__':
    unittest.main()
