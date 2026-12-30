"""Pruebas de las preguntas sobre el plan: temas, reemplazos seguros, avisos de salud y el chat en pantalla."""

import re
import unittest
from itertools import combinations
from pathlib import Path

from streamlit.testing.v1 import AppTest

from data.exercises_db import EJERCICIOS
from engine.alimentos import ALIMENTOS
from engine.consultas import EQUIVALENTES, LARGO_MAXIMO, NOMBRES_DE_ALIMENTOS, TEMAS_QUE_SABE, responder, sugerencias
from engine.menu import EXCLUYE
from engine.plan import armar_plan
from engine.routine import NIVELES
from tests.test_motor import MOTOR, PERFIL_BASE

APP = Path(__file__).resolve().parent.parent / 'app.py'
OTROS = [('Fullbody Estándar', 'nivel principiante.'), ('Push / Pull / Legs', 'nivel avanzado.')]


class Caso:
    """Un plan ya armado al que se le hacen preguntas."""

    def __init__(self, salud=(), nutricion=(), autorizado=False, **cambios):
        perfil = {**PERFIL_BASE, 'experiencia': 'intermedio', 'dias_disponibles': 4, 'sueno': 8.0, 'estres': 'bajo', **cambios}
        self.entradas = {'perfil': perfil, 'salud': list(salud), 'nutricion': list(nutricion), 'autorizado': autorizado}
        self.plan = armar_plan(**self.entradas, motor=MOTOR)

    def __call__(self, pregunta):
        return responder(pregunta, self.plan, self.entradas, OTROS)

    def texto(self, pregunta):
        return self(pregunta)['texto']


def no_sabe(respuesta):
    return respuesta['texto'].startswith('No tengo una respuesta')


class TestTemas(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.caso = Caso(objetivo='perdidagrasa')

    def test_explica_el_esquema_con_las_reglas_del_motor(self):
        r = self.caso('¿Por qué me tocó este esquema?')
        self.assertIn('División Torso / Pierna', r['texto'])
        self.assertEqual(r['reglas'], ['R09', 'R15'])

    def test_otro_esquema_dice_que_tendria_que_cambiar(self):
        for pregunta in ['¿Por qué no me dio Push/Pull/Legs?', 'quiero ppl', '¿y push pull?']:
            with self.subTest(pregunta):
                self.assertIn('nivel avanzado', self.caso.texto(pregunta))
        self.assertIn('nivel principiante', self.caso.texto('¿puedo hacer full body?'))
        self.assertIn('Así llegó el sistema', self.caso.texto('¿por qué torso/pierna?'))

    def test_face_pull_es_un_ejercicio_y_no_un_esquema(self):
        self.assertIn('Face pull en polea', self.caso.texto('¿qué es el face pull?'))

    def test_las_calorias_son_las_del_plan_y_la_cuenta_cierra(self):
        texto = self.caso.texto('¿De dónde salen mis calorías?').replace('.', '')
        m = self.caso.plan['metabolismo']
        for valor in (m['calorias_target'], m['tmb'], m['tdee'], m['tdee'] - m['calorias_target']):
            self.assertIn(f'{valor} kcal', texto)

    def test_comer_tanto_o_poco_se_explica_con_las_calorias(self):
        self.assertIn('kcal por día', self.caso.texto('¿por qué tengo que comer tanto?'))

    def test_macronutrientes(self):
        m = self.caso.plan['metabolismo']
        self.assertIn(f"{m['proteinas_g']} g", self.caso.texto('¿cuánta proteína necesito?'))
        self.assertIn(f"{m['carbos_g']} g", self.caso.texto('hidratos'))
        self.assertIn(f"{m['grasas_g']} g", self.caso.texto('¿cuántas grasas por día?'))

    def test_no_promete_cuanto_peso_se_baja(self):
        for pregunta in ['¿En cuánto tiempo bajo de peso?', 'cuanto tardo en perder 5 kilos', '¿cuántos kilos voy a bajar de peso?']:
            with self.subTest(pregunta):
                self.assertIn('no calcula cuánto peso', self.caso.texto(pregunta))

    def test_subir_el_peso_es_la_progresion_y_subir_de_peso_no(self):
        self.assertIn('dos sesiones seguidas', self.caso.texto('¿Cuándo subo el peso?'))
        self.assertIn('kcal por día', self.caso.texto('quiero subir de peso'))

    def test_partes_de_la_progresion(self):
        self.assertIn('última semana del ciclo', self.caso.texto('¿qué es la descarga?'))
        self.assertIn('todavía podrías hacer', self.caso.texto('¿qué significa en reserva?'))
        self.assertIn('repetila', self.caso.texto('no llego a las repeticiones'))
        self.assertIn('Para empezar', self.caso.texto('¿con cuánto peso empiezo?'))

    def test_un_dia_trae_sus_ejercicios(self):
        sesion = self.caso.plan['rutina']['sesiones'][1]
        for pregunta in ['¿Qué hago el día 2?', 'dia dos']:
            texto = self.caso.texto(pregunta)
            for e in sesion['ejercicios']:
                self.assertIn(e['ejercicio'], texto)
        self.assertEqual(self.caso.texto('día 9'), 'Tu rutina tiene 4 días de entrenamiento.')
        self.assertIn('Día 4', self.caso.texto('¿qué hago el día de pierna?'))

    def test_ejercicios_de_un_musculo(self):
        self.assertIn('Curl martillo', self.caso.texto('¿qué ejercicios de bíceps hago?'))
        self.assertIn('Peso muerto', self.caso.texto('ejercicios para glúteos'))
        self.assertIn('Elevación de talones', self.caso.texto('¿cómo trabajo los gemelos?'))

    def test_una_comida_trae_los_dos_platos(self):
        texto = self.caso.texto('¿qué ceno hoy?')
        for opcion in self.caso.plan['menu']['opciones']:
            self.assertIn(opcion['comidas'][3]['plato'], texto)
            self.assertNotIn(opcion['comidas'][0]['plato'], texto)

    def test_una_regla_por_su_numero(self):
        self.assertEqual(self.caso('¿qué es la R15?')['reglas'], ['R15'])
        self.assertEqual(self.caso('regla 9')['reglas'], ['R09'])
        self.assertIn('no se aplicó', self.caso.texto('R99'))

    def test_errores_de_tipeo(self):
        self.assertIn('kcal por día', self.caso.texto('cuantas calorais tengo que comer'))
        self.assertIn('Tu ciclo dura', self.caso.texto('progrecion'))
        self.assertIn('Peso muerto', self.caso.texto('es muy pesado el peso muerto'))  # "pesado" no es "pescado"
        self.assertTrue(no_sabe(self.caso('¿puedo salir a caminar?')))  # "caminar" no es "cambiar"

    def test_lo_que_no_sabe_lo_dice(self):
        for pregunta in ['¿Quién ganó el mundial?', '', '   ', '???', 'asdfgh', '¿entreno en ayunas?', '¿puedo tomar cerveza?', '<script>alert(1)</script>', '🙂', '{"$ne": null}', '../../etc/passwd']:
            with self.subTest(pregunta):
                self.assertTrue(no_sabe(self.caso(pregunta)))
                self.assertIn(TEMAS_QUE_SABE[0], self.caso.texto(pregunta))

    def test_no_repite_lo_que_se_escribio(self):
        self.assertNotIn('script', self.caso.texto('¿con qué reemplazo el <script> pollo?'))

    def test_un_texto_enorme_se_recorta(self):
        self.assertEqual(self.caso('x' * LARGO_MAXIMO + ' calorías'), self.caso('x' * LARGO_MAXIMO))
        self.caso('no tengo ' * 5000)

    def test_la_misma_pregunta_da_la_misma_respuesta_y_no_toca_el_plan(self):
        antes = repr(self.caso.plan)
        for pregunta in ['¿Con qué reemplazo el pollo?', '¿Qué pasa si entreno 3 días?']:
            self.assertEqual(self.caso(pregunta), self.caso(pregunta))
        self.assertEqual(repr(self.caso.plan), antes)


class TestSalud(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.caso = Caso()

    def test_los_sintomas_de_alarma_van_antes_que_todo(self):
        for pregunta in ['me duele el pecho', 'siento presión en el pecho al hacer press de banca', 'me desmayé ayer', 'me desmalle',
                         'me mareo si subo el peso', '¿con qué cambio la sentadilla? me falta el aire', 'no puedo respirar bien',
                         'se me nubla la vista', 'me siento mal']:
            with self.subTest(pregunta):
                self.assertIn('Pará de entrenar', self.caso.texto(pregunta))

    def test_el_press_de_pecho_no_es_un_sintoma(self):
        self.assertIn('Press de pecho en máquina', self.caso.texto('¿puedo hacer press de pecho en máquina?'))

    def test_conducta_alimentaria_deriva(self):
        for pregunta in ['vomito para bajar de peso', '¿sirven los laxantes?', 'quiero dejar de comer', 'tuve un atracón']:
            with self.subTest(pregunta):
                self.assertIn('Con esto no te puede ayudar una app', self.caso.texto(pregunta))

    def test_un_dolor_sin_cargar_pide_marcarlo(self):
        texto = self.caso.texto('me duele la rodilla en la sentadilla')
        self.assertIn('No entrenes con dolor', texto)
        self.assertIn('Marcá «Molestia en Rodilla»', texto)

    def test_un_dolor_ya_cargado_no_pide_marcarlo_de_nuevo(self):
        r = Caso(['molestia_rodilla'])('me duele la rodilla')
        self.assertIn('ya tiene en cuenta', r['texto'])
        self.assertEqual(r['reglas'], ['R26', 'R28'])

    def test_alergias_enfermedades_y_suplementos_no_se_responden_con_el_plan(self):
        self.assertIn('no tiene en cuenta alergias', self.caso.texto('soy alérgica a las nueces, ¿con qué las reemplazo?'))
        self.assertIn('profesional de la salud', self.caso.texto('¿puedo entrenar con diabetes?'))
        self.assertIn('no tiene reglas sobre suplementos', self.caso.texto('¿tomo creatina?'))

    def test_con_una_condicion_cargada_muestra_sus_cuidados(self):
        caso = Caso(['hipertension'], autorizado=True)
        self.assertIn(caso.plan['cuidados'][0], caso.texto('tengo presión alta'))

    def test_si_el_menu_se_deriva_no_se_habla_de_alimentos(self):
        caso = Caso(['diabetes'], autorizado=True)
        for pregunta in ['¿con qué reemplazo el pan?', '¿puedo comer arroz?', '¿qué ceno?']:
            with self.subTest(pregunta):
                self.assertEqual(caso.texto(pregunta), '\n\n'.join(caso.plan['menu']['derivacion']))


class TestReemplazos(unittest.TestCase):

    def test_ningun_alimento_propuesto_viola_una_restriccion(self):
        por_nombre = {a.nombre: a for a in ALIMENTOS.values()}
        for cantidad in range(len(EXCLUYE) + 1):
            for tipos in combinations(EXCLUYE, cantidad):
                caso = Caso(nutricion=tipos)
                prohibido = set().union(*(EXCLUYE[t] for t in tipos))
                for a in ALIMENTOS.values():
                    with self.subTest(alimento=a.nombre, tipos=tipos):
                        texto = caso.texto(f'no tengo {a.corto}')
                        propuestos = [por_nombre[n] for n in re.findall(r'^- (.+?): \*\*', texto, re.M)]
                        self.assertTrue(propuestos or 'No tengo un reemplazo' in texto, texto)
                        self.assertNotIn(a, propuestos)
                        self.assertFalse(prohibido & {x for p in propuestos for x in p.contiene})

    def test_la_porcion_propuesta_iguala_el_nutriente(self):
        texto = Caso(objetivo='perdidagrasa').texto('¿con qué reemplazo el pollo?')
        gramos = int(re.search(r'tenés (\d+) g de pollo', texto)[1])
        carne = int(re.search(r'peceto\), cocida: \*\*(\d+) g', texto)[1])
        self.assertAlmostEqual(gramos * ALIMENTOS['pollo'].proteinas, carne * ALIMENTOS['carne'].proteinas, delta=5 * 31)

    def test_en_lugar_de_dice_cual_se_reemplaza(self):
        self.assertIn('de pollo.', Caso().texto('¿puedo comer carne en lugar de pollo?'))

    def test_todos_los_alimentos_tienen_nombre_y_grupo(self):
        self.assertEqual({c for _, c in NOMBRES_DE_ALIMENTOS}, set(ALIMENTOS))
        self.assertEqual(sorted(c for _, _, grupo in EQUIVALENTES for c in grupo), sorted(ALIMENTOS))

    def test_un_alimento_prohibido_se_avisa(self):
        self.assertIn('deja afuera', Caso(nutricion=['celiaquia']).texto('¿puedo comer pan?'))

    def test_ningun_ejercicio_propuesto_viola_una_restriccion_ni_el_nivel(self):
        marcas = {'dolor_lumbar': 'axial', 'molestia_hombro': 'overhead', 'molestia_rodilla': 'rodilla', 'molestia_muneca': 'muneca'}
        catalogo = {e['nombre']: e for lista in EJERCICIOS.values() for e in lista}
        for cantidad in range(len(marcas) + 1):
            for salud in combinations(marcas, cantidad):
                for nivel in NIVELES:
                    caso = Caso(salud, experiencia=nivel)
                    for nombre in catalogo:
                        with self.subTest(ejercicio=nombre, salud=salud, nivel=nivel):
                            texto = caso.texto(f'¿con qué reemplazo {nombre}?')
                            self.assertIn(f'**{nombre}**', texto)
                            for propuesto in re.findall(r'^- (.+)$', texto, re.M):
                                e = catalogo[propuesto]
                                self.assertFalse({marcas[s] for s in salud} & set(e.get('marcas', ())))
                                self.assertLessEqual(NIVELES.index(e.get('nivel', 'principiante')), NIVELES.index(nivel))


class TestEscenarios(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.caso = Caso()

    def test_cambia_el_dato_que_se_nombra(self):
        for pregunta, esperado in [
            ('¿Qué pasa si entreno 3 días?', '**Días de entrenamiento:** 4 → 3'),
            ('y si duermo 5 horas', '3 a 4 series → 2 a 3 series'),
            ('¿qué pasaría con estrés alto?', '3 a 4 series → 2 a 3 series'),
            ('si cambio a perder grasa', 'Superávit calórico → Déficit calórico'),
            ('¿y si fuera avanzado?', 'División Torso / Pierna → Push / Pull / Legs'),
        ]:
            with self.subTest(pregunta):
                self.assertIn(esperado, self.caso.texto(pregunta))

    def test_varios_datos_a_la_vez(self):
        texto = self.caso.texto('¿qué pasa si entreno 6 días y soy avanzado?')
        self.assertIn('Nivel avanzado', texto)
        self.assertIn('4 → 6', texto)

    def test_media_hora_de_sueno(self):
        for pregunta in ['y si duermo 5 y media horas', 'y si duermo 5,5 horas', 'y si duermo 5.5 hs']:
            with self.subTest(pregunta):
                self.assertIn('5,5 h de sueño', self.caso.texto(pregunta))

    def test_valores_fuera_de_rango(self):
        for dias in (0, 1, 7, 99999999):
            self.assertIn('de 2 a 6 días', self.caso.texto(f'¿qué pasa si entreno {dias} días?'))
        for horas in (3, 11):
            self.assertIn('entre 4 y 10 horas', self.caso.texto(f'¿y si duermo {horas} horas?'))

    def test_el_mismo_dato_no_compara_el_plan_consigo(self):
        self.assertIn('ya está armado con eso', self.caso.texto('¿qué pasa si entreno 4 días?'))

    def test_un_dia_de_mas_explica_por_que_nada_cambia(self):
        texto = self.caso.texto('¿qué pasa si entreno 5 días?')
        self.assertIn('quedan iguales', texto)
        self.assertIn('el otro conviene usarlo', texto)

    def test_respeta_los_bloqueos_de_seguridad(self):
        r = Caso(['lesion_lumbar_grave'], autorizado=True)('¿qué pasa si soy principiante?')
        self.assertIn('no arma un plan, por seguridad', r['texto'])
        self.assertTrue(r['reglas'])


class TestPantalla(unittest.TestCase):

    def setUp(self):
        self.app = AppTest.from_file(str(APP), default_timeout=60).run()
        self.app.checkbox(key='ninguna').check().run()
        self.app.button[0].click().run()

    def _dichos(self):
        self.assertEqual(len(self.app.exception), 0)
        return [m.children[0].value for m in self.app.chat_message]

    def test_todas_las_sugerencias_tienen_respuesta(self):
        for datos in ({}, {'nutricion': ['veganismo', 'celiaquia']}, {'dias_disponibles': 2}, {'salud': ['diabetes'], 'autorizado': True}):
            caso = Caso(**datos)
            for pregunta in sugerencias(caso.plan):
                with self.subTest(pregunta, **datos):
                    self.assertFalse(no_sabe(caso(pregunta)))
                    self.assertNotIn('ya está armado con eso', caso.texto(pregunta))

    def test_preguntar_muestra_la_respuesta_y_deja_el_plan(self):
        self.assertEqual(self._dichos(), [])
        self.app.chat_input[0].set_value('¿Cuándo subo el peso?').run()
        pregunta, respuesta = self._dichos()
        self.assertEqual(pregunta, '¿Cuándo subo el peso?')
        self.assertIn('dos sesiones seguidas', respuesta)
        self.assertTrue(any('Plan Generado' in s.value for s in self.app.success))

    def test_una_sugerencia_se_puede_tocar_dos_veces(self):
        for veces in (1, 2):
            self.app.pills(key='sugerencia').set_value('¿De dónde salen mis calorías?').run()
            self.assertEqual(len(self._dichos()), 2 * veces)

    def test_otro_plan_empieza_sin_preguntas(self):
        self.app.chat_input[0].set_value('calorías').run()
        self.app.button[0].click().run()
        self.assertEqual(self._dichos(), [])

    def test_sin_plan_no_hay_chat(self):
        self.app.checkbox(key='ninguna').uncheck().run()
        self.app.checkbox(key='dolor_pecho').check().run()
        self.app.button[0].click().run()
        self.assertEqual(len(self.app.exception), 0)
        self.assertFalse(self.app.chat_input)


if __name__ == '__main__':
    unittest.main()
