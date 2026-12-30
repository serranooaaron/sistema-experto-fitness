# utils/pdf_generator.py
# Genera el plan en PDF con reportlab: perfil, pauta nutricional, plan de entrenamiento, rutina semanal,
# planilla para anotar los pesos, comparación con otro escenario y el razonamiento del motor paso a paso.
#
# Recibe el plan como datos simples (diccionarios y listas), no los hechos de experta,
# así el PDF se puede generar y probar sin correr el motor.

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    CondPageBreak,
    KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from .helpers import AVISO_MENU, OBJETIVOS, RESTRICCIONES, numero_es_ar

TINTA = colors.HexColor('#1f2933')
SECUNDARIO = colors.HexColor('#52606d')
ACENTO = colors.HexColor('#c2410c')
LINEA = colors.HexColor('#cbd2d9')
FONDO_ENCABEZADO = colors.HexColor('#f0f4f8')

AVISO = ("Plan orientativo generado por un sistema experto basado en reglas. No reemplaza la "
         "evaluación de un médico, kinesiólogo o nutricionista.")


def _estilos():
    base = getSampleStyleSheet()
    return {
        'titulo': ParagraphStyle('titulo', parent=base['Title'], fontSize=18, leading=22,
                                 textColor=TINTA, alignment=TA_LEFT, spaceAfter=2 * mm),
        'seccion': ParagraphStyle('seccion', parent=base['Heading2'], fontSize=13, leading=16,
                                  textColor=ACENTO, spaceBefore=5 * mm, spaceAfter=2 * mm),
        'subseccion': ParagraphStyle('subseccion', parent=base['Heading3'], fontSize=11, leading=14,
                                     textColor=TINTA, spaceBefore=3 * mm, spaceAfter=1 * mm),
        'texto': ParagraphStyle('texto', parent=base['BodyText'], fontSize=9.5, leading=12.5, textColor=TINTA),
        'nota': ParagraphStyle('nota', parent=base['BodyText'], fontSize=8.5, leading=11, textColor=SECUNDARIO),
        'celda': ParagraphStyle('celda', parent=base['BodyText'], fontSize=8.5, leading=10.5, textColor=TINTA),
        'celda_titulo': ParagraphStyle('celda_titulo', parent=base['BodyText'], fontSize=8.5, leading=10.5,
                                       textColor=TINTA, fontName='Helvetica-Bold'),
    }


def _p(texto, estilo):
    return Paragraph(escape(str(texto)), estilo)


def _paso(numero, paso, estilo):
    """Un paso del razonamiento: en qué se apoyó, qué concluyó y con qué regla."""
    apoyo, conclusion = ' + '.join(paso['apoyo']), ' · '.join(paso['conclusion'])
    return Paragraph(f"{numero}. {escape(apoyo)}. <b>Conclusión: {escape(conclusion)}</b> ({escape(paso['regla'])})",
                     estilo)


def _planilla(sesion, semanas, ancho, e):
    """Tabla con una celda vacía por ejercicio y semana, para completar a mano."""
    filas = [['Ejercicio', *(f'S{n}' for n in range(1, semanas + 1))]]
    filas += [[x['ejercicio'], *[''] * semanas] for x in sesion['ejercicios']]
    tabla = _tabla(filas, [ancho * 0.34] + [ancho * 0.66 / semanas] * semanas, e)
    tabla.setStyle(TableStyle([
        ('LINEAFTER', (0, 0), (-1, -1), 0.5, LINEA),
        ('TOPPADDING', (0, 1), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
    ]))
    return tabla


def _tabla(filas, anchos, e):
    """Tabla con encabezado; cada celda es un párrafo para que el texto largo haga salto de línea."""
    datos = [[_p(c, e['celda_titulo']) for c in filas[0]]]
    datos += [[_p(c, e['celda']) for c in fila] for fila in filas[1:]]
    tabla = Table(datos, colWidths=anchos, repeatRows=1)
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), FONDO_ENCABEZADO),
        ('LINEBELOW', (0, 0), (-1, -1), 0.5, LINEA),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    return tabla


def plan_desde_hechos(usuario, hechos, metabolismo, rutina, fecha):
    """Junta lo que necesita el PDF a partir de los datos cargados y los hechos que dejó el motor.

    usuario: dict con edad, sexo, peso, altura, actividad, experiencia, objetivo y dias.
    Lee los hechos por sus campos, igual que la app, sin depender de las clases de experta.
    """
    perfil = [
        ('Edad', f"{usuario['edad']} años"),
        ('Sexo biológico', usuario['sexo']),
        ('Peso', f"{numero_es_ar(usuario['peso'], 1)} kg"),
        ('Altura', f"{usuario['altura']} cm"),
        ('Actividad diaria', usuario['actividad'].capitalize()),
        ('Experiencia', usuario['experiencia'].capitalize()),
        ('Objetivo', OBJETIVOS.get(usuario['objetivo'], usuario['objetivo'])),
        ('Días disponibles', f"{usuario['dias']} por semana"),
    ]
    if 'sueno' in usuario:
        perfil.append(('Sueño', f"{numero_es_ar(usuario['sueno'], 1)} horas por noche"))
    if 'estres' in usuario:
        perfil.append(('Estrés', usuario['estres'].capitalize()))
    if usuario.get('autorizado'):
        perfil.append(('Autorización médica', 'Declarada por el usuario'))
    tipos = []
    for h in hechos:
        tipo = h.get('tipo')
        if tipo in RESTRICCIONES and tipo not in tipos and type(h).__name__.startswith('Restriccion'):
            tipos.append(tipo)
    if 'veganismo' in tipos and 'vegetarianismo' in tipos:
        tipos.remove('vegetarianismo')  # el motor lo deduce del veganismo (R30); el perfil muestra lo cargado
    esquema = next((h for h in hechos if 'esquema' in h), None)
    return {
        'perfil': perfil,
        'restricciones': [RESTRICCIONES[t] for t in tipos],
        'metabolismo': metabolismo,
        'pautas': [h['pauta'] for h in hechos if 'pauta' in h],
        'esquema': dict(esquema) if esquema else None,
        'exclusiones': [(h['ejercicio_excluido'], h['ejercicio_reemplazo']) for h in hechos if 'ejercicio_excluido' in h],
        'rutina': rutina,
        'cuidados': [h['texto'] for h in hechos if h.get('tema') == 'salud'],
        'recomendaciones': [h['texto'] for h in hechos
                            if type(h).__name__ == 'Recomendacion' and h.get('tema') != 'salud'],
        'traza': [(h['regla'], h['motivo']) for h in hechos if 'regla' in h and 'motivo' in h],
        'fecha': fecha,
    }


def generar_pdf(plan, otros=(), comparacion=None):
    """Devuelve el PDF del plan como bytes.

    otros: lista de (esquema, qué tendría que cambiar para recibirlo).
    comparacion: dict con columnas (nombre de cada plan), y cambian, iguales y detalles
        de engine/comparacion.py.

    plan: dict con
        perfil:       lista de (dato, valor) del usuario
        restricciones: lista de textos (puede estar vacía)
        metabolismo:  resultado de calcular_metabolismo
        pautas:       lista de pautas nutricionales
        esquema:      dict con esquema, series_por_grupo, repeticiones y descanso, o None
        exclusiones:  lista de (excluido, reemplazo)
        rutina:       resultado de armar_rutina, o None
        cuidados:     lista de textos por condiciones de salud (opcional)
        recomendaciones: lista de textos de descanso (opcional)
        progresion:   resultado de armar_progresion (opcional)
        menu:         resultado de armar_menu, con el resumen de cada opción (opcional)
        traza:        lista de (regla, motivo)
        explicacion:  cadenas de reglas de cada conclusión (opcional)
        fecha:        texto con la fecha de generación
    """
    e = _estilos()
    salida = BytesIO()
    doc = SimpleDocTemplate(
        salida, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
        title='Plan de entrenamiento y nutrición', author='Asistente Experto en Entrenamiento y Nutrición',
        invariant=1,  # mismo plan, mismo archivo: sin marcas de tiempo internas ni ids al azar
    )
    ancho = doc.width
    h = []

    h.append(_p('Plan de entrenamiento y nutrición', e['titulo']))
    h.append(_p(f"Generado el {plan['fecha']} · {AVISO}", e['nota']))

    # Perfil
    h.append(_p('Perfil', e['seccion']))
    filas = [list(par) for par in plan['perfil']]
    filas.append(['Restricciones', ', '.join(plan['restricciones']) or 'Ninguna'])
    perfil = Table([[_p(a, e['celda_titulo']), _p(b, e['celda'])] for a, b in filas],
                   colWidths=[ancho * 0.3, ancho * 0.7])
    perfil.setStyle(TableStyle([('LINEBELOW', (0, 0), (-1, -1), 0.5, LINEA),
                                ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
    h.append(perfil)

    # Cuidados de salud: van primero porque condicionan todo lo demás
    if plan.get('cuidados'):
        h.append(_p('Cuidados para tu salud', e['seccion']))
        for texto in plan['cuidados']:
            h.append(_p(f"• {texto}", e['texto']))
            h.append(Spacer(1, 1.5 * mm))

    # Nutrición
    m = plan['metabolismo']
    h.append(_p('Pauta nutricional', e['seccion']))
    h.append(_tabla([
        ['Calorías objetivo', 'Proteínas', 'Carbohidratos', 'Grasas'],
        [f"{numero_es_ar(m['calorias_target'])} kcal", f"{numero_es_ar(m['proteinas_g'])} g",
         f"{numero_es_ar(m['carbos_g'])} g", f"{numero_es_ar(m['grasas_g'])} g"],
    ], [ancho / 4] * 4, e))
    h.append(Spacer(1, 1.5 * mm))
    h.append(_p(f"Metabolismo basal: {numero_es_ar(m['tmb'])} kcal · Gasto diario estimado: "
                f"{numero_es_ar(m['tdee'])} kcal", e['nota']))
    for nota in m.get('notas', []):
        h.append(_p(nota, e['nota']))
    for pauta in plan['pautas']:
        h.append(Spacer(1, 1.5 * mm))
        h.append(_p(f"• {pauta}", e['texto']))

    # Menú de ejemplo
    menu = plan.get('menu')
    if menu:
        h.append(_p('Menú de ejemplo', e['seccion']))
        for texto in menu['derivacion']:
            h.append(_p(f"• {texto}", e['texto']))
        if menu['opciones']:
            h.append(_p(menu['enfoque'], e['texto']))
            h.append(_p(AVISO_MENU, e['nota']))
            for nota in menu['notas']:
                h.append(_p(f"• {nota}", e['texto']))
        for opcion in menu['opciones']:
            filas = [['Comida', 'Ingredientes', 'Aporta']]
            for comida in opcion['comidas']:
                filas.append([f"{comida['nombre']}: {comida['plato']}",
                              '; '.join(f"{alimento}, {porcion}" for alimento, porcion in comida['alimentos'])
                              + f". {comida['preparacion']}",
                              f"{numero_es_ar(comida['calorias'])} kcal, {comida['proteinas']} g de proteínas"])
            h.append(CondPageBreak(45 * mm))  # la tabla se puede partir entre comidas, pero el título no queda solo
            h.append(_p(opcion['titulo'], e['subseccion']))
            h.extend(_p(f"• {nota}", e['texto']) for nota in opcion['notas'])
            h.append(_tabla(filas, [ancho * 0.27, ancho * 0.56, ancho * 0.17], e))
            h.append(Spacer(1, 1.5 * mm))
            h.append(_p(opcion['resumen'], e['nota']))

    # Entrenamiento
    h.append(_p('Plan de entrenamiento', e['seccion']))
    esquema = plan['esquema']
    if esquema:
        h.append(_p(f"Esquema: {esquema['esquema']} · {esquema['series_por_grupo']} de "
                    f"{esquema['repeticiones']} · descanso de {esquema['descanso']}", e['texto']))
    else:
        h.append(_p('El motor no generó un esquema de entrenamiento para este perfil.', e['texto']))
    for excluido, reemplazo in plan['exclusiones']:
        h.append(_p(f"Evitar: {excluido}. En su lugar: {reemplazo}.", e['nota']))

    rutina = plan['rutina']
    if rutina:
        for nota in rutina['notas']:
            h.append(Spacer(1, 1.5 * mm))
            h.append(_p(nota, e['nota']))
        for sesion in rutina['sesiones']:
            primero = sesion['ejercicios'][0]
            filas = [['#', 'Ejercicio', 'Repeticiones', 'Adaptación']]
            filas += [[i, x['ejercicio'], x['repeticiones'], x['nota']]
                      for i, x in enumerate(sesion['ejercicios'], start=1)]
            h.append(KeepTogether([
                _p(f"{sesion['titulo']} — {primero['series']} por ejercicio, descanso de {primero['descanso']}",
                   e['subseccion']),
                _tabla(filas, [ancho * 0.06, ancho * 0.36, ancho * 0.22, ancho * 0.36], e),
            ]))

    # Progresión
    progresion = plan.get('progresion')
    if progresion:
        filas = [['Semana', 'Series', 'Repeticiones', 'En reserva']]
        filas += [[s['semana'], s['series'], s['repeticiones'], s['reserva']] for s in progresion['semanas']]
        h.append(KeepTogether([
            _p('Progresión del ciclo', e['seccion']),
            _p('Qué buscar cada semana en los ejercicios con peso. «En reserva» son las repeticiones que todavía '
               'podrías hacer al terminar la serie.', e['nota']),
            Spacer(1, 1.5 * mm),
            _tabla(filas, [ancho / 4] * 4, e),
        ]))
        for i, paso in enumerate(progresion['pasos'], start=1):
            h.append(Spacer(1, 1.5 * mm))
            h.append(_p(f"{i}. {paso}", e['texto']))

    # Descanso
    if plan.get('recomendaciones'):
        h.append(_p('Descanso y recuperación', e['seccion']))
        for texto in plan['recomendaciones']:
            h.append(_p(f"• {texto}", e['texto']))
            h.append(Spacer(1, 1.5 * mm))

    # Planilla para completar a mano
    if progresion and rutina:
        h.append(CondPageBreak(75 * mm))
        h.append(_p('Planilla de seguimiento', e['seccion']))
        h.append(_p('Anotá en cada semana (S1, S2…) el peso que usaste, o las repeticiones si el ejercicio va sin peso. '
                    'La última semana es la de descarga.', e['nota']))
        for sesion in rutina['sesiones']:
            h.append(KeepTogether([
                _p(sesion['titulo'], e['subseccion']),
                _planilla(sesion, len(progresion['semanas']), ancho, e),
            ]))

    # Comparación con otro escenario
    if comparacion:
        h.append(CondPageBreak(45 * mm))
        h.append(_p('Comparación con otro escenario', e['seccion']))
        if comparacion['cambian']:
            h.append(_p('Qué cambiaría si modificás un solo dato. El resto del documento sigue siendo tu plan.', e['nota']))
            h.append(Spacer(1, 1.5 * mm))
            h.append(_tabla([['Dato', *comparacion['columnas']], *comparacion['cambian']], [ancho / 3] * 3, e))
            if comparacion['iguales']:
                h.append(Spacer(1, 1.5 * mm))
                h.append(_p(f"Queda igual: {', '.join(comparacion['iguales']).lower()}.", e['nota']))
        else:
            h.append(_p(f"{' · '.join(comparacion['columnas'])}. Con ese cambio, el entrenamiento y las calorías "
                        "quedan iguales.", e['texto']))
        for titulo, textos in comparacion['detalles']:
            h.append(CondPageBreak(20 * mm))
            h.append(_p(titulo, e['subseccion']))
            for texto in textos:
                h.append(_p(f"• {texto}", e['texto']))

    # Razonamiento
    if plan.get('explicacion'):
        h.append(CondPageBreak(45 * mm))
        h.append(_p('Cómo razonó el sistema', e['seccion']))
        h.append(_p('Cada paso muestra en qué se apoyó el motor, qué concluyó y con qué regla. Una conclusión puede ser '
                    'el punto de partida del paso siguiente.', e['nota']))
        for grupo in plan['explicacion']:
            h.append(CondPageBreak(25 * mm))
            h.append(_p(grupo['titulo'], e['subseccion']))
            for i, paso in enumerate(grupo['pasos'], start=1):
                h.append(KeepTogether([_paso(i, paso, e['texto']), _p(paso['motivo'], e['nota'])]))

    if otros:
        h.append(CondPageBreak(45 * mm))
        h.append(_p('Por qué no otro esquema', e['seccion']))
        h.append(_p('Con el resto de tus datos igual, esto es lo mínimo que tendría que cambiar para recibir cada uno. '
                    'No es una meta: muestra qué mira el motor para decidir.', e['nota']))
        for esquema, texto in otros:
            h.append(Paragraph(f"• <b>{escape(esquema)}:</b> {escape(texto)}", e['texto']))

    # Traza
    h.append(CondPageBreak(45 * mm))  # que el título no quede solo al pie de la página
    h.append(_p('Traza de inferencia', e['seccion']))
    h.append(_p('Todas las reglas que se dispararon, en orden.', e['nota']))
    h.append(Spacer(1, 1.5 * mm))
    h.append(_tabla([['Regla', 'Motivo']] + [list(t) for t in plan['traza']],
                    [ancho * 0.12, ancho * 0.88], e))

    def pie(canvas, documento):
        canvas.saveState()
        canvas.setFont('Helvetica', 7.5)
        canvas.setFillColor(SECUNDARIO)
        canvas.drawString(18 * mm, 10 * mm, 'Asistente Experto en Entrenamiento y Nutrición')
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f'Página {documento.page}')
        canvas.restoreState()

    doc.build(h, onFirstPage=pie, onLaterPages=pie)
    return salida.getvalue()
