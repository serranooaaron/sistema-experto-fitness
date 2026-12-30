# engine/menu.py
# Arma el menú de ejemplo: elige los platos según el objetivo y las restricciones, y ajusta las porciones
# para acercarse a las calorías y los macronutrientes calculados, con la proteína repartida en el día.

from itertools import combinations

import numpy as np

from utils.helpers import numero_es_ar
from .alimentos import ALIMENTOS
from .platos import COMIDAS, PLATOS, SUPLEMENTO
from .routine import enumerar

# Por debajo de esto no se muestra un menú. Es un criterio propio y prudente: con tan poca comida
# es difícil cubrir vitaminas y minerales sin que lo revise un profesional.
CALORIAS_MINIMAS = 1200

# Qué alimentos deja afuera cada restricción (según Alimento.contiene)
EXCLUYE = {
    'vegetarianismo': {'carne'},
    'veganismo': {'carne', 'huevo', 'lacteo'},
    'celiaquia': {'gluten'},
    'lactosa': {'lacteo'},
}

NUTRIENTES = ('kcal', 'proteinas', 'carbos', 'grasas')
ENERGIA = {'kcal': 1, 'proteinas': 4, 'carbos': 4, 'grasas': 9}  # lleva los desvíos a calorías para compararlos
DESVIO_ACEPTABLE = 0.10  # si un macronutriente queda más lejos que esto, el menú lo avisa
PESO_EQUILIBRIO = 15  # cuánto cuesta, en calorías, duplicar una porción respecto de la de partida
PESO_REPARTO = 0.4  # cuánto pesa repartir la proteína en partes iguales frente a acertar los totales del día


def _elegir(platos, prohibido):
    """El primer plato que admiten las restricciones, con sus lugares: (alimento, partida, mínimo, máximo)."""
    for plato in platos:
        lugares = []
        for claves, *porciones in plato.ingredientes:
            clave = next((c for c in claves if not ALIMENTOS[c].contiene & prohibido), None)
            if clave:
                lugares.append((ALIMENTOS[clave], *porciones))
            elif porciones[1]:  # falta un ingrediente que el plato necesita: se prueba con el siguiente
                break
        else:
            nombre = plato.nombre.format(*(a.corto for a, *_ in lugares))
            return nombre[0].upper() + nombre[1:], plato.preparacion, lugares
    raise ValueError(f"Ningún plato admite estas restricciones: {sorted(prohibido)}")


def _ajustar(lugares, objetivo):
    """Porciones, en pasos de cada alimento, que más se acercan al objetivo sin desarmar los platos.

    lugares: lista de (comida, alimento, partida, mínimo, máximo)

    Es un problema de mínimos cuadrados con porciones enteras. Cada fila mide un desvío, en calorías: los
    totales del día, la proteína de cada comida y cuánto se aleja cada porción de la de partida. Cambia de a
    uno o dos alimentos por vez mientras mejore. Es determinista: los mismos datos dan siempre el mismo menú.
    """
    pasos = np.array([a.paso for _, a, *_ in lugares])
    partidas, minimos, maximos = (np.array(columna) for columna in zip(*(l[2:] for l in lugares)))
    minimos, maximos = -(-minimos // pasos), maximos // pasos
    energia = np.array([[getattr(a, n) * a.paso / 100 * ENERGIA[n] for _, a, *_ in lugares] for n in NUTRIENTES])
    escala = objetivo['kcal'] / sum(a.kcal * partida / 100 for _, a, partida, *_ in lugares)
    ideales = partidas * escala / pasos
    # Lo que parte de cero (la proteína en polvo) se mide contra la mitad de su máximo
    referencias = np.where(ideales > 0, ideales, maximos / 2)

    reparto = [np.where([comida == nombre for comida, *_ in lugares], energia[1], 0) * PESO_REPARTO for nombre in COMIDAS]
    filas = np.vstack([energia, reparto, np.diag(PESO_EQUILIBRIO / referencias)])
    metas = np.concatenate([[objetivo[n] * ENERGIA[n] for n in NUTRIENTES],
                            [objetivo['proteinas'] * 4 / len(COMIDAS) * PESO_REPARTO] * len(COMIDAS),
                            ideales * PESO_EQUILIBRIO / referencias])

    uno = np.eye(len(lugares), dtype=int)
    cambios = np.array([s * uno[i] for i in range(len(lugares)) for s in (1, -1)]
                       + [s * uno[i] + t * uno[j] for i, j in combinations(range(len(lugares)), 2)
                          for s in (1, -1) for t in (1, -1)])
    efectos = cambios @ filas.T
    propios = (efectos ** 2).sum(axis=1)

    porciones = np.clip(np.round(ideales).astype(int), minimos, maximos)
    while True:
        diferencia = 2 * efectos @ (filas @ porciones - metas) + propios
        nuevas = porciones + cambios
        diferencia[((nuevas < minimos) | (nuevas > maximos)).any(axis=1)] = np.inf
        mejor = int(diferencia.argmin())
        if diferencia[mejor] > -1e-6:
            return [int(p) for p in porciones]
        porciones = nuevas[mejor]


def _sumar(porciones, nutriente):
    """Suma de un nutriente en una lista de (alimento, pasos)."""
    return sum(getattr(a, nutriente) * p * a.paso / 100 for a, p in porciones)


def medida_casera(alimento, pasos):
    """Una porción escrita como se sirve: '2 rebanadas (60 g)', '150 g', '200 ml'."""
    gramos = pasos * alimento.paso
    if alimento.medida in (None, 'ml'):
        return f"{gramos} {alimento.medida or 'g'}"
    singular, plural = alimento.medida
    if singular == 'media unidad':
        medida = {1: '½ unidad', 2: '1 unidad'}.get(pasos) or \
            f"{pasos // 2}{'½' if pasos % 2 else ''} unidades"
    else:
        medida = f"{pasos} {singular if pasos == 1 else plural}"
    return f"{medida} ({gramos} g)"


def _opcion(titulo, platos_del_dia, prohibido, objetivo):
    """Un día completo: los platos elegidos, con sus porciones ajustadas."""
    elegidos, lugares = {}, []
    for comida in COMIDAS:
        nombre, preparacion, propios = _elegir(platos_del_dia[comida], prohibido)
        if prohibido & {'carne', 'lacteo'} and comida in SUPLEMENTO:
            (clave,), *porciones = SUPLEMENTO[comida]
            propios = [*propios, (ALIMENTOS[clave], *porciones)]
        elegidos[comida] = nombre, preparacion
        lugares += [(comida, *lugar) for lugar in propios]

    todos = [(comida, a, p) for (comida, a, *_), p in zip(lugares, _ajustar(lugares, objetivo)) if p]
    comidas = []
    for comida, (nombre, preparacion) in elegidos.items():
        propios = [(a, p) for c, a, p in todos if c == comida]
        comidas.append({
            'nombre': comida,
            'plato': nombre,
            'preparacion': preparacion,
            'calorias': round(_sumar(propios, 'kcal')),
            'proteinas': round(_sumar(propios, 'proteinas')),
            'alimentos': [(a.nombre, medida_casera(a, p)) for a, p in propios],
            'gramos': {a.nombre: p * a.paso for a, p in propios},
        })

    dia = [(a, p) for _, a, p in todos]
    totales = {n: _sumar(dia, n) for n in (*NUTRIENTES, 'fibra')}
    totales['vegetales'] = sum(p * a.paso for a, p in dia if a.vegetal)
    lejos = [nombre for n, nombre in [('proteinas', 'proteínas'), ('carbos', 'carbohidratos'), ('grasas', 'grasas')]
             if abs(totales[n] / objetivo[n] - 1) > DESVIO_ACEPTABLE]
    return {
        'titulo': titulo,
        'comidas': comidas,
        'totales': {n: round(v) for n, v in totales.items()},
        'notas': [f"Con estos alimentos, esta opción no llega a ajustar bien {enumerar(lejos)}: "
                  "tomala como referencia de las calorías."] if lejos else [],
    }


def _derivacion(textos):
    return {'derivacion': textos, 'enfoque': '', 'notas': [], 'opciones': []}


def armar_menu(metabolismo, tipos=(), indicaciones=()):
    """Opciones de un día completo para las calorías y macros de calcular_metabolismo.

    tipos: restricciones alimentarias cargadas
    indicaciones: hechos IndicacionMenu que dejó el motor
    Devuelve un dict con
        derivacion: por qué no hay menú; si trae algo, opciones viene vacío
        enfoque:    por qué se eligieron estos platos
        notas:      avisos que acompañan a todas las opciones
        opciones:   lista de {'titulo', 'comidas', 'totales', 'notas'}; cada comida lleva nombre, plato,
                    preparacion, calorias, proteinas, alimentos: [(alimento, porción)] y gramos: {alimento: gramos}
    """
    derivaciones = [i['texto'] for i in indicaciones if i['accion'] == 'derivar']
    if derivaciones:
        return _derivacion(derivaciones)
    objetivo = {'kcal': metabolismo['calorias_target'], 'proteinas': metabolismo['proteinas_g'],
                'carbos': metabolismo['carbos_g'], 'grasas': metabolismo['grasas_g']}
    if objetivo['kcal'] < CALORIAS_MINIMAS:
        return _derivacion([f"Tu objetivo queda por debajo de {numero_es_ar(CALORIAS_MINIMAS)} kcal. Con tan poca comida es "
                            "difícil cubrir vitaminas y minerales, así que conviene que el menú lo arme un nutricionista."])

    elegido = next((i for i in indicaciones if i['accion'] == 'elegir'), {'enfoque': 'energetico', 'texto': ''})
    prohibido = set().union(*(EXCLUYE[t] for t in tipos if t in EXCLUYE))
    return {
        'derivacion': [],
        'enfoque': elegido['texto'],
        'notas': [i['texto'] for i in indicaciones if i['accion'] == 'avisar'],
        'opciones': [_opcion(f"Opción {n}", dia, prohibido, objetivo)
                     for n, dia in enumerate(PLATOS[elegido['enfoque']], start=1)],
    }


def texto_totales(totales, metabolismo):
    """Compara lo que suma una opción con el objetivo, en una línea (la muestran la app y el PDF)."""
    def linea(kcal, proteinas, carbos, grasas):
        return (f"{numero_es_ar(kcal)} kcal, {proteinas} g de proteínas, {carbos} g de carbohidratos "
                f"y {grasas} g de grasas")
    m = metabolismo
    return (f"Suma {linea(*(totales[n] for n in NUTRIENTES))}. "
            f"Tu objetivo: {linea(m['calorias_target'], m['proteinas_g'], m['carbos_g'], m['grasas_g'])}. "
            f"Trae {totales['fibra']} g de fibra y {numero_es_ar(totales['vegetales'])} g de frutas y verduras.")
