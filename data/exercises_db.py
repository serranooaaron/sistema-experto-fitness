# data/exercises_db.py
# Catálogo de ejercicios agrupados por patrón de movimiento.
#
# En cada patrón los ejercicios van en orden de preferencia: la rutina toma el primero
# permitido y, en los días que repiten patrón, el siguiente para dar variedad.
#
# Marcas biomecánicas (las usan las restricciones que infiere el motor):
#   axial:    carga compresiva sobre la columna (barra sobre la espalda o tirones desde el
#             piso con la espalda inclinada). Se excluye con restricción axial (R05 → R17).
#   overhead: empuje o tracción con el brazo por encima o detrás de la cabeza y el hombro
#             en rotación externa forzada. Se excluye con restricción overhead (R06 → R18).
#             El press con mancuernas en agarre neutro no lleva la marca: es el reemplazo
#             que indica R18, porque el agarre neutro reduce la rotación del hombro.
#   nivel:    experiencia mínima para los ejercicios más técnicos (si falta, cualquiera).

EJERCICIOS = {
    'sentadilla': [
        {'nombre': 'Sentadilla libre con barra', 'axial': True, 'overhead': False},
        {'nombre': 'Prensa 45°', 'axial': False, 'overhead': False},
        {'nombre': 'Sentadilla goblet con mancuerna', 'axial': False, 'overhead': False},
        {'nombre': 'Sentadilla hack en máquina', 'axial': False, 'overhead': False},
    ],
    'bisagra': [
        {'nombre': 'Peso muerto convencional', 'axial': True, 'overhead': False, 'nivel': 'intermedio'},
        {'nombre': 'Peso muerto rumano con barra', 'axial': True, 'overhead': False},
        {'nombre': 'Hip thrust', 'axial': False, 'overhead': False},
        {'nombre': 'Puente de glúteos con mancuerna', 'axial': False, 'overhead': False},
    ],
    'unilateral': [
        {'nombre': 'Sentadilla búlgara con mancuernas', 'axial': False, 'overhead': False},
        {'nombre': 'Estocadas caminando con mancuernas', 'axial': False, 'overhead': False},
        {'nombre': 'Subida al cajón con mancuernas', 'axial': False, 'overhead': False},
    ],
    'isquios': [
        {'nombre': 'Curl femoral acostado', 'axial': False, 'overhead': False},
        {'nombre': 'Curl femoral sentado', 'axial': False, 'overhead': False},
    ],
    'gemelos': [
        {'nombre': 'Elevación de talones en máquina', 'axial': False, 'overhead': False},
        {'nombre': 'Elevación de talones sentado', 'axial': False, 'overhead': False},
    ],
    'empuje_horizontal': [
        {'nombre': 'Press de banca con barra', 'axial': False, 'overhead': False},
        {'nombre': 'Press inclinado con mancuernas', 'axial': False, 'overhead': False},
        {'nombre': 'Press de pecho en máquina', 'axial': False, 'overhead': False},
        {'nombre': 'Flexiones de brazos', 'axial': False, 'overhead': False},
    ],
    'empuje_vertical': [
        {'nombre': 'Press militar con barra', 'axial': True, 'overhead': True, 'nivel': 'intermedio'},
        {'nombre': 'Press de hombro con mancuernas sentado', 'axial': False, 'overhead': True},
        {'nombre': 'Press de hombro neutro con mancuernas', 'axial': False, 'overhead': False},
    ],
    'traccion_vertical': [
        {'nombre': 'Dominadas', 'axial': False, 'overhead': True, 'nivel': 'intermedio'},
        {'nombre': 'Jalón al pecho', 'axial': False, 'overhead': False},
        {'nombre': 'Jalón con agarre neutro', 'axial': False, 'overhead': False},
    ],
    'traccion_horizontal': [
        {'nombre': 'Remo con barra inclinado', 'axial': True, 'overhead': False, 'nivel': 'intermedio'},
        {'nombre': 'Remo con pecho apoyado', 'axial': False, 'overhead': False},
        {'nombre': 'Remo sentado en polea', 'axial': False, 'overhead': False},
        {'nombre': 'Remo con mancuerna a una mano', 'axial': False, 'overhead': False},
    ],
    'hombro_aislado': [
        {'nombre': 'Elevaciones laterales con mancuernas', 'axial': False, 'overhead': False},
        {'nombre': 'Elevaciones laterales en polea', 'axial': False, 'overhead': False},
    ],
    'deltoides_posterior': [
        {'nombre': 'Face pull en polea', 'axial': False, 'overhead': False},
        {'nombre': 'Pájaros con mancuernas', 'axial': False, 'overhead': False},
    ],
    'biceps': [
        {'nombre': 'Curl de bíceps con barra', 'axial': False, 'overhead': False},
        {'nombre': 'Curl martillo con mancuernas', 'axial': False, 'overhead': False},
        {'nombre': 'Curl en banco inclinado', 'axial': False, 'overhead': False},
    ],
    'triceps': [
        {'nombre': 'Extensión de tríceps en polea', 'axial': False, 'overhead': False},
        {'nombre': 'Fondos en banco', 'axial': False, 'overhead': False},
        {'nombre': 'Press francés con barra Z', 'axial': False, 'overhead': False, 'nivel': 'intermedio'},
    ],
    'core': [
        {'nombre': 'Plancha frontal', 'axial': False, 'overhead': False},
        {'nombre': 'Dead bug', 'axial': False, 'overhead': False},
        {'nombre': 'Pallof press en polea', 'axial': False, 'overhead': False},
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
