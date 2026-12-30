"""Pruebas del menú de ejemplo: restricciones, porciones, derivaciones y cómo se muestra."""

import itertools
import re
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from engine.alimentos import ALIMENTOS
from engine.calculations import calcular_metabolismo
from engine.menu import CALORIAS_MINIMAS, COMIDAS, EXCLUYE, SUPLEMENTO, armar_menu
from engine.plan import armar_plan
from tests.test_motor import MOTOR, PERFIL_BASE
from utils.pdf_generator import generar_pdf

APP = Path(__file__).resolve().parent.parent / 'app.py'
PERFIL = {**PERFIL_BASE, 'sueno': 8, 'estres': 'bajo'}
POR_NOMBRE = {a.nombre: a for a in ALIMENTOS.values()}
DIETAS = [c for n in range(len(EXCLUYE) + 1) for c in itertools.combinations(EXCLUYE, n)]


def plan(salud=(), nutricion=(), autorizado=False, **cambios):
    return armar_plan({**PERFIL, **cambios}, salud, nutricion, autorizado, motor=MOTOR)


def metabolismo(kcal, proteinas=None):
    proteinas = proteinas or round(kcal * 0.25 / 4)
    grasas = round(kcal * 0.25 / 9)
    return {'calorias_target': kcal, 'proteinas_g': proteinas, 'grasas_g': grasas,
            'carbos_g': round((kcal - proteinas * 4 - grasas * 9) / 4)}


def alimentos(menu):
    return [(POR_NOMBRE[nombre], porcion) for c in menu['comidas'] for nombre, porcion in c['alimentos']]


def gramos(porcion):
    """'2 rebanadas (60 g)' → 60; '300 ml' → 300."""
    return int(re.search(r'(\d+) (?:g|ml)\)?$', porcion).group(1))


class TestTabla(unittest.TestCase):

    def test_las_calorias_coinciden_con_los_macronutrientes(self):
        # El USDA usa factores propios de cada alimento: con 4-4-9 la mayor diferencia es la de la soja (15 %)
        for clave, a in ALIMENTOS.items():
            with self.subTest(clave):
                calculadas = a.proteinas * 4 + a.carbos * 4 + a.grasas * 9
                self.assertLess(abs(calculadas - a.kcal), max(12, a.kcal * 0.15))

    def test_cada_alimento_se_usa_y_tiene_su_codigo(self):
        usados = {c for lugares in COMIDAS.values() for claves, *_ in lugares for c in claves}
        usados |= {c for claves, *_ in SUPLEMENTO.values() for c in claves}
        self.assertEqual(usados, set(ALIMENTOS))
        self.assertEqual(len({a.fdc for a in ALIMENTOS.values()}), len(ALIMENTOS))


class TestMenu(unittest.TestCase):

    def test_ninguna_combinacion_incluye_algo_prohibido(self):
        for dieta, kcal in itertools.product(DIETAS, [1200, 2200, 4500]):
            with self.subTest(dieta=dieta, kcal=kcal):
                prohibido = set().union(*(EXCLUYE[r] for r in dieta))
                menu = armar_menu(metabolismo(kcal), dieta)
                self.assertFalse([a.nombre for a, _ in alimentos(menu) if a.contiene & prohibido])
                self.assertEqual([c['nombre'] for c in menu['comidas']], list(COMIDAS))
                self.assertTrue(all(len(c['alimentos']) >= 3 for c in menu['comidas']))

    def test_lo_que_se_muestra_suma_los_totales(self):
        menu = armar_menu(metabolismo(2300), ['vegetarianismo'])
        for nutriente, total in menu['totales'].items():
            suma = sum(getattr(a, nutriente) * gramos(p) / 100 for a, p in alimentos(menu))
            self.assertAlmostEqual(suma, total, delta=0.51)
        self.assertAlmostEqual(sum(c['calorias'] for c in menu['comidas']), menu['totales']['kcal'], delta=2)

    def test_se_acerca_al_objetivo_o_lo_avisa(self):
        perfiles = itertools.product(['Masculino', 'Femenino'], [(50, 160), (75, 172), (110, 180)], [20, 60],
                                     ['sedentario', 'fuerte'], ['hipertrofia', 'perdidagrasa'])
        casos = avisos = 0
        for (sexo, (peso, altura), edad, actividad, objetivo), dieta in itertools.product(
                perfiles, [(), ('vegetarianismo',), ('veganismo', 'celiaquia'), ('lactosa',)]):
            m = calcular_metabolismo(edad, peso, altura, sexo, actividad, objetivo)
            menu = armar_menu(m, dieta)
            if menu['derivacion']:
                continue
            casos += 1
            with self.subTest(sexo=sexo, peso=peso, edad=edad, actividad=actividad, objetivo=objetivo, dieta=dieta):
                t = menu['totales']
                self.assertLess(abs(t['kcal'] / m['calorias_target'] - 1), 0.08)
                lejos = any(abs(t[n] / m[c] - 1) > 0.11 for n, c in
                            [('proteinas', 'proteinas_g'), ('carbos', 'carbos_g'), ('grasas', 'grasas_g')])
                if menu['notas']:
                    avisos += 1
                else:
                    self.assertFalse(lejos)
        self.assertGreater(casos, 150)
        self.assertLess(avisos / casos, 0.10)

    def test_mas_calorias_dan_mas_comida(self):
        totales = [armar_menu(metabolismo(k))['totales']['kcal'] for k in (1400, 2000, 2600, 3200)]
        self.assertEqual(totales, sorted(set(totales)))

    def test_los_mismos_datos_dan_el_mismo_menu(self):
        self.assertEqual(armar_menu(metabolismo(2100)), armar_menu(metabolismo(2100)))

    def test_unidades_legibles(self):
        porciones = [p for k in range(1200, 4600, 300) for d in ((), ('veganismo', 'celiaquia'))
                     for _, p in alimentos(armar_menu(metabolismo(k), d))]
        self.assertTrue({'½ unidad (60 g)', '1 unidad (120 g)'} & set(porciones))
        for p in porciones:
            self.assertRegex(p, r'^(\d+ (g|ml)|(\d*½|\d+) \w+ \(\d+ g\))$')
            self.assertNotRegex(p, r'^1 (unidades|cucharaditas|rebanadas)|^([2-9]|\d\d+) (unidad|cucharadita|rebanada) ')

    def test_por_debajo_del_minimo_de_calorias_deriva(self):
        self.assertTrue(armar_menu(metabolismo(CALORIAS_MINIMAS - 1))['derivacion'])
        self.assertFalse(armar_menu(metabolismo(CALORIAS_MINIMAS))['derivacion'])


class TestReglas(unittest.TestCase):

    def test_las_condiciones_que_dependen_de_la_dieta_derivan(self):
        for condicion in ['diabetes', 'enfermedad_cardiaca', 'otra_condicion']:
            with self.subTest(condicion):
                p = plan([condicion], autorizado=True)
                self.assertEqual(p['menu']['comidas'], [])
                self.assertIn('nutricionista', p['menu']['derivacion'][0])
                self.assertIn('R46', [r for r, _ in p['traza']])

    def test_dos_condiciones_muestran_los_dos_motivos(self):
        self.assertEqual(len(plan(['diabetes', 'enfermedad_cardiaca'], autorizado=True)['menu']['derivacion']), 2)

    def test_la_presion_alta_avisa_por_la_sal(self):
        menu = plan(['hipertension'], autorizado=True)['menu']
        self.assertTrue(menu['comidas'])
        self.assertIn('sal', menu['notas'][0])

    def test_la_presion_alta_no_anula_la_derivacion_por_diabetes(self):
        self.assertEqual(plan(['hipertension', 'diabetes'], autorizado=True)['menu']['comidas'], [])

    def test_celiaquia_avisa_por_los_envasados(self):
        self.assertTrue(any('TACC' in n for n in plan(nutricion=['celiaquia'])['menu']['notas']))

    def test_un_plan_bloqueado_no_trae_menu(self):
        for condicion in ['enfermedad_renal', 'trastorno_alimentario', 'embarazo', 'diabetes']:
            with self.subTest(condicion):
                self.assertNotIn('menu', plan([condicion]))

    def test_la_explicacion_dice_por_que_no_hay_menu(self):
        grupo = next(g for g in plan(['diabetes'], autorizado=True)['explicacion'] if g['titulo'] == 'Menú de ejemplo')
        self.assertEqual(grupo['pasos'][-1]['conclusion'], ['No se muestra un menú'])
        self.assertIn('Diabetes', grupo['pasos'][-1]['apoyo'])

    def test_el_pdf_sale_con_menu_y_con_derivacion(self):
        for p in (plan(nutricion=['veganismo', 'celiaquia']), plan(['diabetes'], autorizado=True)):
            self.assertTrue(generar_pdf(p).startswith(b'%PDF'))


class TestPantalla(unittest.TestCase):

    def _generar(self, *claves):
        app = AppTest.from_file(str(APP), default_timeout=30).run()
        for clave in claves:
            app.checkbox(key=clave).check().run()
        app.button[0].click().run()
        self.assertEqual(len(app.exception), 0)
        return app

    def test_muestra_las_cuatro_comidas_y_los_totales(self):
        app = self._generar('ninguna')
        texto = ' '.join(m.value for m in app.markdown)
        for comida in COMIDAS:
            self.assertIn(f'**{comida}** · ', texto)
        self.assertTrue(any(c.value.startswith('Suma ') for c in app.caption))
        self.assertTrue(any('alergia' in c.value for c in app.caption))

    def test_el_peso_cambia_de_a_medio_kilo(self):
        app = AppTest.from_file(str(APP), default_timeout=30).run()
        peso = next(n for n in app.number_input if n.label == 'Peso (kg)')
        self.assertEqual(peso.step, 0.5)
        peso.increment().run()
        self.assertEqual(next(n.value for n in app.number_input if n.label == 'Peso (kg)'), 70.5)

    def test_con_diabetes_deriva_en_lugar_de_mostrar_comidas(self):
        app = self._generar('diabetes', 'autorizado')
        self.assertNotIn('**Desayuno**', ' '.join(m.value for m in app.markdown))
        self.assertTrue(any('nutricionista' in i.value for i in app.info))


if __name__ == '__main__':
    unittest.main()
