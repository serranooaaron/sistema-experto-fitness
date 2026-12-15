"""Pruebas de la rutina semanal que se arma con el catálogo de ejercicios."""

import itertools
import unittest

from data.exercises_db import EJERCICIOS, MARCAS, ROTACIONES, SESIONES
from engine.routine import NIVELES, armar_rutina, rutina_desde_hechos
from tests.test_motor import bloqueado, inferir

PRESCRIPCION = {'series_por_grupo': '3 series', 'repeticiones': '10 a 12 reps', 'descanso': '90 seg'}
POR_NOMBRE = {e['nombre']: e for opciones in EJERCICIOS.values() for e in opciones}


def marcado(nombre, marca):
    return marca in POR_NOMBRE[nombre].get('marcas', ())


def nombres(rutina):
    return [e['ejercicio'] for s in rutina['sesiones'] for e in s['ejercicios']]


class TestCatalogo(unittest.TestCase):

    def test_cada_patron_de_las_sesiones_existe_en_el_catalogo(self):
        for sesion, pasos in SESIONES.items():
            for paso in pasos:
                patron = paso[0] if isinstance(paso, tuple) else paso
                self.assertIn(patron, EJERCICIOS, f'{sesion}: {patron}')

    def test_cada_patron_tiene_opcion_para_principiante_con_todas_las_restricciones(self):
        for patron, opciones in EJERCICIOS.items():
            with self.subTest(patron=patron):
                self.assertTrue(any(
                    not e.get('marcas') and e.get('nivel', 'principiante') == 'principiante'
                    for e in opciones))

    def test_solo_usa_marcas_conocidas(self):
        for e in POR_NOMBRE.values():
            self.assertLessEqual(set(e.get('marcas', ())), set(MARCAS), e['nombre'])

    def test_nombres_unicos_y_niveles_validos(self):
        todos = [e['nombre'] for opciones in EJERCICIOS.values() for e in opciones]
        self.assertEqual(len(todos), len(set(todos)))
        for e in POR_NOMBRE.values():
            self.assertIn(e.get('nivel', 'principiante'), NIVELES)


class TestArmado(unittest.TestCase):

    def test_respeta_los_dias_disponibles_hasta_el_tope_del_esquema(self):
        for esquema, (_, tope) in ROTACIONES.items():
            for dias in range(2, 7):
                with self.subTest(esquema=esquema, dias=dias):
                    rutina = armar_rutina(esquema, dias, PRESCRIPCION)
                    self.assertEqual(len(rutina['sesiones']), min(dias, tope))
                    self.assertEqual(bool(rutina['notas']), dias > tope)

    def test_alterna_las_sesiones_del_esquema(self):
        titulos = [s['titulo'] for s in armar_rutina('Push/Pull/Legs', 6, PRESCRIPCION)['sesiones']]
        self.assertEqual(titulos, ['Día 1 · Push', 'Día 2 · Pull', 'Día 3 · Legs',
                                   'Día 4 · Push', 'Día 5 · Pull', 'Día 6 · Legs'])

    def test_aplica_series_repeticiones_y_descanso_de_la_prescripcion(self):
        for sesion in armar_rutina('Torso/Pierna', 4, PRESCRIPCION)['sesiones']:
            for e in sesion['ejercicios']:
                self.assertEqual(e['series'], '3 series')
                self.assertEqual(e['descanso'], '90 seg')

    def test_sin_restricciones_no_hay_reemplazos(self):
        rutina = armar_rutina('Push/Pull/Legs', 6, PRESCRIPCION)
        self.assertTrue(all(e['nota'] == '' for s in rutina['sesiones'] for e in s['ejercicios']))
        self.assertIn('Sentadilla libre con barra', nombres(rutina))

    def test_restriccion_axial_excluye_cargas_sobre_la_columna_y_lo_anota(self):
        rutina = armar_rutina('Torso/Pierna', 4, PRESCRIPCION, ['axial'])
        self.assertFalse([n for n in nombres(rutina) if marcado(n, 'axial')])
        notas = [e['nota'] for s in rutina['sesiones'] for e in s['ejercicios'] if e['nota']]
        self.assertIn('Reemplaza a Sentadilla libre con barra por restricción lumbar', notas)

    def test_restriccion_overhead_excluye_empujes_sobre_la_cabeza(self):
        rutina = armar_rutina('Push/Pull/Legs', 6, PRESCRIPCION, ['overhead'])
        self.assertFalse([n for n in nombres(rutina) if marcado(n, 'overhead')])
        self.assertIn('Press de hombro neutro con mancuernas', nombres(rutina))

    def test_con_las_dos_restricciones_el_motivo_las_nombra_a_ambas(self):
        rutina = armar_rutina('Push/Pull/Legs', 3, PRESCRIPCION, ['axial', 'overhead'], 'avanzado')
        notas = [e['nota'] for e in rutina['sesiones'][0]['ejercicios'] if e['nota']]
        self.assertIn('Reemplaza a Press militar con barra por restricción lumbar y de hombro', notas)

    def test_con_tres_restricciones_el_motivo_se_lee_como_una_lista(self):
        rutina = armar_rutina('Push/Pull/Legs', 3, PRESCRIPCION, ['axial', 'overhead', 'muneca'], 'avanzado')
        notas = [e['nota'] for e in rutina['sesiones'][0]['ejercicios'] if e['nota']]
        self.assertIn('Reemplaza a Press militar con barra por restricción lumbar, de hombro y de muñeca', notas)

    def test_restriccion_de_rodilla_y_muneca(self):
        rutina = armar_rutina('Torso/Pierna', 4, PRESCRIPCION, ['rodilla', 'muneca'], 'avanzado')
        self.assertFalse([n for n in nombres(rutina) if marcado(n, 'rodilla') or marcado(n, 'muneca')])
        notas = [e['nota'] for s in rutina['sesiones'] for e in s['ejercicios'] if e['nota']]
        self.assertIn('Reemplaza a Sentadilla libre con barra por restricción de rodilla', notas)
        self.assertIn('Reemplaza a Press de banca con barra por restricción de muñeca', notas)

    def test_principiante_no_recibe_ejercicios_de_mas_nivel(self):
        rutina = armar_rutina('Fullbody', 3, PRESCRIPCION, experiencia='principiante')
        self.assertFalse([n for n in nombres(rutina) if POR_NOMBRE[n].get('nivel')])

    def test_no_repite_ejercicio_dentro_de_una_sesion(self):
        for esquema, restricciones in itertools.product(ROTACIONES, [(), ('axial',), ('overhead',), ('rodilla', 'muneca'), tuple(MARCAS)]):
            for sesion in armar_rutina(esquema, 6, PRESCRIPCION, restricciones, 'principiante')['sesiones']:
                lista = [e['ejercicio'] for e in sesion['ejercicios']]
                self.assertEqual(len(lista), len(set(lista)), sesion['titulo'])

    def test_es_determinista(self):
        a = armar_rutina('Fullbody', 3, PRESCRIPCION, ['axial'], 'principiante')
        self.assertEqual(a, armar_rutina('Fullbody', 3, PRESCRIPCION, ['axial'], 'principiante'))


class TestDesdeElMotor(unittest.TestCase):

    def test_principiante_con_dolor_lumbar_recibe_rutina_sin_cargas_axiales(self):
        hechos = inferir(salud=['dolor_lumbar'], dias_disponibles=3)
        rutina = rutina_desde_hechos(hechos, 3, 'principiante')
        self.assertEqual(len(rutina['sesiones']), 3)
        self.assertFalse([n for n in nombres(rutina) if marcado(n, 'axial')])

    def test_perfil_bloqueado_no_tiene_rutina(self):
        hechos = inferir(salud=['lesion_lumbar_grave'])
        self.assertTrue(bloqueado(hechos))
        self.assertIsNone(rutina_desde_hechos(hechos, 3, 'principiante'))

    def test_todo_perfil_no_bloqueado_recibe_una_rutina_valida(self):
        for edad, act, exp, dias, salud in itertools.product(
                [25, 45], ['ligero', 'fuerte'], ['principiante', 'intermedio', 'avanzado'], [2, 3, 4, 6],
                [(), ('dolor_lumbar',), ('molestia_hombro',), ('molestia_rodilla',), ('molestia_muneca',),
                 ('dolor_lumbar', 'molestia_hombro', 'molestia_rodilla', 'molestia_muneca')]):
            hechos = inferir(salud, edad=edad, actividad=act, experiencia=exp, dias_disponibles=dias)
            if bloqueado(hechos):
                continue
            with self.subTest(edad=edad, act=act, exp=exp, dias=dias, salud=salud):
                rutina = rutina_desde_hechos(hechos, dias, exp)
                self.assertIsNotNone(rutina)
                self.assertGreaterEqual(len(rutina['sesiones']), 2)
                for n in nombres(rutina):
                    self.assertFalse('dolor_lumbar' in salud and marcado(n, 'axial'), n)
                    self.assertFalse('molestia_hombro' in salud and marcado(n, 'overhead'), n)
                    self.assertFalse('molestia_rodilla' in salud and marcado(n, 'rodilla'), n)
                    self.assertFalse('molestia_muneca' in salud and marcado(n, 'muneca'), n)


if __name__ == '__main__':
    unittest.main()
