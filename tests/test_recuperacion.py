"""Pruebas del ajuste por sueño y estrés."""

import itertools
import unittest

from engine.routine import rutina_desde_hechos
from tests.test_motor import bloqueado, esquemas, inferir, reglas


def recomendaciones(hechos):
    return [h['texto'] for h in hechos if 'texto' in h and type(h).__name__ == 'Recomendacion']


def series_de(hechos):
    return esquemas(hechos)[0]['series_por_grupo']


class TestFatiga(unittest.TestCase):

    def test_sin_datos_de_sueno_ni_estres_el_motor_funciona_igual(self):
        hechos = inferir(experiencia='intermedio')  # perfiles cargados antes de este cambio
        self.assertNotIn('R33', reglas(hechos))
        self.assertEqual(series_de(hechos), '3 a 4 series')

    def test_con_buen_descanso_no_hay_ajustes(self):
        hechos = inferir(experiencia='intermedio', sueno=7.5, estres='moderado')
        self.assertFalse(reglas(hechos) & {'R33', 'R34', 'R35', 'R36'})
        self.assertEqual(recomendaciones(hechos), [])

    def test_dormir_menos_de_6_horas_es_fatiga(self):
        self.assertIn('R33', reglas(inferir(sueno=5.5, estres='bajo')))
        self.assertNotIn('R33', reglas(inferir(sueno=6, estres='bajo')))

    def test_estres_alto_es_fatiga(self):
        self.assertIn('R33', reglas(inferir(sueno=8, estres='alto')))


class TestAjusteDeVolumen(unittest.TestCase):

    def test_intermedio_con_fatiga_hace_una_serie_menos(self):
        hechos = inferir(experiencia='intermedio', sueno=5, estres='moderado')
        self.assertIn('R34', reglas(hechos))
        self.assertEqual(series_de(hechos), '2 a 3 series')

    def test_avanzado_con_fatiga_hace_una_serie_menos(self):
        hechos = inferir(experiencia='avanzado', dias_disponibles=5, sueno=8, estres='alto')
        self.assertEqual(series_de(hechos), '3 a 4 series')

    def test_la_rutina_usa_las_series_ajustadas(self):
        hechos = inferir(experiencia='intermedio', sueno=5, estres='alto', dias_disponibles=4)
        rutina = rutina_desde_hechos(hechos, 4, 'intermedio')
        self.assertTrue(all(e['series'] == '2 a 3 series' for s in rutina['sesiones'] for e in s['ejercicios']))

    def test_principiante_joven_y_activo_con_fatiga_baja_a_volumen_adaptativo(self):
        normal = inferir(edad=25, actividad='fuerte')
        cansado = inferir(edad=25, actividad='fuerte', sueno=5, estres='bajo')
        self.assertEqual(esquemas(normal)[0]['esquema'], 'Fullbody Estándar')
        self.assertEqual(esquemas(cansado)[0]['esquema'], 'Fullbody Adaptativo')
        self.assertIn('R04b', reglas(cansado))
        self.assertNotIn('R03', reglas(cansado))
        self.assertNotIn('R34', reglas(cansado))  # ya recibe el volumen bajo por su esquema

    def test_el_ajuste_se_aplica_una_sola_vez(self):
        hechos = inferir(experiencia='avanzado', dias_disponibles=5, sueno=4, estres='alto')
        self.assertEqual(series_de(hechos), '3 a 4 series')
        self.assertEqual(sum(1 for h in hechos if h.get('regla') == 'R34'), 1)

    def test_bloqueo_de_seguridad_sigue_mandando(self):
        hechos = inferir(salud=['lesion_lumbar_grave'], sueno=5, estres='alto')
        self.assertTrue(bloqueado(hechos))
        self.assertEqual(esquemas(hechos), [])


class TestRecomendaciones(unittest.TestCase):

    def test_dormir_menos_de_7_horas_recomienda_dormir_mas(self):
        hechos = inferir(sueno=6.5, estres='bajo')
        self.assertIn('R35', reglas(hechos))
        self.assertNotIn('R33', reglas(hechos))  # 6,5 h no alcanza para hablar de fatiga
        self.assertTrue(any('7 a 9 horas' in r for r in recomendaciones(hechos)))

    def test_estres_alto_recomienda_manejarlo(self):
        hechos = inferir(sueno=8, estres='alto')
        self.assertIn('R36', reglas(hechos))
        self.assertEqual(len(recomendaciones(hechos)), 1)


class TestBarridoDescanso(unittest.TestCase):

    def test_todo_perfil_recibe_un_solo_esquema_con_cualquier_descanso(self):
        fallas = []
        for edad, act, exp, dias, sueno, estres in itertools.product(
                [25, 45], ['sedentario', 'ligero', 'moderado', 'fuerte'],
                ['principiante', 'intermedio', 'avanzado'], [3, 4], [4, 6.5, 8], ['bajo', 'moderado', 'alto']):
            hechos = inferir(edad=edad, actividad=act, experiencia=exp, dias_disponibles=dias,
                             sueno=sueno, estres=estres)
            if len(esquemas(hechos)) != 1:
                fallas.append((edad, act, exp, dias, sueno, estres, len(esquemas(hechos))))
        self.assertEqual(fallas[:5], [], f'{len(fallas)} perfiles con problemas')


if __name__ == '__main__':
    unittest.main()
