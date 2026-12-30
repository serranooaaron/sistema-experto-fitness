"""Pruebas del plan exportado a PDF."""

import base64
import re
import unittest
import zlib

from engine.calculations import calcular_metabolismo, objetivo_calorico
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


if __name__ == '__main__':
    unittest.main()
