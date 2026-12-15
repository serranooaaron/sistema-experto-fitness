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
    'celiaquia': 'Celiaquía (sin TACC)',
    'vegetarianismo': 'Vegetarianismo',
    'veganismo': 'Veganismo',
    'lactosa': 'Intolerancia a la lactosa',
}


def numero_es_ar(valor, decimales=0):
    """Formatea un número con coma decimal y punto de miles: 2271 → '2.271', 70.5 → '70,5'."""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(',', '_').replace('.', ',').replace('_', '.')
