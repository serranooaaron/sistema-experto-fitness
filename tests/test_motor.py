"""Pruebas del motor de inferencia y de los cálculos metabólicos.

Ejecutar desde la raíz del proyecto:
    python -m unittest discover -s tests -v
"""

import itertools
import unittest

from engine.calculations import calcular_metabolismo
from engine.facts import (
    AlertaSeguridad, PrescripcionEntrenamiento, PrescripcionNutricional,
    RestriccionNutricional, RestriccionSalud, Usuario,
)
from engine.rules import MotorFitnessNutricion

PERFIL_BASE = dict(
    edad=25, peso=70.0, altura=170, sexo='Masculino', actividad='moderado',
    experiencia='principiante', objetivo='hipertrofia', dias_disponibles=3,
)


def inferir(salud=(), nutricion=(), **cambios):
    """Corre el motor con el perfil base modificado y devuelve los hechos finales."""
    motor = MotorFitnessNutricion()
    motor.reset()
    motor.declare(Usuario(**{**PERFIL_BASE, **cambios}))
    for tipo in salud:
        motor.declare(RestriccionSalud(tipo=tipo))
    for tipo in nutricion:
        motor.declare(RestriccionNutricional(tipo=tipo))
    motor.run()
    return list(motor.facts.values())


def esquemas(hechos):
    return [h for h in hechos if isinstance(h, PrescripcionEntrenamiento) and 'esquema' in h]


def pautas(hechos):
    return [h['pauta'] for h in hechos if isinstance(h, PrescripcionNutricional)]


def reglas(hechos):
    return {h['regla'] for h in hechos if 'regla' in h}


def bloqueado(hechos):
    return any(isinstance(h, AlertaSeguridad) for h in hechos)


class TestSeguridad(unittest.TestCase):

    def test_bloquea_principiante_con_lesion_lumbar_grave(self):
        hechos = inferir(salud=['lesion_lumbar_grave'])
        self.assertTrue(bloqueado(hechos))
        self.assertEqual(esquemas(hechos), [])
        self.assertEqual(pautas(hechos), [])

    def test_bloquea_fuerza_con_lesion_lumbar_grave_despues_de_los_60(self):
        hechos = inferir(salud=['lesion_lumbar_grave'], edad=61, experiencia='avanzado', objetivo='fuerza')
        self.assertTrue(bloqueado(hechos))
        self.assertIn('R01', reglas(hechos))

    def test_no_bloquea_fuerza_con_lesion_lumbar_grave_a_los_60(self):
        hechos = inferir(salud=['lesion_lumbar_grave'], edad=60, experiencia='avanzado', objetivo='fuerza')
        self.assertFalse(bloqueado(hechos))
        self.assertIn('R17', reglas(hechos))


class TestEntrenamiento(unittest.TestCase):

    def test_principiante_joven_con_actividad_ligera_recibe_rutina(self):
        hechos = inferir(actividad='ligero', edad=30)
        self.assertEqual(len(esquemas(hechos)), 1)
        self.assertIn('R03b', reglas(hechos))

    def test_avanzado_con_menos_de_cuatro_dias_recibe_rutina(self):
        hechos = inferir(experiencia='avanzado', dias_disponibles=3)
        self.assertEqual(len(esquemas(hechos)), 1)
        self.assertIn('R15b', reglas(hechos))

    def test_avanzado_con_cuatro_dias_recibe_push_pull_legs(self):
        hechos = inferir(experiencia='avanzado', dias_disponibles=4)
        self.assertEqual(esquemas(hechos)[0]['esquema'], 'Push / Pull / Legs')

    def test_principiante_mayor_de_40_recibe_volumen_bajo(self):
        hechos = inferir(edad=40)
        self.assertEqual(esquemas(hechos)[0]['esquema'], 'Fullbody Adaptativo')

    def test_reemplaza_ejercicios_por_lumbar_y_hombro(self):
        hechos = inferir(salud=['dolor_lumbar', 'molestia_hombro'], experiencia='intermedio')
        self.assertTrue({'R17', 'R18'} <= reglas(hechos))


class TestNutricion(unittest.TestCase):

    def test_vegetariano_en_superavit_recibe_pauta_vegetal(self):
        hechos = inferir(nutricion=['vegetarianismo'])
        self.assertTrue(pautas(hechos))
        self.assertIn('R24', reglas(hechos))

    def test_celiaco_en_deficit_recibe_pauta_sin_tacc(self):
        hechos = inferir(nutricion=['celiaquia'], objetivo='perdidagrasa')
        self.assertIn('R25', reglas(hechos))

    def test_celiaco_y_vegetariano_recibe_ambas_adaptaciones(self):
        for objetivo in ['hipertrofia', 'perdidagrasa', 'fuerza', 'mantenimiento']:
            with self.subTest(objetivo=objetivo):
                hechos = inferir(nutricion=['celiaquia', 'vegetarianismo'], objetivo=objetivo)
                disparadas = reglas(hechos)
                self.assertTrue(disparadas & {'R19', 'R24'}, 'falta la adaptación vegetariana')
                self.assertTrue(disparadas & {'R20', 'R25'}, 'falta la adaptación sin TACC')
                self.assertNotIn('seitan', ' '.join(pautas(hechos)).lower())  # el seitán es gluten de trigo

    def test_vegetariano_nunca_recibe_proteina_animal_de_carne(self):
        for objetivo in ['hipertrofia', 'perdidagrasa', 'fuerza', 'mantenimiento']:
            with self.subTest(objetivo=objetivo):
                texto = ' '.join(pautas(inferir(nutricion=['vegetarianismo'], objetivo=objetivo))).lower()
                self.assertNotIn('pollo', texto)
                self.assertNotIn('pescado', texto)

    def test_celiaco_nunca_recibe_avena_ni_pasta_comunes(self):
        for objetivo in ['hipertrofia', 'perdidagrasa', 'fuerza', 'mantenimiento']:
            with self.subTest(objetivo=objetivo):
                texto = ' '.join(pautas(inferir(nutricion=['celiaquia'], objetivo=objetivo))).lower()
                self.assertNotIn('(avena, arroz, pasta)', texto)


class TestBarridoCompleto(unittest.TestCase):
    """Recorre todas las combinaciones de la interfaz: ningún perfil queda sin plan."""

    def test_todo_perfil_no_bloqueado_recibe_rutina_y_pauta(self):
        combinaciones = itertools.product(
            [18, 39, 40, 61],
            ['sedentario', 'ligero', 'moderado', 'fuerte'],
            ['principiante', 'intermedio', 'avanzado'],
            ['hipertrofia', 'perdidagrasa', 'fuerza', 'mantenimiento'],
            [3, 4],
            [(), ('dolor_lumbar',), ('lesion_lumbar_grave',), ('molestia_hombro',)],
            [(), ('celiaquia',), ('vegetarianismo',), ('celiaquia', 'vegetarianismo')],
        )
        fallas = []
        for edad, act, exp, obj, dias, salud, nut in combinaciones:
            hechos = inferir(salud, nut, edad=edad, actividad=act, experiencia=exp,
                             objetivo=obj, dias_disponibles=dias)
            if bloqueado(hechos):
                if esquemas(hechos) or pautas(hechos):
                    fallas.append(('bloqueado con plan', edad, act, exp, obj, dias, salud, nut))
                continue
            if len(esquemas(hechos)) != 1 or not pautas(hechos):
                fallas.append(('plan incompleto', edad, act, exp, obj, dias, salud, nut))
        self.assertEqual(fallas[:5], [], f'{len(fallas)} perfiles con problemas')


class TestCalculos(unittest.TestCase):

    def test_fuerza_es_normocalorica_como_indica_la_regla_r12b(self):
        m = calcular_metabolismo(25, 70, 170, 'Masculino', 'moderado', 'fuerza')
        self.assertEqual(m['calorias_target'], m['tdee'])

    def test_deficit_y_superavit(self):
        deficit = calcular_metabolismo(25, 80, 175, 'Femenino', 'ligero', 'perdidagrasa')
        superavit = calcular_metabolismo(25, 80, 175, 'Femenino', 'ligero', 'hipertrofia')
        self.assertLess(deficit['calorias_target'], deficit['tdee'])
        self.assertGreater(superavit['calorias_target'], superavit['tdee'])

    def test_el_deficit_nunca_baja_del_metabolismo_basal(self):
        m = calcular_metabolismo(18, 40, 120, 'Femenino', 'sedentario', 'perdidagrasa')
        self.assertGreaterEqual(m['calorias_target'], m['tmb'])

    def test_macros_validos_en_todo_el_rango_de_la_interfaz(self):
        for edad, peso, altura, sexo, act, obj in itertools.product(
                [18, 40, 80], [40, 70, 100, 150, 200], [120, 150, 170, 200, 220],
                ['Masculino', 'Femenino'], ['sedentario', 'ligero', 'moderado', 'fuerte'],
                ['hipertrofia', 'perdidagrasa', 'fuerza', 'mantenimiento']):
            m = calcular_metabolismo(edad, peso, altura, sexo, act, obj)
            with self.subTest(edad=edad, peso=peso, altura=altura, sexo=sexo, act=act, obj=obj):
                self.assertGreater(m['carbos_g'], 0)
                kcal = m['proteinas_g'] * 4 + m['carbos_g'] * 4 + m['grasas_g'] * 9
                self.assertAlmostEqual(kcal, m['calorias_target'], delta=15)


if __name__ == '__main__':
    unittest.main()
