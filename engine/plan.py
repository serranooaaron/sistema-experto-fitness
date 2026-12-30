# engine/plan.py
# Arma el plan completo para un perfil: corre el motor, calcula calorías y rutina, y junta todo
# en datos simples. Lo usan la pantalla principal, el PDF y la comparación de escenarios.

from utils.pdf_generator import plan_desde_hechos
from .calculations import calcular_metabolismo, objetivo_calorico
from .explicacion import ENFOQUES, explicar
from .facts import (
    AlertaSeguridad, AutorizacionMedica, EstrategiaNutricional, IndicacionMenu, Progresion, RestriccionNutricional,
    RestriccionSalud, Usuario,
)
from .menu import armar_menu, texto_totales
from .progresion import armar_progresion
from .routine import rutina_desde_hechos
from .rules import MotorFitnessNutricion


def armar_plan(perfil, salud=(), nutricion=(), autorizado=False, fecha='', motor=None):
    """Devuelve el plan como diccionario (ver plan_desde_hechos) más:

        bloqueos:    avisos de seguridad; si hay alguno, el resto del plan no viene
        explicacion: cadenas de reglas de cada conclusión
        estrategia:  enfoque calórico
        faltantes:   partes que el motor no pudo generar
        progresion:  ciclo de varias semanas (ver engine/progresion.py), o None si no hay esquema
        menu:        menú de ejemplo, con dos opciones de un día (ver engine/menu.py)
    """
    motor = motor or MotorFitnessNutricion()
    motor.reset()
    motor.declare(Usuario(**perfil))
    for tipo in salud:
        motor.declare(RestriccionSalud(tipo=tipo))
    for tipo in nutricion:
        motor.declare(RestriccionNutricional(tipo=tipo))
    if autorizado:
        motor.declare(AutorizacionMedica())
    motor.run()

    hechos = list(motor.facts.values())
    explicacion = explicar(motor)
    bloqueos = [h['mensaje'] for h in hechos if isinstance(h, AlertaSeguridad)]
    if bloqueos:
        return {
            'bloqueos': bloqueos,
            'explicacion': explicacion,
            'traza': [(h['regla'], h['motivo']) for h in hechos if 'regla' in h and 'motivo' in h],
        }

    # Las calorías se calculan con el objetivo que admitió el motor, no con el que se pidió
    metabolismo = calcular_metabolismo(perfil['edad'], perfil['peso'], perfil['altura'], perfil['sexo'],
                                       perfil['actividad'], objetivo_calorico(perfil['objetivo'], hechos))
    rutina = rutina_desde_hechos(hechos, perfil['dias_disponibles'], perfil['experiencia'])
    usuario = {**perfil, 'dias': perfil['dias_disponibles'], 'autorizado': autorizado}
    plan = plan_desde_hechos(usuario, hechos, metabolismo, rutina, fecha)
    menu = armar_menu(metabolismo, nutricion, [h for h in hechos if isinstance(h, IndicacionMenu)])
    for opcion in menu['opciones']:
        opcion['resumen'] = texto_totales(opcion['totales'], metabolismo)
    faltantes = [nombre for nombre, parte in [('plan de entrenamiento', plan['esquema']),
                                              ('pauta nutricional', plan['pautas'])] if not parte]
    return {
        **plan,
        'bloqueos': [],
        'explicacion': explicacion,
        'estrategia': next((ENFOQUES[h['enfoque']] for h in hechos if isinstance(h, EstrategiaNutricional)), '—'),
        'faltantes': faltantes,
        'menu': menu,
        'progresion': armar_progresion(plan['esquema'], next(h for h in hechos if isinstance(h, Progresion)))
                      if plan['esquema'] else None,
    }
