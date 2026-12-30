# engine/routine.py
# Arma la rutina semanal concreta a partir de lo que infirió el motor: el esquema base
# (EsquemaBase), la prescripción de series y repeticiones (PrescripcionEntrenamiento) y
# las restricciones biomecánicas (PerfilBiomecanico). Los ejercicios salen del catálogo
# de data/exercises_db.py; cada reemplazo por restricción queda anotado con su motivo.

from collections import Counter

from data.exercises_db import EJERCICIOS, ROTACIONES, SESIONES
from .facts import EsquemaBase, PerfilBiomecanico, PrescripcionEntrenamiento

# Se completan como "restricción lumbar", "restricción lumbar y de hombro", etc.
MOTIVOS = {
    'axial': 'lumbar',
    'overhead': 'de hombro',
    'rodilla': 'de rodilla',
    'muneca': 'de muñeca',
}

# Atributo de PerfilBiomecanico que activa cada marca del catálogo
PERFIL_A_MARCA = {
    'restriccion_axial': 'axial',
    'restriccion_overhead': 'overhead',
    'restriccion_rodilla': 'rodilla',
    'restriccion_muneca': 'muneca',
}

REPETICIONES_CORE = '30 a 45 seg o 10 a 12 reps lentas'

NIVELES = ['principiante', 'intermedio', 'avanzado']


def _marcado(ejercicio, marca):
    return marca in ejercicio.get('marcas', ())


def permitido(ejercicio, restricciones):
    return not any(_marcado(ejercicio, marca) for marca in restricciones)


def enumerar(partes):
    """['a'] → 'a'; ['a', 'b'] → 'a y b'; ['a', 'b', 'c'] → 'a, b y c'."""
    return partes[0] if len(partes) == 1 else ', '.join(partes[:-1]) + ' y ' + partes[-1]


def al_alcance(ejercicio, experiencia):
    return NIVELES.index(ejercicio.get('nivel', 'principiante')) <= NIVELES.index(experiencia)


def _elegir(patron, variante, restricciones, usados, experiencia):
    """Devuelve (ejercicio elegido, ejercicio reemplazado o None, motivo o None)."""
    opciones = [e for e in EJERCICIOS[patron] if al_alcance(e, experiencia)]
    preferido = opciones[variante % len(opciones)]
    if permitido(preferido, restricciones) and preferido['nombre'] not in usados:
        return preferido, None, None

    for paso in range(len(opciones)):
        candidato = opciones[(variante + paso) % len(opciones)]
        if permitido(candidato, restricciones) and candidato['nombre'] not in usados:
            if permitido(preferido, restricciones):
                return candidato, None, None  # solo se evitó repetir dentro de la sesión
            motivos = [MOTIVOS[m] for m in restricciones if _marcado(preferido, m)]
            return candidato, preferido, 'restricción ' + enumerar(motivos)

    raise ValueError(f"El catálogo no tiene un ejercicio permitido para el patrón '{patron}'")


def armar_rutina(tipo_esquema, dias_disponibles, prescripcion, restricciones=(), experiencia='avanzado'):
    """Arma las sesiones de la semana.

    tipo_esquema: 'Fullbody', 'Torso/Pierna' o 'Push/Pull/Legs' (EsquemaBase.tipo).
    prescripcion: dict con series_por_grupo, repeticiones y descanso.
    restricciones: marcas a excluir del catálogo (ver MARCAS en data/exercises_db.py).
    experiencia: deja afuera los ejercicios que piden más nivel.
    Devuelve un dict con sesiones, notas y las restricciones que se aplicaron.
    """
    rotacion, tope = ROTACIONES[tipo_esquema]
    dias = min(dias_disponibles, tope)
    notas = []
    if dias_disponibles > tope:
        libres = dias_disponibles - tope
        notas.append(
            f"Con el esquema {tipo_esquema} se entrenan {tope} días: "
            + ("el otro conviene usarlo" if libres == 1 else f"los otros {libres} conviene usarlos")
            + " para caminar o hacer movilidad."
        )

    veces_sesion = Counter()
    sesiones = []
    for numero in range(dias):
        nombre = rotacion[numero % len(rotacion)]
        repeticion = veces_sesion[nombre]  # la 2.ª vez que aparece una sesión usa otras variantes
        veces_sesion[nombre] += 1

        veces_patron = Counter()
        usados = set()
        ejercicios = []
        for paso in SESIONES[nombre]:
            patron, desfase = paso if isinstance(paso, tuple) else (paso, 0)
            variante = repeticion + desfase + veces_patron[patron]
            veces_patron[patron] += 1
            elegido, reemplazado, motivo = _elegir(patron, variante, restricciones, usados, experiencia)
            usados.add(elegido['nombre'])
            ejercicios.append({
                'ejercicio': elegido['nombre'],
                'series': prescripcion['series_por_grupo'],
                'repeticiones': REPETICIONES_CORE if patron == 'core' else prescripcion['repeticiones'],
                'descanso': prescripcion['descanso'],
                'nota': f"Reemplaza a {reemplazado['nombre']} por {motivo}" if reemplazado else '',
            })
        sesiones.append({'titulo': f"Día {numero + 1} · {nombre}", 'ejercicios': ejercicios})

    return {'sesiones': sesiones, 'notas': notas, 'restricciones': list(restricciones)}


def rutina_desde_hechos(hechos, dias_disponibles, experiencia):
    """Arma la rutina con los hechos que dejó el motor; None si no hay esquema."""
    esquema = next((h for h in hechos if isinstance(h, EsquemaBase)), None)
    prescripcion = next((h for h in hechos if isinstance(h, PrescripcionEntrenamiento) and 'esquema' in h), None)
    if esquema is None or prescripcion is None:
        return None

    perfiles = [h for h in hechos if isinstance(h, PerfilBiomecanico)]
    restricciones = [marca for atributo, marca in PERFIL_A_MARCA.items()
                     if any(p.get(atributo) for p in perfiles)]

    return armar_rutina(esquema['tipo'], dias_disponibles, prescripcion, restricciones, experiencia)
