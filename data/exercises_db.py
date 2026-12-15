# data/exercises_db.py
# Catálogo de ejercicios agrupados por patrón de movimiento.
#
# En cada patrón los ejercicios van en orden de preferencia: la rutina toma el primero
# permitido y, en los días que repiten patrón, el siguiente para dar variedad.
#
# Cada ejercicio puede llevar marcas biomecánicas; una restricción que infiere el motor
# excluye todos los ejercicios con su marca:
#   axial:    carga compresiva sobre la columna (barra sobre la espalda o tirones desde el
#             piso con la espalda inclinada). Restricción lumbar: R05 → R17.
#   overhead: empuje o tracción con el brazo por encima o detrás de la cabeza y el hombro
#             en rotación externa forzada. Restricción de hombro: R06 → R18.
#             El press con mancuernas en agarre neutro no lleva la marca: es el reemplazo
#             que indica R18, porque el agarre neutro reduce la rotación del hombro.
#   rodilla:  flexión profunda de rodilla con carga o zancadas. Restricción de rodilla:
#             R26 → R28. Quedan la prensa y la sentadilla al cajón, con el rango controlado.
#   muneca:   barra recta o apoyo de manos que llevan la muñeca a extensión bajo carga.
#             Restricción de muñeca: R27 → R29. Quedan mancuernas en agarre neutro y máquinas.
# nivel: experiencia mínima para los ejercicios más técnicos (si falta, cualquiera).

MARCAS = ('axial', 'overhead', 'rodilla', 'muneca')

EJERCICIOS = {
    'sentadilla': [
        {'nombre': 'Sentadilla libre con barra', 'marcas': ('axial', 'rodilla')},
        {'nombre': 'Prensa 45°'},
        {'nombre': 'Sentadilla goblet con mancuerna', 'marcas': ('rodilla',)},
        {'nombre': 'Sentadilla hack en máquina', 'marcas': ('rodilla',)},
        {'nombre': 'Sentadilla al cajón con mancuerna'},
    ],
    'bisagra': [
        {'nombre': 'Peso muerto convencional', 'marcas': ('axial',), 'nivel': 'intermedio'},
        {'nombre': 'Peso muerto rumano con barra', 'marcas': ('axial',)},
        {'nombre': 'Hip thrust'},
        {'nombre': 'Puente de glúteos con mancuerna'},
    ],
    'unilateral': [
        {'nombre': 'Sentadilla búlgara con mancuernas', 'marcas': ('rodilla',)},
        {'nombre': 'Estocadas caminando con mancuernas', 'marcas': ('rodilla',)},
        {'nombre': 'Subida a cajón bajo con mancuernas'},
    ],
    'isquios': [
        {'nombre': 'Curl femoral acostado'},
        {'nombre': 'Curl femoral sentado'},
    ],
    'gemelos': [
        {'nombre': 'Elevación de talones en máquina'},
        {'nombre': 'Elevación de talones sentado'},
    ],
    'empuje_horizontal': [
        {'nombre': 'Press de banca con barra', 'marcas': ('muneca',)},
        {'nombre': 'Press inclinado con mancuernas'},
        {'nombre': 'Press de pecho en máquina'},
        {'nombre': 'Flexiones de brazos', 'marcas': ('muneca',)},
    ],
    'empuje_vertical': [
        {'nombre': 'Press militar con barra', 'marcas': ('axial', 'overhead', 'muneca'), 'nivel': 'intermedio'},
        {'nombre': 'Press de hombro con mancuernas sentado', 'marcas': ('overhead',)},
        {'nombre': 'Press de hombro neutro con mancuernas'},
    ],
    'traccion_vertical': [
        {'nombre': 'Dominadas', 'marcas': ('overhead',), 'nivel': 'intermedio'},
        {'nombre': 'Jalón al pecho'},
        {'nombre': 'Jalón con agarre neutro'},
    ],
    'traccion_horizontal': [
        {'nombre': 'Remo con barra inclinado', 'marcas': ('axial',), 'nivel': 'intermedio'},
        {'nombre': 'Remo con pecho apoyado'},
        {'nombre': 'Remo sentado en polea'},
        {'nombre': 'Remo con mancuerna a una mano'},
    ],
    'hombro_aislado': [
        {'nombre': 'Elevaciones laterales con mancuernas'},
        {'nombre': 'Elevaciones laterales en polea'},
    ],
    'deltoides_posterior': [
        {'nombre': 'Face pull en polea'},
        {'nombre': 'Pájaros con mancuernas'},
    ],
    'biceps': [
        {'nombre': 'Curl de bíceps con barra', 'marcas': ('muneca',)},
        {'nombre': 'Curl martillo con mancuernas'},
        {'nombre': 'Curl en banco inclinado'},
    ],
    'triceps': [
        {'nombre': 'Extensión de tríceps en polea'},
        {'nombre': 'Fondos en banco', 'marcas': ('muneca',)},
        {'nombre': 'Press francés con barra Z', 'marcas': ('muneca',), 'nivel': 'intermedio'},
    ],
    'core': [
        {'nombre': 'Plancha frontal'},
        {'nombre': 'Dead bug'},
        {'nombre': 'Pallof press en polea'},
    ],
}

# Sesiones tipo: patrones de cada día, en el orden en que se entrenan. Un patrón como
# ('bisagra', 1) pide la variante siguiente, para que dos sesiones distintas no repitan ejercicio.
SESIONES = {
    'Fullbody A': ['sentadilla', 'empuje_horizontal', 'traccion_vertical', 'bisagra', 'core'],
    'Fullbody B': ['unilateral', 'empuje_vertical', 'traccion_horizontal', ('bisagra', 1), ('core', 1)],
    'Torso': ['empuje_horizontal', 'traccion_horizontal', 'empuje_vertical', 'traccion_vertical', 'biceps', 'triceps'],
    'Pierna': ['sentadilla', 'bisagra', 'unilateral', 'isquios', 'gemelos', 'core'],
    'Push': ['empuje_horizontal', 'empuje_vertical', 'empuje_horizontal', 'hombro_aislado', 'triceps'],
    'Pull': ['traccion_vertical', 'traccion_horizontal', 'deltoides_posterior', 'biceps', 'biceps'],
    'Legs': ['sentadilla', 'bisagra', 'unilateral', 'isquios', 'gemelos'],
}

# Rotación de sesiones por esquema y tope de días de entrenamiento.
ROTACIONES = {
    'Fullbody': (['Fullbody A', 'Fullbody B'], 3),
    'Torso/Pierna': (['Torso', 'Pierna'], 4),
    'Push/Pull/Legs': (['Push', 'Pull', 'Legs'], 6),
}
