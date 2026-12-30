# engine/comparacion.py
# Compara dos planes armados por engine/plan.py: qué cambia, qué queda igual y qué reglas lo explican.

from utils.helpers import numero_es_ar


def _rango(minimo, maximo):
    return str(minimo) if minimo == maximo else f"{minimo} a {maximo}"


def _resumen(plan):
    """Los datos del plan que se pueden comparar de un vistazo, en el orden en que se muestran."""
    m, esquema = plan['metabolismo'], plan['esquema']
    sesiones = plan['rutina']['sesiones']
    ejercicios = sum(len(s['ejercicios']) for s in sesiones)
    return {
        'Esquema': esquema['esquema'],
        'Días de entrenamiento': str(len(sesiones)),
        'Series por ejercicio': esquema['series_por_grupo'],
        'Series por semana': _rango(ejercicios * esquema['series_min'], ejercicios * esquema['series_max']),
        'Repeticiones': esquema['repeticiones'],
        'Descanso entre series': esquema['descanso'],
        'Ciclo': f"{len(plan['progresion']['semanas'])} semanas",
        'Estrategia calórica': plan['estrategia'],
        'Calorías': f"{numero_es_ar(m['calorias_target'])} kcal",
        'Proteínas': f"{numero_es_ar(m['proteinas_g'])} g",
        'Carbohidratos': f"{numero_es_ar(m['carbos_g'])} g",
        'Grasas': f"{numero_es_ar(m['grasas_g'])} g",
    }


def _indicaciones(plan):
    return [*plan['cuidados'], *plan['pautas'], *plan['recomendaciones'],
            *plan['rutina']['notas'], *plan['metabolismo']['notas']]


def _reglas(plan):
    """(regla, motivo) de los pasos que llevaron a alguna conclusión, sin repetir y en orden."""
    return list(dict.fromkeys((p['regla'], p['motivo']) for g in plan['explicacion'] for p in g['pasos']))


def _solo_en(primero, segundo):
    return [x for x in primero if x not in segundo]


def comparar(plan, escenario):
    """Compara dos planes completos (sin bloqueos).

    Devuelve un dict con
        cambian: lista de (dato, valor en el plan, valor en el escenario)
        iguales: nombres de los datos que no cambian
        agrega, quita: indicaciones que aparecen o desaparecen en el escenario
        reglas:  (regla, motivo) que se aplican en el escenario y no en el plan
    """
    antes, despues = _resumen(plan), _resumen(escenario)
    return {
        'cambian': [(dato, antes[dato], despues[dato]) for dato in antes if antes[dato] != despues[dato]],
        'iguales': [dato for dato in antes if antes[dato] == despues[dato]],
        'agrega': _solo_en(_indicaciones(escenario), _indicaciones(plan)),
        'quita': _solo_en(_indicaciones(plan), _indicaciones(escenario)),
        'reglas': _solo_en(_reglas(escenario), _reglas(plan)),
    }


def detalles(diferencias):
    """Lo que acompaña a la tabla de diferencias: lista de (título, textos), sin los grupos vacíos."""
    grupos = [
        ('Por qué cambia', [f"{motivo} ({regla})" for regla, motivo in diferencias['reglas']]),
        ('Indicaciones que se suman', diferencias['agrega']),
        ('Indicaciones que dejan de aplicarse', diferencias['quita']),
    ]
    return [(titulo, textos) for titulo, textos in grupos if textos]
