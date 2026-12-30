# engine/menu.py
# Arma un menú de ejemplo de un día: elige los alimentos que admiten las restricciones y ajusta
# las porciones para acercarse a las calorías y los macronutrientes calculados.

from itertools import permutations

from utils.helpers import numero_es_ar
from .alimentos import ALIMENTOS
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

# Cada comida: (opciones en orden de preferencia, porción de partida, mínimo, máximo), en gramos.
# Se usa la primera opción que admitan las restricciones; si no hay ninguna, el lugar queda vacío.
# Una porción mínima de 0 significa que el alimento puede no aparecer.
COMIDAS = {
    'Desayuno': [
        (('leche', 'bebida_soja'), 250, 200, 400),
        (('avena', 'galletas_arroz'), 50, 20, 150),
        (('huevo',), 50, 0, 150),
        (('banana',), 120, 60, 240),
        (('nueces',), 15, 0, 50),
    ],
    'Almuerzo': [
        (('pollo', 'tofu'), 150, 80, 300),
        (('arroz',), 180, 60, 500),
        (('tomate',), 100, 100, 150),
        (('zanahoria',), 50, 50, 100),
        (('aceite',), 10, 5, 25),
    ],
    'Merienda': [
        (('yogur', 'bebida_soja'), 200, 150, 400),
        (('pan', 'galletas_arroz'), 60, 27, 180),
        (('manzana',), 180, 90, 360),
        (('mani',), 10, 0, 40),
    ],
    'Cena': [
        (('pescado', 'lentejas'), 150, 80, 300),
        (('papa',), 200, 50, 600),
        (('brocoli',), 150, 100, 200),
        (('aceite',), 10, 5, 25),
    ],
}

# Sin carne, la proteína en polvo completa lo que no alcanzan a cubrir los demás alimentos
SUPLEMENTO = {'Desayuno': (('proteina_soja',), 0, 0, 60), 'Merienda': (('proteina_soja',), 0, 0, 60)}

NUTRIENTES = ('kcal', 'proteinas', 'carbos', 'grasas')
ENERGIA = {'kcal': 1, 'proteinas': 4, 'carbos': 4, 'grasas': 9}  # lleva los desvíos a calorías para compararlos
DESVIO_ACEPTABLE = 0.10  # si un macronutriente queda más lejos que esto, el menú lo avisa
PESO_EQUILIBRIO = 25  # cuánto cuesta, en calorías, duplicar una porción respecto de la de partida


def _lugares(tipos):
    """Lista de (comida, clave del alimento, partida, mínimo, máximo) que respeta las restricciones."""
    prohibido = set().union(*(EXCLUYE[t] for t in tipos if t in EXCLUYE))
    lugares = []
    for comida, opciones in COMIDAS.items():
        if 'carne' in prohibido and comida in SUPLEMENTO:
            opciones = [*opciones, SUPLEMENTO[comida]]
        for claves, partida, minimo, maximo in opciones:
            clave = next((c for c in claves if not ALIMENTOS[c].contiene & prohibido), None)
            if clave:
                lugares.append((comida, clave, partida, minimo, maximo))
    return lugares


def _ajustar(lugares, objetivo):
    """Porciones, en pasos de cada alimento, que más se acercan al objetivo sin desarmar el menú.

    Parte de las porciones de referencia escaladas a las calorías y cambia de a uno o dos alimentos
    por vez mientras mejore. Es determinista: los mismos datos dan siempre el mismo menú.
    """
    alimentos = [ALIMENTOS[clave] for _, clave, *_ in lugares]
    minimos = [-(-minimo // a.paso) for a, (_, _, _, minimo, _) in zip(alimentos, lugares)]
    maximos = [maximo // a.paso for a, (*_, maximo) in zip(alimentos, lugares)]
    # Aporte de un paso de cada alimento, en calorías
    aportes = [[getattr(a, n) * a.paso / 100 * ENERGIA[n] for n in NUTRIENTES] for a in alimentos]

    base = sum(ALIMENTOS[clave].kcal * partida / 100 for _, clave, partida, *_ in lugares)
    escala = objetivo['kcal'] / base
    ideales = [partida * escala / a.paso for a, (_, _, partida, *_) in zip(alimentos, lugares)]
    porciones = [min(max(round(i), lo), hi) for i, lo, hi in zip(ideales, minimos, maximos)]
    desvio = [sum(p * ap[k] for p, ap in zip(porciones, aportes)) - objetivo[n] * ENERGIA[n]
              for k, n in enumerate(NUTRIENTES)]

    # Lo que parte de cero (la proteína en polvo) se mide contra la mitad de su máximo
    referencias = [ideal or maximo / 2 for ideal, maximo in zip(ideales, maximos)]

    def desequilibrio(i, porcion):
        return ((porcion - ideales[i]) / referencias[i] * PESO_EQUILIBRIO) ** 2

    cambios = [((i, s),) for i in range(len(lugares)) for s in (1, -1)]
    cambios += [((i, s), (j, t)) for i, j in permutations(range(len(lugares)), 2) if i < j
                for s in (1, -1) for t in (1, -1)]
    while True:
        actual = sum(d * d for d in desvio)
        mejor, mejora = None, 1e-6
        for cambio in cambios:
            if any(not minimos[i] <= porciones[i] + s <= maximos[i] for i, s in cambio):
                continue
            nuevo = 0
            for k in range(len(NUTRIENTES)):
                d = desvio[k]
                for i, s in cambio:
                    d += s * aportes[i][k]
                nuevo += d * d
            for i, s in cambio:
                nuevo += desequilibrio(i, porciones[i] + s) - desequilibrio(i, porciones[i])
            if actual - nuevo > mejora:
                mejor, mejora = cambio, actual - nuevo
        if mejor is None:
            return porciones
        for i, s in mejor:
            porciones[i] += s
            desvio = [d + s * ap for d, ap in zip(desvio, aportes[i])]


def _nutrientes(porciones):
    """Suma de nutrientes de una lista de (alimento, gramos)."""
    return {n: sum(getattr(a, n) * g / 100 for a, g in porciones) for n in NUTRIENTES}


def _porcion(alimento, pasos):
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


def _derivacion(textos):
    return {'derivacion': textos, 'comidas': [], 'notas': []}


def armar_menu(metabolismo, tipos=(), indicaciones=()):
    """Menú de un día para las calorías y macros de calcular_metabolismo.

    tipos: restricciones alimentarias cargadas
    indicaciones: hechos IndicacionMenu que dejó el motor
    Devuelve un dict con
        derivacion: por qué no hay menú; si trae algo, comidas viene vacío
        comidas: lista de {'nombre', 'calorias', 'alimentos': [(alimento, porción)]}
        totales: calorías y gramos de cada macronutriente que suma el menú
        notas:   avisos que lo acompañan
    """
    derivaciones = [i['texto'] for i in indicaciones if i['accion'] == 'derivar']
    if derivaciones:
        return _derivacion(derivaciones)
    objetivo = {'kcal': metabolismo['calorias_target'], 'proteinas': metabolismo['proteinas_g'],
                'carbos': metabolismo['carbos_g'], 'grasas': metabolismo['grasas_g']}
    if objetivo['kcal'] < CALORIAS_MINIMAS:
        return _derivacion([f"Tu objetivo queda por debajo de {numero_es_ar(CALORIAS_MINIMAS)} kcal. Con tan poca comida es "
                            "difícil cubrir vitaminas y minerales, así que conviene que el menú lo arme un nutricionista."])

    lugares = _lugares(tipos)
    elegidos = [(comida, ALIMENTOS[clave], pasos)
                for (comida, clave, *_), pasos in zip(lugares, _ajustar(lugares, objetivo)) if pasos]
    comidas = []
    for nombre in COMIDAS:
        propios = [(a, pasos) for comida, a, pasos in elegidos if comida == nombre]
        comidas.append({
            'nombre': nombre,
            'calorias': round(_nutrientes([(a, p * a.paso) for a, p in propios])['kcal']),
            'alimentos': [(a.nombre, _porcion(a, p)) for a, p in propios],
        })
    totales = _nutrientes([(a, p * a.paso) for _, a, p in elegidos])

    notas = [i['texto'] for i in indicaciones if i['accion'] == 'avisar']
    lejos = [nombre for n, nombre in [('proteinas', 'proteínas'), ('carbos', 'carbohidratos'), ('grasas', 'grasas')]
             if abs(totales[n] / objetivo[n] - 1) > DESVIO_ACEPTABLE]
    if lejos:
        notas.append(f"Con estos alimentos, el menú no llega a ajustar bien {enumerar(lejos)}: "
                     "tomalo como referencia de las calorías.")
    return {'derivacion': [], 'comidas': comidas, 'totales': {n: round(v) for n, v in totales.items()}, 'notas': notas}


def texto_totales(menu, metabolismo):
    """Compara lo que suma el menú con el objetivo, en una línea (la muestran la app y el PDF)."""
    def linea(kcal, proteinas, carbos, grasas):
        return (f"{numero_es_ar(kcal)} kcal, {proteinas} g de proteínas, {carbos} g de carbohidratos "
                f"y {grasas} g de grasas")
    m = metabolismo
    return (f"Suma {linea(**menu['totales'])}. "
            f"Tu objetivo: {linea(m['calorias_target'], m['proteinas_g'], m['carbos_g'], m['grasas_g'])}.")
