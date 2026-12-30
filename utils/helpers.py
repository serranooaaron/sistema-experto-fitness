# utils/helpers.py
# Textos legibles para los valores internos que usa el motor (los muestran la app y el PDF).

OBJETIVOS = {
    'hipertrofia': 'Hipertrofia',
    'perdidagrasa': 'Pérdida de grasa',
    'fuerza': 'Fuerza',
    'mantenimiento': 'Mantenimiento',
}

RESTRICCIONES = {
    'dolor_lumbar': 'Dolor o lesión lumbar',
    'lesion_lumbar_grave': 'Lesión lumbar grave',
    'molestia_hombro': 'Molestia en hombro',
    'molestia_rodilla': 'Molestia en rodilla',
    'molestia_muneca': 'Molestia en muñeca',
    'dolor_pecho': 'Dolor de pecho',
    'desmayos': 'Desmayos o mareos',
    'supervision_medica': 'Actividad física solo con supervisión médica',
    'embarazo': 'Embarazo o posparto',
    'enfermedad_renal': 'Enfermedad renal',
    'trastorno_alimentario': 'Trastorno alimentario',
    'enfermedad_cardiaca': 'Enfermedad cardíaca',
    'hipertension': 'Presión alta',
    'diabetes': 'Diabetes',
    'otra_condicion': 'Otra enfermedad crónica o tratamiento',
    'celiaquia': 'Celiaquía (sin TACC)',
    'vegetarianismo': 'Vegetarianismo',
    'veganismo': 'Veganismo',
    'lactosa': 'Intolerancia a la lactosa',
}


# Cuestionario de salud previo al plan. Los temas siguen las preguntas generales del PAR-Q+.
# Textos cortos: en pantallas de 320 px Streamlit corta la etiqueta de una casilla con puntos suspensivos.
PREGUNTAS_SALUD = {
    'dolor_pecho': 'Dolor de pecho, en reposo o esfuerzo',
    'desmayos': 'Desmayos o mareos en el último año',
    'enfermedad_cardiaca': 'Enfermedad cardíaca',
    'hipertension': 'Presión alta',
    'diabetes': 'Diabetes',
    'enfermedad_renal': 'Enfermedad renal',
    'trastorno_alimentario': 'Trastorno alimentario (aun pasado)',
    'embarazo': 'Embarazo o posparto reciente',
    'otra_condicion': 'Otra enfermedad crónica',
    'supervision_medica': 'Solo puedo entrenar supervisado',
}


AVISO_MENU = ("Es un ejemplo para ver cómo se reparten tus calorías, no una dieta indicada por un profesional. No tiene en "
              "cuenta alergias: si tenés alguna alergia alimentaria, adaptalo antes con un nutricionista.")


def numero_es_ar(valor, decimales=0):
    """Formatea un número con coma decimal y punto de miles: 2271 → '2.271', 70.5 → '70,5'."""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(',', '_').replace('.', ',').replace('_', '.')
