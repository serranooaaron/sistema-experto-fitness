# engine/progresion.py
# Arma el ciclo de varias semanas a partir de la prescripción (series y repeticiones) y del
# hecho Progresion que dejó el motor (cuántas semanas dura y a qué ritmo se avanza).
#
# Fuentes:
# - Cuándo y cuánto subir el peso (2 a 10 %, al superar por 1 o 2 repeticiones el objetivo en dos sesiones
#   seguidas): ACSM, "Progression models in resistance training for healthy adults", 2009.
# - Descarga cada 4 a 6 semanas, de unos 7 días, con menos series y más lejos del fallo: Bell y otros,
#   "Integrating Deloading into Strength and Physique Sports Training Programmes", 2023.
# - No hace falta llegar al fallo: ACSM, posición sobre entrenamiento de fuerza, 2026.
# Son criterio de este proyecto, dentro de esos rangos: las semanas según el perfil, el reparto de
# las repeticiones, cuántas dejar en reserva y bajar a la mitad las series en la descarga.

import re

# Cuánto subir el peso según el ritmo
AUMENTOS = {
    'cuidado': "entre 2 y 5 %",
    'gradual': "entre 2 y 5 %, y hasta 10 % en piernas",
    'normal': "entre 2 y 5 %, y hasta 10 % en piernas y espalda",
}


def armar_progresion(prescripcion, progresion):
    """Ciclo de entrenamiento semana por semana.

    prescripcion: hecho o dict con series_min, series_max y repeticiones ("8 a 12 reps")
    progresion:   hecho o dict con semanas (incluye la de descarga) y ritmo
    Devuelve un dict con
        semanas: lista de {'semana', 'series', 'repeticiones', 'reserva', 'descarga'}
        pasos:   cómo usar la tabla, en orden
    """
    minimo, maximo = (int(n) for n in re.findall(r'\d+', prescripcion['repeticiones'])[:2])
    carga = progresion['semanas'] - 1
    cuidado = progresion['ritmo'] == 'cuidado'

    semanas = []
    for i in range(carga):
        avance = i / (carga - 1)
        segunda_mitad = avance > 0.5
        semanas.append({
            'semana': str(i + 1),
            'series': str(prescripcion['series_max'] if segunda_mitad else prescripcion['series_min']),
            'repeticiones': str(minimo + int((maximo - minimo) * avance)),
            'reserva': '2' if segunda_mitad and not cuidado else '3',
            'descarga': False,
        })
    semanas.append({
        'semana': f"{carga + 1} (descarga)",
        'series': str((prescripcion['series_min'] + 1) // 2),
        'repeticiones': str(minimo),
        'reserva': '4 o más',
        'descarga': True,
    })

    return {
        'semanas': semanas,
        'pasos': [
            f"Para empezar, elegí un peso con el que llegues a {minimo} repeticiones y sientas que podrías hacer 3 más.",
            "Subí el peso cuando en dos sesiones seguidas hagas 1 o 2 repeticiones más que las de la semana en todas las series: "
            f"{AUMENTOS[progresion['ritmo']]}. En músculos chicos, como brazos y hombros, lo menos posible.",
            "Con el peso nuevo, seguí con las repeticiones que marca la semana.",
            "Si no llegás a lo de la semana, repetila. Si un ejercicio te da dolor, no subas el peso: cambialo o consultá.",
            "En la descarga usá el mismo peso o uno menor. Después empezá otro ciclo desde la semana 1: con un poco más de peso "
            "si completaste la semana anterior a la descarga, o con el mismo si no.",
        ],
    }
