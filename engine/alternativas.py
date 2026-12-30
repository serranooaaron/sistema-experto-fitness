# engine/alternativas.py
# Responde "¿por qué no me dio otro esquema?": prueba en el motor el mismo perfil con la menor
# cantidad de cambios posible, hasta que sale cada uno de los otros esquemas. La respuesta la dan
# las reglas; acá solo están los valores que se prueban.

from itertools import combinations, product

from .facts import AutorizacionMedica, PrescripcionEntrenamiento, RestriccionSalud, Usuario
from .rules import EDAD_RECUPERACION, SUENO_MINIMO_RECUPERACION, MotorFitnessNutricion

ESQUEMAS = [
    'Fullbody Adaptativo',
    'Fullbody Estándar',
    'División Torso / Pierna',
    'División Torso / Pierna (alto volumen)',
    'Push / Pull / Legs',
]


def _cambios_posibles(perfil):
    """Por cada dato, los (valor, texto) que podrían cambiar el esquema. El orden desempata: lo más elegible, primero."""
    posibles = {
        'experiencia': [(n, f"nivel {n}") for n in ['principiante', 'intermedio', 'avanzado']
                        if n != perfil['experiencia']],
        'dias_disponibles': [(3, '3 días o menos por semana') if perfil['dias_disponibles'] >= 4
                             else (4, '4 días o más por semana')],
        'actividad': [('ligero', 'actividad diaria ligera o mayor') if perfil['actividad'] == 'sedentario'
                      else ('sedentario', 'actividad diaria sedentaria')],
        'edad': [(EDAD_RECUPERACION - 1, f"menos de {EDAD_RECUPERACION} años") if perfil['edad'] >= EDAD_RECUPERACION
                 else (EDAD_RECUPERACION, f"{EDAD_RECUPERACION} años o más")],
    }
    # Dormir menos o estresarse más nunca es una respuesta: solo se prueba mejorar el descanso
    if perfil['sueno'] < SUENO_MINIMO_RECUPERACION:
        posibles['sueno'] = [(SUENO_MINIMO_RECUPERACION, f"{SUENO_MINIMO_RECUPERACION} h o más de sueño")]
    if perfil['estres'] == 'alto':
        posibles['estres'] = [('moderado', 'estrés bajo o moderado')]
    return posibles


def _esquema(motor, perfil, salud, autorizado):
    motor.reset()
    motor.declare(Usuario(**perfil))
    for tipo in salud:
        motor.declare(RestriccionSalud(tipo=tipo))
    if autorizado:
        motor.declare(AutorizacionMedica())
    motor.run()
    return next((h['esquema'] for h in motor.facts.values()
                 if isinstance(h, PrescripcionEntrenamiento) and 'esquema' in h), None)


def otros_esquemas(perfil, salud=(), autorizado=False, motor=None):
    """Lista de (esquema, cambios) para los esquemas que el perfil no recibió.

    cambios es la menor lista de textos que lleva a ese esquema, o None si ninguna combinación
    llega (por ejemplo, porque la seguridad lo impide).
    """
    motor = motor or MotorFitnessNutricion()
    actual = _esquema(motor, perfil, salud, autorizado)
    encontrados = {nombre: None for nombre in ESQUEMAS if nombre != actual}
    posibles = _cambios_posibles(perfil)

    for cantidad in range(1, len(posibles) + 1):
        for datos in combinations(posibles, cantidad):
            if None not in encontrados.values():
                return list(encontrados.items())
            for cambios in product(*(posibles[d] for d in datos)):
                nuevos = {dato: valor for dato, (valor, _) in zip(datos, cambios)}
                nombre = _esquema(motor, {**perfil, **nuevos}, salud, autorizado)
                if nombre in encontrados and encontrados[nombre] is None:
                    encontrados[nombre] = [texto for _, texto in cambios]
    return list(encontrados.items())
