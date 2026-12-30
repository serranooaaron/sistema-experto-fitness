"""Pruebas del menú de ejemplo: restricciones, porciones, derivaciones y cómo se muestra."""

import itertools
import re
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from engine.alimentos import ALIMENTOS
from engine.calculations import calcular_metabolismo
from engine.menu import CALORIAS_MINIMAS, EXCLUYE, armar_menu
from engine.plan import armar_plan
from engine.platos import COMIDAS, PLATOS, SUPLEMENTO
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


def menu_de(m, dieta=(), enfoque='energetico'):
    return armar_menu(m, dieta, [{'accion': 'elegir', 'enfoque': enfoque, 'texto': 'motivo'}])


def alimentos(opcion):
    return [(POR_NOMBRE[nombre], porcion) for c in opcion['comidas'] for nombre, porcion in c['alimentos']]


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
        platos = [p for dias in PLATOS.values() for dia in dias for opciones in dia.values() for p in opciones]
        usados = {c for p in platos for claves, *_ in p.ingredientes for c in claves}
        usados |= {c for claves, *_ in SUPLEMENTO.values() for c in claves}
        self.assertEqual(usados, set(ALIMENTOS))
        self.assertEqual(len({a.fdc for a in ALIMENTOS.values()}), len(ALIMENTOS))


class TestMenu(unittest.TestCase):

    def test_ninguna_combinacion_incluye_algo_prohibido(self):
        for enfoque, dieta, kcal in itertools.product(PLATOS, DIETAS, [1200, 2200, 4500]):
            with self.subTest(enfoque=enfoque, dieta=dieta, kcal=kcal):
                prohibido = set().union(*(EXCLUYE[r] for r in dieta))
                opciones = menu_de(metabolismo(kcal), dieta, enfoque)['opciones']
                self.assertEqual(len(opciones), 2)
                for opcion in opciones:
                    usados = alimentos(opcion)
                    self.assertFalse([a.nombre for a, _ in usados if a.contiene & prohibido])
                    self.assertEqual(len(usados), len({(c['nombre'], n) for c in opcion['comidas'] for n, _ in c['alimentos']}))
                    self.assertEqual([c['nombre'] for c in opcion['comidas']], list(COMIDAS))
                    self.assertTrue(all(len(c['alimentos']) >= 3 for c in opcion['comidas']))

    def test_las_dos_opciones_tienen_platos_distintos(self):
        for enfoque, dieta in itertools.product(PLATOS, DIETAS):
            with self.subTest(enfoque=enfoque, dieta=dieta):
                primera, segunda = menu_de(metabolismo(2200), dieta, enfoque)['opciones']
                self.assertFalse({c['plato'] for c in primera['comidas']} & {c['plato'] for c in segunda['comidas']})

    def test_el_nombre_del_plato_coincide_con_lo_que_lleva(self):
        cortos = {a.corto for a in ALIMENTOS.values()} - {'proteína de soja'}
        for enfoque, dieta, kcal in itertools.product(PLATOS, DIETAS, [1250, 3000]):
            for opcion in menu_de(metabolismo(kcal), dieta, enfoque)['opciones']:
                for comida in opcion['comidas']:
                    lleva = ' '.join(POR_NOMBRE[n].corto for n, _ in comida['alimentos'])
                    nombrados = [c for c in cortos if re.search(rf'\b{c}\b', comida['plato'].lower())]
                    with self.subTest(plato=comida['plato']):
                        self.assertTrue(nombrados)
                        self.assertFalse([c for c in nombrados if c not in lleva])
                        self.assertNotIn('{', comida['plato'])
                        self.assertTrue(comida['preparacion'].endswith('.'))

    def test_lo_que_se_muestra_suma_los_totales(self):
        for opcion in menu_de(metabolismo(2300), ['vegetarianismo'])['opciones']:
            totales = opcion['totales']
            for nutriente in ('kcal', 'proteinas', 'carbos', 'grasas', 'fibra'):
                suma = sum(getattr(a, nutriente) * gramos(p) / 100 for a, p in alimentos(opcion))
                self.assertAlmostEqual(suma, totales[nutriente], delta=0.51)
            self.assertEqual(sum(gramos(p) for a, p in alimentos(opcion) if a.vegetal), totales['vegetales'])
            self.assertAlmostEqual(sum(c['calorias'] for c in opcion['comidas']), totales['kcal'], delta=3)
            self.assertAlmostEqual(sum(c['proteinas'] for c in opcion['comidas']), totales['proteinas'], delta=3)

    def test_se_acerca_al_objetivo_y_reparte_la_proteina(self):
        personas = [(50, 160), (75, 172), (110, 180)]
        perfiles = itertools.product(['Masculino', 'Femenino'], personas, [20, 60], ['sedentario', 'fuerte'],
                                     [('hipertrofia', 'energetico'), ('perdidagrasa', 'saciante')],
                                     [(), ('vegetarianismo',), ('veganismo', 'celiaquia'), ('lactosa',)])
        casos = avisos = cortas = 0
        for sexo, (peso, altura), edad, actividad, (objetivo, enfoque), dieta in perfiles:
            m = calcular_metabolismo(edad, peso, altura, sexo, actividad, objetivo)
            for opcion in menu_de(m, dieta, enfoque)['opciones']:
                casos += 1
                with self.subTest(sexo=sexo, peso=peso, edad=edad, actividad=actividad, objetivo=objetivo, dieta=dieta):
                    t = opcion['totales']
                    self.assertLess(abs(t['kcal'] / m['calorias_target'] - 1), 0.05)
                    lejos = any(abs(t[n] / m[c] - 1) > 0.11 for n, c in
                                [('proteinas', 'proteinas_g'), ('carbos', 'carbos_g'), ('grasas', 'grasas_g')])
                    if opcion['notas']:
                        avisos += 1
                    else:
                        self.assertFalse(lejos)
                    # Mínimos diarios de la OMS: 400 g de frutas y verduras y 25 g de fibra (con poca comida, algo menos)
                    self.assertGreaterEqual(t['vegetales'], 400)
                    self.assertGreaterEqual(t['fibra'], 25 if m['calorias_target'] >= 1800 else 20)
                    # Al menos 0,25 g de proteína por kilo en cada comida (ISSN, 2017)
                    referencia = min(peso, 25 * (altura / 100) ** 2)
                    cortas += min(c['proteinas'] for c in opcion['comidas']) < 0.25 * referencia
        self.assertGreater(casos, 300)
        self.assertLess(avisos / casos, 0.10)
        self.assertLess(cortas / casos, 0.03)

    def test_los_platos_para_bajar_de_peso_llenan_mas(self):
        def calorias_por_gramo(enfoque, dieta):
            solidos = [(a, gramos(p)) for o in menu_de(metabolismo(2000), dieta, enfoque)['opciones']
                       for a, p in alimentos(o) if a.medida != 'ml']
            return sum(a.kcal * g / 100 for a, g in solidos) / sum(g for _, g in solidos)
        for dieta in DIETAS:
            with self.subTest(dieta=dieta):
                self.assertLess(calorias_por_gramo('saciante', dieta), calorias_por_gramo('energetico', dieta))

    def test_mas_calorias_dan_mas_comida(self):
        totales = [armar_menu(metabolismo(k))['opciones'][0]['totales']['kcal'] for k in (1400, 2000, 2600, 3200)]
        self.assertEqual(totales, sorted(set(totales)))

    def test_los_mismos_datos_dan_el_mismo_menu(self):
        self.assertEqual(armar_menu(metabolismo(2100)), armar_menu(metabolismo(2100)))

    def test_unidades_legibles(self):
        porciones = [p for k in range(1200, 4600, 300) for d in ((), ('veganismo', 'celiaquia'))
                     for o in armar_menu(metabolismo(k), d)['opciones'] for _, p in alimentos(o)]
        self.assertTrue({'½ unidad (60 g)', '1 unidad (120 g)'} & set(porciones))
        for p in porciones:
            self.assertRegex(p, r'^(\d+ (g|ml)|(\d*½|\d+) \w+ \(\d+ g\))$')
            self.assertNotRegex(p, r'^1 (unidades|cucharaditas|rebanadas|claras)|^([2-9]|\d\d+) (unidad|cucharadita|rebanada|clara) ')

    def test_por_debajo_del_minimo_de_calorias_deriva(self):
        self.assertTrue(armar_menu(metabolismo(CALORIAS_MINIMAS - 1))['derivacion'])
        self.assertFalse(armar_menu(metabolismo(CALORIAS_MINIMAS))['derivacion'])


class TestReglas(unittest.TestCase):

    def test_el_objetivo_decide_los_platos(self):
        for cambios, regla, plato in [(dict(objetivo='perdidagrasa'), 'R54', 'Omelette'), (dict(objetivo='hipertrofia'), 'R55', 'Avena'),
                                      (dict(objetivo='fuerza'), 'R55', 'Avena'), (dict(objetivo='mantenimiento'), 'R55', 'Avena')]:
            with self.subTest(cambios):
                p = plan(**cambios)
                self.assertEqual({r for r, _ in p['traza']} & {'R54', 'R55'}, {regla})
                self.assertTrue(p['menu']['enfoque'])
                self.assertIn(plato, p['menu']['opciones'][0]['comidas'][0]['plato'])

    def test_con_bajo_peso_no_se_eligen_platos_para_adelgazar(self):
        p = plan(objetivo='perdidagrasa', peso=55, altura=175)
        self.assertIn('R55', {r for r, _ in p['traza']})

    def test_las_condiciones_que_dependen_de_la_dieta_derivan(self):
        for condicion in ['diabetes', 'enfermedad_cardiaca', 'otra_condicion']:
            with self.subTest(condicion):
                p = plan([condicion], autorizado=True)
                self.assertEqual(p['menu']['opciones'], [])
                self.assertFalse({r for r, _ in p['traza']} & {'R54', 'R55'})
                self.assertIn('nutricionista', p['menu']['derivacion'][0])
                self.assertIn('R46', [r for r, _ in p['traza']])

    def test_dos_condiciones_muestran_los_dos_motivos(self):
        self.assertEqual(len(plan(['diabetes', 'enfermedad_cardiaca'], autorizado=True)['menu']['derivacion']), 2)

    def test_la_presion_alta_avisa_por_la_sal(self):
        menu = plan(['hipertension'], autorizado=True)['menu']
        self.assertTrue(menu['opciones'])
        self.assertIn('sal', menu['notas'][0])

    def test_la_presion_alta_no_anula_la_derivacion_por_diabetes(self):
        self.assertEqual(plan(['hipertension', 'diabetes'], autorizado=True)['menu']['opciones'], [])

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

    def test_muestra_las_dos_opciones_con_sus_platos(self):
        app = self._generar('ninguna')
        texto = ' '.join(m.value for m in app.markdown)
        for comida in COMIDAS:
            self.assertEqual(texto.count(f'**{comida}: '), 2)
        self.assertEqual([t.label for t in app.tabs][:2], ['Opción 1', 'Opción 2'])
        self.assertTrue(any('fibra' in c.value for c in app.caption))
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
        self.assertNotIn('**Desayuno', ' '.join(m.value for m in app.markdown))
        self.assertTrue(any('nutricionista' in i.value for i in app.info))


if __name__ == '__main__':
    unittest.main()
