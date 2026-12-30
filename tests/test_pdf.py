"""Pruebas del plan exportado a PDF."""

import base64
import re
import unittest
import zlib

from engine.calculations import calcular_metabolismo, objetivo_calorico
from engine.comparacion import comparar, detalles
from engine.plan import armar_plan
from engine.routine import rutina_desde_hechos
from tests.test_motor import PERFIL_BASE, inferir
from utils.helpers import numero_es_ar
from utils.pdf_generator import generar_pdf, plan_desde_hechos

FECHA = '15/12/2026'


def plan_para(salud=(), nutricion=(), **cambios):
    datos = {**PERFIL_BASE, **cambios}
    hechos = inferir(salud, nutricion, **cambios)
    usuario = {**datos, 'dias': datos['dias_disponibles']}
    metabolismo = calcular_metabolismo(datos['edad'], datos['peso'], datos['altura'], datos['sexo'],
                                       datos['actividad'], objetivo_calorico(datos['objetivo'], hechos))
    rutina = rutina_desde_hechos(hechos, datos['dias_disponibles'], datos['experiencia'])
    return plan_desde_hechos(usuario, hechos, metabolismo, rutina, FECHA)


def texto_del_pdf(contenido):
    """Junta el texto de todas las páginas: decodifica cada bloque y toma lo que va entre paréntesis.

    reportlab guarda los bloques en ASCII85 (terminan en ~>) y comprimidos con Flate.
    """
    texto = []
    for bloque in re.findall(rb'(?<!end)stream\r?\n(.*?)endstream', contenido, re.S):
        datos = bloque.strip()
        if datos.endswith(b'~>'):
            datos = base64.a85decode(datos[:-2])
        try:
            datos = zlib.decompress(datos)
        except zlib.error:
            pass
        for literal in re.findall(rb'\(((?:[^()\\]|\\.)*)\)\s*Tj', datos):
            literal = re.sub(rb'\\([()\\])', rb'\1', literal)
            literal = re.sub(rb'\\(\d{3})', lambda m: bytes([int(m.group(1), 8)]), literal)
            texto.append(literal.decode('cp1252'))
    return ' '.join(texto)


def paginas(contenido):
    return len(re.findall(rb'/Type /Page\b', contenido))


class TestDatosDelPlan(unittest.TestCase):

    def test_toma_restricciones_pautas_rutina_y_traza_del_motor(self):
        plan = plan_para(salud=['dolor_lumbar'], nutricion=['celiaquia'], objetivo='perdidagrasa')
        self.assertIn('Dolor o lesión lumbar', plan['restricciones'])
        self.assertIn('Celiaquía (sin TACC)', plan['restricciones'])
        self.assertTrue(plan['pautas'])
        self.assertIsNotNone(plan['rutina'])
        self.assertIn('R17', [regla for regla, _ in plan['traza']])
        self.assertIn(('Objetivo', 'Pérdida de grasa'), plan['perfil'])

    def test_el_vegetarianismo_deducido_del_veganismo_no_se_lista_en_el_perfil(self):
        plan = plan_para(nutricion=['veganismo'])
        self.assertEqual(plan['restricciones'], ['Veganismo'])

    def test_sin_restricciones_la_lista_queda_vacia(self):
        self.assertEqual(plan_para()['restricciones'], [])

    def test_formato_argentino_de_numeros(self):
        self.assertEqual(numero_es_ar(2271), '2.271')
        self.assertEqual(numero_es_ar(70.5, 1), '70,5')
        self.assertEqual(numero_es_ar(1234567.25, 2), '1.234.567,25')


class TestPdf(unittest.TestCase):

    def test_genera_un_pdf_valido(self):
        contenido = generar_pdf(plan_para())
        self.assertTrue(contenido.startswith(b'%PDF-'))
        self.assertIn(b'%%EOF', contenido[-32:])
        self.assertGreaterEqual(paginas(contenido), 1)

    def test_incluye_cada_seccion_y_los_datos_del_plan(self):
        plan = plan_para(salud=['molestia_hombro'], nutricion=['vegetarianismo'], experiencia='intermedio')
        texto = texto_del_pdf(generar_pdf(plan))
        for parte in ['Plan de entrenamiento y nutrición', 'Perfil', 'Pauta nutricional', 'Traza de inferencia',
                      'Vegetarianismo', 'Molestia en hombro', 'Día 1 · Torso', 'R18',
                      f"{numero_es_ar(plan['metabolismo']['calorias_target'])} kcal"]:
            self.assertIn(parte, texto)
        for sesion in plan['rutina']['sesiones']:
            for ejercicio in sesion['ejercicios']:
                self.assertIn(ejercicio['ejercicio'], texto)

    def test_anota_los_reemplazos_por_lesion(self):
        texto = texto_del_pdf(generar_pdf(plan_para(salud=['dolor_lumbar'], experiencia='avanzado',
                                                    dias_disponibles=6)))
        self.assertIn('Reemplaza a Sentadilla libre con barra por', texto)

    def test_escapa_textos_con_caracteres_especiales(self):
        plan = plan_para()
        plan['pautas'] = ['Comer <b>más</b> & mejor (sin ultraprocesados)']
        texto = texto_del_pdf(generar_pdf(plan))
        # reportlab parte el texto en tramos: se compara sin espacios
        self.assertIn('Comer<b>más</b>&mejor(sinultraprocesados)', texto.replace(' ', ''))

    def test_plan_sin_esquema_igual_genera_el_pdf(self):
        plan = plan_para()
        plan['esquema'] = None
        plan['rutina'] = None
        texto = texto_del_pdf(generar_pdf(plan))
        self.assertIn('no generó un esquema', texto)

    def test_incluye_sueno_estres_y_recomendaciones_de_descanso(self):
        plan = plan_para(experiencia='intermedio', sueno=5.5, estres='alto')
        self.assertIn(('Sueño', '5,5 horas por noche'), plan['perfil'])
        self.assertEqual(len(plan['recomendaciones']), 2)
        texto = texto_del_pdf(generar_pdf(plan))
        self.assertIn('Descanso y recuperación', texto)
        self.assertIn('R34', texto)
        self.assertIn('2 a 3 series', texto)

    def test_incluye_los_cuidados_y_la_autorizacion_por_una_condicion_de_salud(self):
        plan = plan_para(salud=['hipertension'], experiencia='intermedio', sueno=6.5, estres='bajo', autorizado=True)
        self.assertEqual(plan['restricciones'], ['Presión alta'])
        self.assertEqual((len(plan['cuidados']), len(plan['recomendaciones'])), (1, 1))
        texto = texto_del_pdf(generar_pdf(plan))
        for esperado in ['Cuidados para tu salud', 'Autorización médica', 'sin contener la respiración', '10 a 15 reps']:
            self.assertIn(esperado, texto)

    def test_sin_condiciones_no_aparece_la_seccion_de_cuidados(self):
        self.assertNotIn('Cuidados para tu salud', texto_del_pdf(generar_pdf(plan_para())))

    def test_mismo_plan_mismo_archivo(self):
        plan = plan_para(salud=['molestia_rodilla'])
        self.assertEqual(generar_pdf(plan), generar_pdf(plan))

    def test_seis_dias_de_rutina_ocupan_varias_paginas_sin_perder_ninguno(self):
        plan = plan_para(experiencia='avanzado', dias_disponibles=6,
                         salud=['dolor_lumbar', 'molestia_hombro', 'molestia_rodilla', 'molestia_muneca'],
                         nutricion=['celiaquia', 'veganismo', 'lactosa'])
        contenido = generar_pdf(plan)
        texto = texto_del_pdf(contenido)
        self.assertGreater(paginas(contenido), 1)
        for dia in range(1, 7):
            self.assertIn(f'Día {dia} · ', texto)
        self.assertIn(f'Página {paginas(contenido)}', texto)


class TestSeccionesDelPlanCompleto(unittest.TestCase):

    def setUp(self):
        self.perfil = {**PERFIL_BASE, 'experiencia': 'intermedio', 'dias_disponibles': 4, 'objetivo': 'hipertrofia'}
        self.plan = armar_plan(self.perfil, salud=['dolor_lumbar'], fecha=FECHA)

    def comparacion(self, **cambios):
        diferencias = comparar(self.plan, armar_plan({**self.perfil, **cambios}, salud=['dolor_lumbar']))
        return {**diferencias, 'columnas': ['Tu plan: Hipertrofia', 'Con: otro'], 'detalles': detalles(diferencias)}

    def sin_espacios(self, *args):
        return texto_del_pdf(generar_pdf(*args)).replace(' ', '')

    def test_muestra_cada_paso_del_razonamiento(self):
        texto = self.sin_espacios(self.plan)
        self.assertIn('Cómorazonóelsistema', texto)
        for grupo in self.plan['explicacion']:
            self.assertIn(grupo['titulo'].replace(' ', ''), texto)
            for paso in grupo['pasos']:
                for parte in [*paso['apoyo'], *paso['conclusion'], paso['motivo'], f"({paso['regla']})"]:
                    self.assertIn(parte.replace(' ', ''), texto)

    def test_la_planilla_tiene_una_columna_por_semana_y_todos_los_dias(self):
        texto = texto_del_pdf(generar_pdf(self.plan))
        planilla = texto[texto.index('Planilla de seguimiento'):texto.index('Cómo razonó')]
        semanas = len(self.plan['progresion']['semanas'])
        self.assertIn(f' S{semanas} ', planilla)
        self.assertNotIn(f' S{semanas + 1} ', planilla)
        for sesion in self.plan['rutina']['sesiones']:
            self.assertIn(sesion['titulo'], planilla)

    def test_la_comparacion_aparece_solo_si_se_pide(self):
        self.assertNotIn('Comparaciónconotroescenario', self.sin_espacios(self.plan))
        comparacion = self.comparacion(objetivo='perdidagrasa')
        texto = self.sin_espacios(self.plan, (), comparacion)
        self.assertIn('Comparaciónconotroescenario', texto)
        self.assertTrue(comparacion['cambian'] and comparacion['detalles'])
        for fila in comparacion['cambian']:
            for valor in fila:
                self.assertIn(valor.replace(' ', ''), texto)
        for titulo, textos in comparacion['detalles']:
            for parte in [titulo, *textos]:
                self.assertIn(parte.replace(' ', ''), texto)

    def test_una_comparacion_sin_cambios_lo_dice(self):
        comparacion = {**self.comparacion(), 'cambian': []}
        self.assertIn('quedaniguales', self.sin_espacios(self.plan, (), comparacion))

    def test_incluye_por_que_no_otro_esquema(self):
        self.assertNotIn('Porquénootroesquema', self.sin_espacios(self.plan))
        texto = self.sin_espacios(self.plan, [('Push / Pull / Legs', 'nivel avanzado.')])
        self.assertIn('Porquénootroesquema', texto)
        self.assertIn('Push/Pull/Legs:nivelavanzado.', texto)

    def test_los_textos_nuevos_se_pueden_escribir_con_la_letra_del_pdf(self):
        # Helvetica no tiene todos los símbolos (por ejemplo, la flecha que usa la app)
        for objetivo in ('perdidagrasa', 'hipertrofia', 'fuerza', 'mantenimiento'):
            plan = armar_plan({**self.perfil, 'objetivo': objetivo, 'sueno': 5, 'estres': 'alto'},
                              salud=['molestia_hombro', 'hipertension'], nutricion=['veganismo'], autorizado=True)
            for grupo in plan['explicacion']:
                for paso in grupo['pasos']:
                    ' '.join([*paso['apoyo'], *paso['conclusion'], paso['motivo']]).encode('cp1252')


if __name__ == '__main__':
    unittest.main()
