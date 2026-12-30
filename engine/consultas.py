# engine/consultas.py
# Responde preguntas escritas sobre un plan ya generado. No hay un modelo que redacte: cada tema reconoce
# ciertas palabras y arma la respuesta con los datos del plan, las reglas que se dispararon y el catálogo.
# Si ningún tema reconoce la pregunta, lo dice. La misma pregunta sobre el mismo plan da siempre la misma respuesta.

import re
import unicodedata
from collections import namedtuple
from difflib import get_close_matches

from data.exercises_db import EJERCICIOS
from utils.helpers import numero_es_ar
from .alimentos import ALIMENTOS
from .comparacion import comparar
from .explicacion import DATOS_DE_USUARIO, texto_de_pasos
from .menu import EXCLUYE, medida_casera
from .plan import armar_plan
from .routine import MOTIVOS, al_alcance, enumerar, permitido

LARGO_MAXIMO = 200

# texto: la pregunta normalizada (minúsculas, sin acentos ni signos)
Consulta = namedtuple('Consulta', 'texto plan entradas otros')


def _normalizar(texto):
    sin_acentos = unicodedata.normalize('NFD', texto.lower())
    return ' '.join(re.findall(r'[a-z0-9]+', ''.join(c for c in sin_acentos if not unicodedata.combining(c))))


def _dice(consulta, patron):
    return re.search(rf'\b(?:{patron})', consulta.texto)


def _lista(textos):
    return '\n'.join(f'- {t}' for t in textos)


def _respuesta(*parrafos, reglas=()):
    return {'texto': '\n\n'.join(p for p in parrafos if p), 'reglas': list(dict.fromkeys(reglas))}


def _pasos(plan, titulo):
    """Pasos del razonamiento de una parte del plan (ver GRUPOS en engine/explicacion.py)."""
    return next((g['pasos'] for g in plan['explicacion'] if g['titulo'] == titulo), [])


def _reglas(plan, titulo):
    return [p['regla'] for p in _pasos(plan, titulo)]


# --- Salud: se revisa antes que cualquier otro tema ---

def _urgencia(c):
    dolor = r'dol\w*|duel\w*|presion|opresion|puntada\w*|apriet\w*|ard\w*'
    if _dice(c, rf'(?:{dolor})\b.*\bpecho|pecho\b.*\b(?:{dolor})\b|desma[yl]\w*|mare(?:o|os|ado|ada|e|aba)\b|palpitacion\w*'
                r'|(?:falta|faltaba|quedo sin|sin)\b.*\baire|(?:cuesta|puedo|podia) respirar|ahog\w*|nubl\w*|nausea\w*|descompu\w*|(?:siento|senti|sentirme|sintiendo) (?:muy )?mal\b'):
        return _respuesta(
            "**Pará de entrenar.** Si te está pasando ahora, llamá al número de emergencias de tu zona (107 en la Ciudad y la "
            "Provincia de Buenos Aires) o andá a una guardia.",
            "Si ya pasó, consultá con un médico antes de volver a entrenar. Con dolor de pecho o desmayos este sistema no arma "
            "un plan: marcalo en las preguntas de salud.", reglas=['R37'])


def _conducta_alimentaria(c):
    if _dice(c, r'vomit\w*|laxante\w*|diuretico\w*|atracon\w*|purg\w*|dej\w+ de comer|(?:dias?|estar|estoy) sin comer|no comer nada'):
        return _respuesta("Con esto no te puede ayudar una app. Hablalo con un médico, un psicólogo o un nutricionista, o con alguien "
                          "de confianza. Si tuviste un trastorno alimentario, este sistema no arma un plan y deriva a un profesional.",
                          reglas=['R38'])


ZONAS = {  # palabras: casilla de la barra lateral y restricción que carga
    r'rodillas?': ('Molestia en Rodilla', ['molestia_rodilla']),
    r'hombros?': ('Molestia en Hombro', ['molestia_hombro']),
    r'munecas?': ('Molestia en Muñeca', ['molestia_muneca']),
    r'espalda|cintura|lumbar\w*|columna': ('Dolor / Lesión Lumbar', ['dolor_lumbar', 'lesion_lumbar_grave']),
}


def _dolor(c):
    if not _dice(c, r'dol(?:or|ores|io|ia|ido|iendo|er)\b|duel\w*|molestias?\b|lesion\w*|lastim\w*|tiron\w*|desgarr\w*|calambre\w*|inflam\w*'):
        return None
    zona = next((datos for patron, datos in ZONAS.items() if _dice(c, rf'(?:{patron})\b')), None)
    adaptacion, reglas = '', []
    if zona:
        casilla, restricciones = zona
        if set(restricciones) & set(c.entradas['salud']):
            reglas = _reglas(c.plan, 'Ejercicios reemplazados')
            adaptacion = (f"Tu plan ya tiene en cuenta «{casilla}» y evita los ejercicios que más cargan esa zona. "
                          "Si igual te duele, no lo sigas sin consultar.")
        else:
            adaptacion = (f"Este plan no la tiene en cuenta. Marcá «{casilla}» en la barra lateral y generalo de nuevo: "
                          "cambia los ejercicios que más cargan esa zona.")
    return _respuesta("No entrenes con dolor: dejá el ejercicio que lo provoca. Si es fuerte, no se va en unos días, o hay "
                      "hinchazón, hormigueo o pérdida de fuerza, consultá con un profesional de la salud.",
                      adaptacion, reglas=reglas)


def _alergia(c):
    if _dice(c, r'alergi\w*'):
        return _respuesta("El menú no tiene en cuenta alergias. No lo uses como está: si tenés una alergia alimentaria, adaptalo "
                          "antes con un nutricionista o un médico.")


def _enfermedad(c):
    if _dice(c, r'medicament\w*|medicacion|remedios?\b|pastillas?\b|embaraz\w*|diabet\w*|insulina|hipertens\w*|presion (?:alta|arterial)'
                r'|cardiac\w*|corazon|rinon\w*|renal\w*|enfermedad\w*|enferm[oa]\b|cirugia|operacion|operad[oa]'):
        cuidados = c.plan['cuidados']
        return _respuesta(
            "Sobre enfermedades y medicación tiene que orientarte un profesional de la salud.",
            "Según lo que cargaste, tu plan incluye estos cuidados:\n\n" + _lista(cuidados) if cuidados else
            "En este plan no marcaste ninguna condición de salud. Si tenés una, marcala en las preguntas de salud y generalo de nuevo.",
            reglas=_reglas(c.plan, 'Cuidados y descanso') if cuidados else ())


def _suplemento(c):
    if _dice(c, r'suplement\w*|creatina|whey|proteina en polvo|cafeina|anabolic\w*|esteroide\w*|quemador\w*|pre ?entreno'):
        return _respuesta("El sistema no tiene reglas sobre suplementos, así que no te puedo recomendar ninguno. "
                          "Consultalo con un médico o un nutricionista.",
                          "Con veganismo, las indicaciones del plan sí incluyen la vitamina B12."
                          if 'veganismo' in c.entradas['nutricion'] else '',
                          reglas=['R32'] if 'veganismo' in c.entradas['nutricion'] else ())


# --- Alimentos ---

# Del nombre más largo al más corto: "leche de soja" se busca antes que "leche"
NOMBRES_DE_ALIMENTOS = [(re.compile(rf'\b(?:{patron})\b'), clave) for patron, clave in [
    (r'proteina de soja', 'proteina_soja'), (r'(?:bebida|leche) (?:de soja|vegetal)', 'bebida_soja'),
    (r'galletas? de arroz|galletas?', 'galletas_arroz'), (r'arroz integral', 'arroz_integral'),
    (r'(?:pasta|mantequilla|manteca) de mani|mani', 'mani'), (r'claras?(?: de huevo)?', 'clara'),
    (r'pollo|pechugas?', 'pollo'), (r'carnes?|peceto|bifes?', 'carne'), (r'pescados?|merluza', 'pescado'), (r'atun', 'atun'),
    (r'huevos?', 'huevo'), (r'tofu', 'tofu'), (r'lentejas?', 'lentejas'), (r'garbanzos?', 'garbanzos'), (r'porotos?', 'porotos'),
    (r'leche', 'leche'), (r'yogur\w*', 'yogur'), (r'ricota', 'ricota'), (r'avena', 'avena'), (r'pan|panes', 'pan'),
    (r'arroz', 'arroz'), (r'fideos?|pastas?|tallarines', 'fideos'), (r'papas?', 'papa'), (r'batatas?', 'batata'),
    (r'zanahorias?', 'zanahoria'), (r'tomates?', 'tomate'), (r'brocoli', 'brocoli'), (r'espinacas?', 'espinaca'),
    (r'lechugas?', 'lechuga'), (r'calabazas?|zapallos?', 'calabaza'), (r'zapallitos?', 'zapallito'),
    (r'morron|morrones', 'morron'), (r'cebollas?', 'cebolla'), (r'bananas?', 'banana'), (r'manzanas?', 'manzana'),
    (r'naranjas?', 'naranja'), (r'frutillas?', 'frutillas'), (r'paltas?', 'palta'), (r'nuez|nueces', 'nueces'), (r'aceites?', 'aceite'),
]]

# Alimentos que se pueden cambiar entre sí y el nutriente que se iguala; None: el mismo peso
EQUIVALENTES = [
    ('proteinas', 'proteína', ['pollo', 'carne', 'pescado', 'atun', 'huevo', 'clara', 'ricota', 'tofu', 'proteina_soja']),
    ('proteinas', 'proteína', ['lentejas', 'garbanzos', 'porotos']),
    ('proteinas', 'proteína', ['leche', 'yogur', 'bebida_soja']),
    ('carbos', 'cantidad de carbohidratos', ['avena', 'pan', 'galletas_arroz', 'arroz', 'arroz_integral', 'fideos', 'papa', 'batata']),
    ('carbos', 'cantidad de carbohidratos', ['banana', 'manzana', 'naranja', 'frutillas']),
    ('grasas', 'cantidad de grasas', ['palta', 'nueces', 'mani', 'aceite']),
    (None, '', ['zanahoria', 'tomate', 'brocoli', 'espinaca', 'lechuga', 'calabaza', 'zapallito', 'morron', 'cebolla']),
]
CALORIAS_DE_MAS = 1.6  # un reemplazo no puede sumar más que esto respecto del original
UNIDADES_MAXIMAS = 5   # ni pedir una cantidad que nadie comería (12 claras, por ejemplo)
REEMPLAZAR = (r'reempla\w*|sustitu\w*|cambi\w*|en lugar|en vez|alternativa\w*|equivalente\w*|no (?:me gustan?|tengo|como|consigo|hay|puedo)'
              r'|odio|que otr[oa]')


def _alimentos_nombrados(texto):
    """Claves de los alimentos que aparecen en la pregunta, en orden. «En lugar de X» pone a X primero."""
    encontrados = []
    for patron, clave in NOMBRES_DE_ALIMENTOS:
        for m in patron.finditer(texto):
            encontrados.append((not re.search(r'en (?:lugar|vez) de(?:l| la| los| las)? $', texto[:m.start()]), m.start(), clave))
        texto = patron.sub(lambda m: ' ' * len(m[0]), texto)
    return [clave for *_, clave in sorted(encontrados)]


def _prohibido(c):
    return set().union(*(EXCLUYE[t] for t in c.entradas['nutricion'] if t in EXCLUYE))


def _en_el_menu(plan, alimento):
    """Dónde aparece un alimento: lista de (opción, comida, gramos)."""
    return [(o['titulo'], comida['nombre'], comida['gramos'][alimento.nombre])
            for o in plan['menu']['opciones'] for comida in o['comidas'] if alimento.nombre in comida['gramos']]


def _sin_menu(c):
    if c.plan['menu']['derivacion']:
        return _respuesta(*c.plan['menu']['derivacion'], reglas=_reglas(c.plan, 'Menú de ejemplo'))


def _reemplazar_alimento(c):
    nombrados = _alimentos_nombrados(c.texto)
    if not nombrados or not _dice(c, REEMPLAZAR):
        return None
    if _sin_menu(c):
        return _sin_menu(c)
    clave = nombrados[0]
    original, prohibido = ALIMENTOS[clave], _prohibido(c)
    lugares = _en_el_menu(c.plan, original)
    gramos = lugares[0][2] if lugares else max(100 // original.paso, 1) * original.paso
    nutriente, igual, grupo = next(e for e in EQUIVALENTES if clave in e[2])

    opciones = []
    for otra in grupo:
        a = ALIMENTOS[otra]
        if otra == clave or a.contiene & prohibido:
            continue
        if otra == 'proteina_soja' and not prohibido & {'carne', 'lacteo'}:
            continue  # el menú la usa solo cuando faltan otras fuentes de proteína
        if otra == 'cebolla':
            continue  # acompaña: no reemplaza a una porción de verdura
        equivale = gramos * (getattr(original, nutriente) / getattr(a, nutriente) if nutriente else 1)
        pasos = max(round(equivale / a.paso), 1)
        calorias = pasos * a.paso * a.kcal / (gramos * original.kcal)
        if nutriente and (calorias > CALORIAS_DE_MAS or (isinstance(a.medida, tuple) and pasos > UNIDADES_MAXIMAS)):
            continue
        opciones.append((abs(calorias - 1), f"{a.nombre}: **{medida_casera(a, pasos)}**"))
    porcion = medida_casera(original, gramos // original.paso)
    if not opciones:
        return _respuesta(f"No tengo un reemplazo parecido para {original.corto} con tus restricciones. Podés usar la otra opción del menú.")

    donde = (f"En la {lugares[0][0].lower()}, {lugares[0][1].lower()}, tenés {porcion} de {original.corto}." if lugares else
             f"Tu menú no lleva {original.corto}. Tomo {porcion} como referencia.")
    return _respuesta(
        donde, (f"Para una {igual} parecida, podés usar:" if nutriente else "Podés usar el mismo peso de otra verdura:")
        + '\n\n' + _lista(texto for _, texto in sorted(opciones, key=lambda o: o[0])[:4]),
        "Las calorías y el resto de los nutrientes pueden cambiar un poco."
        + (" Ya dejé afuera lo que no va con tus restricciones." if prohibido else ''))


def _alimento(c):
    nombrados = _alimentos_nombrados(c.texto)
    if not nombrados:
        return None
    if _sin_menu(c):
        return _sin_menu(c)
    a = ALIMENTOS[nombrados[0]]
    if a.contiene & _prohibido(c):
        return _respuesta(f"Con tus restricciones, el menú deja afuera este alimento: {a.nombre.lower()}. "
                          "Si comprás una versión apta, fijate que el envase lo indique.",
                          "Si querés saber qué usar en su lugar, preguntame con qué reemplazarlo.")
    lugares = _en_el_menu(c.plan, a)
    return _respuesta(
        f"**{a.nombre}**, cada 100 {'ml' if a.medida == 'ml' else 'g'}: {numero_es_ar(a.kcal)} kcal, {numero_es_ar(a.proteinas, 1)} g de "
        f"proteínas, {numero_es_ar(a.carbos, 1)} g de carbohidratos y {numero_es_ar(a.grasas, 1)} g de grasas (datos de USDA).",
        "En tu menú:\n\n" + _lista(f"{opcion}, {comida.lower()}: {medida_casera(a, gramos // a.paso)}" for opcion, comida, gramos in lugares)
        if lugares else "No aparece en tu menú de ejemplo.")


COMIDAS = {r'desayun\w*': 'Desayuno', r'almuerz\w*|almorz\w*|mediodia': 'Almuerzo', r'mer(?:ie|e)nd\w*': 'Merienda', r'cen(?:a|as|ar|o)\b|noche': 'Cena'}


def _menu(c):
    nombradas = [nombre for patron, nombre in COMIDAS.items() if _dice(c, patron)]
    if not nombradas and not _dice(c, r'menus?\b|platos?\b|comidas?\b|recetas?\b|com(?:o|er)\b(?=.*\b(?:que|puedo|hoy|antes|despues)\b)'
                                      r'|(?:que|puedo)\b.*\bcomer\b|cocin\w*|dieta\b'):
        return None
    if _sin_menu(c):
        return _sin_menu(c)
    menu = c.plan['menu']
    platos = [f"**{o['titulo']}, {comida['nombre'].lower()}:** {comida['plato']} ({comida['calorias']} kcal, {comida['proteinas']} g de proteínas)"
              + (f". {comida['preparacion']}" if nombradas else '')
              for o in menu['opciones'] for comida in o['comidas'] if not nombradas or comida['nombre'] in nombradas]
    return _respuesta(menu['enfoque'], _lista(platos), "Las porciones están en el menú de ejemplo, más arriba.",
                      reglas=_reglas(c.plan, 'Menú de ejemplo'))


# --- Calorías y macronutrientes ---

def _calorias(c):
    kilos = r'(?:baj|perd|pierd|sub|aument|gan)\w*\b(?: \w+){0,3} (?:peso|kilos?|kg|grasa|musculo)|adelga\w*|engord\w*|comer (?:tan|mas|menos|mucho|poco)\w*'
    if not _dice(c, rf'calori\w*|kcal|deficit|superavit|{kilos}'):
        return None
    if _dice(c, r'cuant\w+ (?:tiempo|kilos|kg|peso|semanas|meses|tard\w+)|en cuant\w+'):
        return _respuesta("El sistema no calcula cuánto peso vas a cambiar ni en cuánto tiempo: depende de cada persona. "
                          f"Lo que define es la estrategia: {c.plan['estrategia'].lower()}, con {numero_es_ar(c.plan['metabolismo']['calorias_target'])} kcal por día.",
                          reglas=_reglas(c.plan, 'Nutrición'))
    m = c.plan['metabolismo']
    ajuste = m['calorias_target'] - m['tdee']
    cuenta = (f"Con tu objetivo se {'suman' if ajuste > 0 else 'restan'} {numero_es_ar(abs(ajuste))} kcal." if ajuste else
              "Con tu objetivo no se suma ni se resta nada.")
    return _respuesta(
        f"Tu objetivo son **{numero_es_ar(m['calorias_target'])} kcal por día** ({c.plan['estrategia'].lower()}).",
        f"En reposo gastás unas {numero_es_ar(m['tmb'])} kcal, según tu edad, peso, altura y sexo. Con tu actividad diaria son "
        f"{numero_es_ar(m['tdee'])} kcal. {cuenta}", *m['notas'], reglas=_reglas(c.plan, 'Nutrición'))


def _macronutrientes(c):
    m, peso = c.plan['metabolismo'], c.entradas['perfil']['peso']
    partes = []
    if _dice(c, r'proteina\w*'):
        partes.append(f"**Proteínas: {m['proteinas_g']} g por día.** Son {numero_es_ar(m['proteinas_g'] / peso, 1)} g por kilo de tu peso, según tu objetivo. "
                      f"Repartidas en cuatro comidas, unos {round(m['proteinas_g'] / 4)} g en cada una.")
    if _dice(c, r'carbo\w*|hidratos?\b'):
        partes.append(f"**Carbohidratos: {m['carbos_g']} g por día.** Son las calorías que quedan después de cubrir proteínas y grasas.")
    if _dice(c, r'grasas?\b'):
        partes.append(f"**Grasas: {m['grasas_g']} g por día.** Son el 25 % de tus calorías.")
    if _dice(c, r'macro\w*|nutricion\w*'):
        partes.append(f"Por día: **{m['proteinas_g']} g de proteínas, {m['carbos_g']} g de carbohidratos y {m['grasas_g']} g de grasas**.")
        partes.append(_lista(c.plan['pautas']))
    if partes:
        return _respuesta(*partes, *m['notas'], reglas=_reglas(c.plan, 'Nutrición'))


# --- Ejercicios y rutina ---

# Palabras que no alcanzan para saber de qué ejercicio se habla
COMUNES = set('mano bajo barra banco cajon maquina polea mancuerna sentado acostado neutro agarre hombro pecho '
              'apoyado libre brazo caminando bicep tricep gluteo peso frontal'.split())
SINONIMOS = {'gemelo': 'talon', 'pantorrilla': 'talon', 'flexion': 'flexione', 'elevacion': 'elevacione', 'lagartija': 'flexione',
             'zancada': 'estocada', 'lateral': 'laterale', 'talone': 'talon', 'abdominale': 'plancha'}


def _palabras(texto):
    singulares = (p[:-1] if p.endswith('s') else p for p in _normalizar(texto).split() if len(p) > 2 and p not in ('con', 'una'))
    return {SINONIMOS.get(p, p) for p in singulares}


CATALOGO = [(patron, e, _palabras(e['nombre'])) for patron, ejercicios in EJERCICIOS.items() for e in ejercicios]


def _ejercicios_nombrados(texto):
    """Ejercicios del catálogo que mejor coinciden con la pregunta: lista de (patrón, ejercicio)."""
    dichas = _palabras(texto)
    puntos = [(len(palabras & dichas) if (palabras & dichas) - COMUNES else 0, patron, e) for patron, e, palabras in CATALOGO]
    mejor = max(p for p, *_ in puntos)
    return [(patron, e) for p, patron, e in puntos if p == mejor] if mejor else []


def _en_la_rutina(plan, nombre):
    return [(s, e) for s in plan['rutina']['sesiones'] for e in s['ejercicios'] if e['ejercicio'] == nombre]


def _marcas(plan, ejercicio):
    """Por qué restricciones queda afuera un ejercicio: 'lumbar', 'de rodilla'..."""
    return [MOTIVOS[m] for m in plan['rutina']['restricciones'] if m in ejercicio.get('marcas', ())]


def _reemplazar_ejercicio(c):
    nombrados = _ejercicios_nombrados(c.texto)
    if not nombrados or not _dice(c, REEMPLAZAR):
        return None
    patron, original = next(((p, e) for p, e in nombrados if _en_la_rutina(c.plan, e['nombre'])), nombrados[0])
    dias = _en_la_rutina(c.plan, original['nombre'])
    del_dia = {e['ejercicio'] for sesion, _ in dias for e in sesion['ejercicios']}
    posibles = [e for e in EJERCICIOS[patron] if e['nombre'] not in del_dia | {original['nombre']}
                and al_alcance(e, c.entradas['perfil']['experiencia'])]
    sirven = [e['nombre'] for e in posibles if permitido(e, c.plan['rutina']['restricciones'])]
    evitar = [f"{e['nombre']} (restricción {enumerar(_marcas(c.plan, e))})" for e in posibles if e['nombre'] not in sirven]
    if not sirven:
        return _respuesta(f"No tengo otro ejercicio para reemplazar **{original['nombre']}** sin repetir uno del mismo día o cargar una zona que marcaste.",
                          reglas=_reglas(c.plan, 'Ejercicios reemplazados'))
    return _respuesta(
        f"**{original['nombre']}** " + (f"está en {enumerar([s['titulo'] for s, _ in dias])}." if dias else "no está en tu rutina."),
        "Trabajan el mismo movimiento:\n\n" + _lista(sirven),
        "Hacé las mismas series y repeticiones, y empezá con poco peso hasta tomarle la mano." if dias else '',
        f"No te convienen: {enumerar(evitar)}." if evitar else '',
        reglas=_reglas(c.plan, 'Ejercicios reemplazados') if evitar else ())


def _ejercicio(c):
    nombrados = _ejercicios_nombrados(c.texto)
    if not nombrados:
        return None
    propios = [(s, e) for _, ejercicio in nombrados for s, e in _en_la_rutina(c.plan, ejercicio['nombre'])]
    if propios:
        return _respuesta(_lista(
            f"**{e['ejercicio']}**, {s['titulo']}: {e['series']}, {e['repeticiones']}, con {e['descanso']} de descanso"
            + (f". {e['nota']}" if e['nota'] else '') for s, e in propios),
            reglas=_reglas(c.plan, 'Ejercicios reemplazados') if any(e['nota'] for _, e in propios) else _reglas(c.plan, 'Plan de entrenamiento'))
    _, ejercicio = nombrados[0]
    marcas, nivel = _marcas(c.plan, ejercicio), ejercicio.get('nivel')
    if marcas:
        motivo = f"El sistema lo evita por tu restricción {enumerar(marcas)}."
    elif not al_alcance(ejercicio, c.entradas['perfil']['experiencia']):
        motivo = f"Pide técnica: el sistema lo da desde nivel {nivel}."
    else:
        motivo = "El sistema eligió otros del mismo movimiento. Si lo preferís, preguntame con qué reemplazarlo."
    return _respuesta(f"**{ejercicio['nombre']}** no está en tu rutina. {motivo}",
                      reglas=_reglas(c.plan, 'Ejercicios reemplazados') if marcas else ())


MUSCULOS = {
    r'pecho|pectoral\w*': ['empuje_horizontal'], r'espalda|dorsal\w*': ['traccion_vertical', 'traccion_horizontal'],
    r'hombros?': ['empuje_vertical', 'hombro_aislado', 'deltoides_posterior'], r'biceps': ['biceps'], r'triceps': ['triceps'],
    r'brazos?': ['biceps', 'triceps'], r'piernas?|cuadriceps': ['sentadilla', 'unilateral', 'isquios', 'gemelos'],
    r'gluteos?': ['bisagra', 'unilateral'], r'isquio\w*|femoral\w*': ['bisagra', 'isquios'], r'gemelos?|pantorrillas?': ['gemelos'],
    r'abdom\w*|core|panza': ['core'],
}


def _musculo(c):
    patrones = [p for musculo, patrones in MUSCULOS.items() if _dice(c, rf'(?:{musculo})\b') for p in patrones]
    if not patrones or not _dice(c, r'ejercicios?|trabaj\w*|entren\w*|musculos?|hago|hacer'):
        return None
    lineas = [f"{nombre} ({enumerar([s['titulo'] for s, _ in dias])})" for nombre in dict.fromkeys(
        e['nombre'] for p in patrones for e in EJERCICIOS[p]) if (dias := _en_la_rutina(c.plan, nombre))]
    return _respuesta("En tu rutina:\n\n" + _lista(lineas) if lineas else "Tu rutina no tiene un ejercicio directo para ese músculo.")


NUMEROS = {'uno': 1, 'dos': 2, 'tres': 3, 'cuatro': 4, 'cinco': 5, 'seis': 6, 'siete': 7}
UN_NUMERO = rf'(\d+|{"|".join(NUMEROS)})'


def _numero(texto):
    return NUMEROS.get(texto) or int(texto)


def _dia(c):
    sesiones = c.plan['rutina']['sesiones']
    numero = _dice(c, rf'dia {UN_NUMERO}\b')
    tipo = _dice(c, r'dia (?:de )?(torso|piernas?|push|pull|legs|empuje|traccion)\b')
    if numero:
        elegidas = [s for n, s in enumerate(sesiones, start=1) if n == _numero(numero[1])]
        if not elegidas:
            return _respuesta(f"Tu rutina tiene {len(sesiones)} días de entrenamiento.")
    elif tipo:
        nombre = {'empuje': 'push', 'traccion': 'pull'}.get(tipo[1], tipo[1].rstrip('s') if tipo[1] != 'legs' else 'legs')
        elegidas = [s for s in sesiones if s['titulo'].lower().endswith(nombre)]
    else:
        return None
    return _respuesta(*(f"**{s['titulo']}**\n\n" + _lista(f"{e['ejercicio']}: {e['series']}, {e['repeticiones']}" for e in s['ejercicios'])
                        for s in elegidas)) if elegidas else None


def _descanso_entre_series(c):
    if _dice(c, r'(?:descans\w*|paus\w*|esper\w*)\b.*\b(?:series?|ejercicios?)|cuanto (?:descans\w*|espero)|cuant[ao]s? (?:series|repeticiones|reps)|series\b|repeticiones\b'):
        e = c.plan['esquema']
        return _respuesta(f"En cada ejercicio hacés **{e['series_por_grupo']} de {e['repeticiones']}**, con **{e['descanso']}** de descanso entre series.",
                          "La tabla de progresión dice cuántas corresponden cada semana.", reglas=_reglas(c.plan, 'Plan de entrenamiento'))


def _rutina(c):
    if _dice(c, r'rutina|entren\w*|ejercicios?|dias? de descanso|descanso|gimnasio|gym'):
        sesiones = c.plan['rutina']['sesiones']
        return _respuesta(f"Entrenás {len(sesiones)} días por semana con el esquema {c.plan['esquema']['esquema']}. El resto son de descanso.",
                          _lista(s['titulo'] for s in sesiones), *c.plan['rutina']['notas'],
                          f"Para ver los ejercicios de un día, preguntame por ejemplo: «¿Qué hago el día {len(sesiones)}?».",
                          reglas=_reglas(c.plan, 'Plan de entrenamiento'))


# --- Por qué este esquema y no otro ---

FAMILIAS = {r'push|(?<!face )pull|legs|ppl|empuje y traccion': 'Push', r'torso': 'Torso', r'full ?body|cuerpo (?:completo|entero)': 'Fullbody'}


def _otro_esquema(c):
    familia = next((nombre for patron, nombre in FAMILIAS.items() if _dice(c, rf'(?:{patron})\b')), None)
    actual = c.plan['esquema']['esquema']
    if familia and familia in actual:
        return _esquema(c._replace(texto='esquema'))
    if familia:
        return _respuesta(f"Tu esquema es {actual}. Con el resto de tus datos igual, esto es lo mínimo que tendría que cambiar:",
                          _lista(f"**{esquema}:** {texto}" for esquema, texto in c.otros if familia in esquema),
                          "No es una meta: muestra qué mira el motor para decidir.")


def _esquema(c):
    if _dice(c, r'esquema|volumen') or _dice(c, r'por ?que\b.*\b(?:rutina|entren\w*|plan|toco|dio|asign\w*)|de donde sale\b.*\b(?:plan|rutina)'):
        return _respuesta(f"Te tocó **{c.plan['esquema']['esquema']}**. Así llegó el sistema:", texto_de_pasos(_pasos(c.plan, 'Plan de entrenamiento')),
                          reglas=_reglas(c.plan, 'Plan de entrenamiento'))


def _regla(c):
    pedida = _dice(c, r'(?:regla )?r ?(\d{1,2})(b?)\b|regla (\d{1,2})(b?)\b')
    if not pedida:
        return None
    numero, letra = (pedida[1], pedida[2]) if pedida[1] else (pedida[3], pedida[4])
    regla = f"R{int(numero):02d}{letra}"
    motivos = list(dict.fromkeys(motivo for r, motivo in c.plan['traza'] if r == regla))
    return _respuesta(f"La regla {regla} se aplicó en tu plan:\n\n" + _lista(motivos), reglas=[regla]) if motivos else \
        _respuesta(f"La regla {regla} no se aplicó en tu plan. Las que sí están en «Traza completa», al final de la página.")


# --- Progresión y descanso ---

def _progresion(c):
    # "Subir el peso" es la carga; "subir de peso" es el peso del cuerpo
    subir = r'(?:sub\w*|aument\w*|agreg\w*|sum\w*|carg\w*)\b(?! de peso)(?: \w+){0,2} (?:pesos?|cargas?|kilos)|progres\w*|sobrecarga'
    descarga, reserva = _dice(c, r'descargas?\b'), _dice(c, r'reserva|fallo\b|al limite')
    empezar = _dice(c, r'(?:cuanto|que) peso|peso (?:inicial|uso)|(?:empiezo|empezar|arranco|arrancar)\b.*\bpeso')
    no_llego = _dice(c, r'no (?:llego|puedo|alcanzo|completo)\b.*\b(?:reps?|repeticion\w*|series?)|estancad[oa]')
    if not (descarga or reserva or empezar or no_llego or _dice(c, subir) or _dice(c, r'ciclo|semana \d|cuantas semanas')):
        return None
    semanas, (inicio, aumento, _, repetir, cierre) = c.plan['progresion']['semanas'], c.plan['progresion']['pasos']
    reglas = _reglas(c.plan, 'Progresión')
    if descarga:
        s = semanas[-1]
        return _respuesta(f"La descarga es la última semana del ciclo, la {len(semanas)}: {s['series']} series de {s['repeticiones']} repeticiones, "
                          f"con {s['reserva']} en reserva. Sirve para recuperarte antes de empezar otro ciclo.", cierre, reglas=reglas)
    if reserva:
        return _respuesta("Son las repeticiones que todavía podrías hacer al terminar la serie. No hace falta llegar al límite para progresar.",
                          _lista(f"Semana {s['semana']}: {s['reserva']} en reserva" for s in semanas), reglas=reglas)
    if no_llego:
        return _respuesta(repetir, reglas=reglas)
    if empezar:
        return _respuesta(inicio, reglas=reglas)
    tabla = _lista(f"Semana {s['semana']}: {s['series']} series de {s['repeticiones']}" for s in semanas)
    return _respuesta(aumento, f"Tu ciclo dura {len(semanas)} semanas:\n\n{tabla}", reglas=reglas)


def _descanso(c):
    if _dice(c, r'dorm\w*|duerm\w*|suen[io]\w*|estres\w*|cansad\w*|cansancio|fatig\w*|recuper\w*|agotad\w*'):
        consejos = c.plan['recomendaciones']
        reglas = [p['regla'] for g in c.plan['explicacion'] for p in g['pasos'] if p['regla'] in ('R33', 'R34', 'R35', 'R36', 'R50')]
        return _respuesta(
            _lista(consejos) if consejos else "Con las horas de sueño y el estrés que cargaste, el plan no necesitó ajustes por descanso.",
            "Por la fatiga acumulada, tu plan ya usa menos volumen." if 'R33' in reglas else
            "Si cambió cómo dormís o tu nivel de estrés, actualizalo en la barra lateral: con menos de 6 horas o estrés alto, el plan baja el volumen.",
            reglas=reglas)


# --- Qué pasaría con otros datos ---

SUPONER = (r'que pasa\w*|pasaria|y si\b|si (?:entren\w*|duerm\w*|durm\w*|cambi\w*|fuera\w*|soy|quiero|quisiera|tuviera|tengo|paso|hago|voy|busco|puedo)'
           r'|cambi(?:o|ar|ara|aria)\b|compar\w*|(?:puedo|podria) (?:entrenar|ir)|quiero (?:entrenar|ir)')
OBJETIVOS_NOMBRADOS = {r'hipertrofia|(?:ganar|aumentar|mas) (?:masa|musculo)\w*': 'hipertrofia', r'(?:perder|perdida de|bajar) (?:de )?(?:grasa|peso)|adelgazar|definir': 'perdidagrasa',
                       r'(?:objetivo|ganar|mas|buscar?o?|por) (?:a )?fuerza|fuerza en (?:lugar|vez)': 'fuerza', r'mantener\w*|mantenimiento': 'mantenimiento'}


def _escenario(c):
    if not _dice(c, SUPONER):
        return None
    perfil, cambios = c.entradas['perfil'], {}
    if dias := _dice(c, rf'{UN_NUMERO} (?:dias?|veces)\b'):
        cambios['dias_disponibles'] = _numero(dias[1])
        if not 2 <= cambios['dias_disponibles'] <= 6:
            return _respuesta("El sistema arma planes de 2 a 6 días por semana.")
    if horas := _dice(c, rf'{UN_NUMERO}(?: (y media|5))? ?(?:h|hs|horas?)\b'):
        if _dice(c, r'dorm\w*|duerm\w*|durm\w*|sueno'):
            cambios['sueno'] = _numero(horas[1]) + (0.5 if horas[2] else 0.0)
            if not 4 <= cambios['sueno'] <= 10:
                return _respuesta("El sistema admite entre 4 y 10 horas de sueño por noche.")
    if estres := _dice(c, r'estres (?:\w+ )?(bajo|moderado|alto)\b'):
        cambios['estres'] = estres[1]
    if nivel := _dice(c, r'(principiante|intermedi|avanzad)'):
        cambios['experiencia'] = {'intermedi': 'intermedio', 'avanzad': 'avanzado'}.get(nivel[1], nivel[1])
    if actividad := _dice(c, r'actividad (?:\w+ )?(sedentari|liger|moderad|fuerte)|(sedentari)'):
        cambios['actividad'] = {'fuerte': 'fuerte'}.get(raiz := actividad[1] or actividad[2], raiz + 'o')
    for patron, objetivo in OBJETIVOS_NOMBRADOS.items():
        if _dice(c, rf'(?:{patron})\b'):
            cambios['objetivo'] = objetivo
            break
    if not cambios:
        return None
    nombre = enumerar([DATOS_DE_USUARIO[dato](valor) for dato, valor in cambios.items()])
    if all(perfil[dato] == valor for dato, valor in cambios.items()):
        return _respuesta(f"Tu plan ya está armado con eso: {nombre}.")

    escenario = armar_plan(**{**c.entradas, 'perfil': {**perfil, **cambios}})
    if escenario['bloqueos']:
        return _respuesta(f"Con ese cambio ({nombre}), el sistema no arma un plan, por seguridad.", *escenario['bloqueos'],
                          reglas=_reglas(escenario, 'Por qué no hay plan'))
    diferencias = comparar(c.plan, escenario)
    if not diferencias['cambian']:
        return _respuesta(f"Con ese cambio ({nombre}), el entrenamiento y las calorías quedan iguales.", _lista(diferencias['agrega']))
    return _respuesta(f"Con ese cambio ({nombre}), el plan quedaría así:",
                      _lista(f"**{dato}:** {antes} → {despues}" for dato, antes, despues in diferencias['cambian']),
                      "Tu plan no se modificó. Para usar este, cambiá el dato en la barra lateral y generalo de nuevo.",
                      reglas=[regla for regla, _ in diferencias['reglas']])


def _no_sabe(c):
    """Respuesta cuando ningún tema reconoce la pregunta, o cuando el sistema no tiene reglas sobre lo que se pregunta."""
    return _respuesta("No tengo una respuesta para eso. Puedo contestar sobre tu plan:", _lista(TEMAS_QUE_SABE),
                      "Si es por algo que sentís al entrenar o por tu salud, consultá con un profesional.")


def _sin_reglas(c):
    if _dice(c, r'ayun[oa]\w*|alcohol|cervezas?\b|vinos?\b|agua\b|hidratarme|calentamiento|calentar|caliento|entrada en calor|cardio|correr|estir\w*'):
        return _no_sabe(c)


def _saludo(c):
    if re.fullmatch(r'(?:hola|buenas|buen dia|buenas (?:tardes|noches)|que tal|ayuda|gracias|muchas gracias|genial|ok)(?: gracias)?', c.texto):
        return _respuesta("¡De nada!" if 'gracias' in c.texto else "¡Hola! Preguntame sobre tu plan:",
                          '' if 'gracias' in c.texto else _lista(TEMAS_QUE_SABE))


# Orden de los temas: responde el primero que reconoce la pregunta. Lo que puede ser un riesgo va adelante.
TEMAS_DE_SALUD = [_urgencia, _conducta_alimentaria, _alergia, _dolor, _enfermedad]
TEMAS = TEMAS_DE_SALUD + [
    _saludo, _regla, _suplemento, _sin_reglas, _escenario, _reemplazar_ejercicio, _reemplazar_alimento, _dia, _otro_esquema, _progresion, _descanso_entre_series, _ejercicio, _musculo, _alimento,
    _esquema, _macronutrientes, _calorias, _menu, _descanso, _rutina,
]

TEMAS_QUE_SABE = [
    "por qué te tocó este esquema, o qué cambiaría para recibir otro",
    "de dónde salen tus calorías, proteínas, carbohidratos y grasas",
    "con qué reemplazar un alimento del menú o un ejercicio",
    "cuándo subir el peso, la descarga y las repeticiones en reserva",
    "qué hacer cada día, y qué pasaría si cambiás los días, el sueño, el estrés o el objetivo",
]

# Palabras que se corrigen si vienen con un error de tipeo ("calorias", "progrecion")
VOCABULARIO = sorted(
    {p for patron, _ in NOMBRES_DE_ALIMENTOS for p in re.findall(r'[a-z]{5,}', patron.pattern)}
    | {p for _, e, _ in CATALOGO for p in _normalizar(e['nombre']).split() if len(p) > 4}
    | set('esquema rutina calorias proteina proteinas carbohidratos grasas desayuno almuerzo merienda reemplazo reemplazar cambiar '
          'progresion descarga reserva descanso series repeticiones dormir sueno estres fuerza fuerte musculo hipertrofia semana semanas '
          'ejercicio ejercicios entreno entrenar volumen desmayo desmaye mareo mareos rodilla hombro muneca espalda cintura dolor '
          'principiante intermedio avanzado objetivo mantenimiento alergia suplemento suplementos creatina torso pierna piernas '
          'cuando cuanto cuantos cuantas donde porque hacer comer pecho'.split()))


# Palabras bien escritas que se parecen a otra del vocabulario ("pesado" a "pescado", "fuera" a "fuerza")
SIN_CORREGIR = set('pesado pesada pesados pesadas hombre hombres fuera fueran caminar caminata semanal'.split())


def _corregir(texto):
    def palabra(p):
        conocida = len(p) < 5 or p in SIN_CORREGIR or {p, p + 's', p.removesuffix('s')} & set(VOCABULARIO)
        parecidas = [] if conocida else get_close_matches(p, VOCABULARIO, 1, 0.84)
        return parecidas[0] if parecidas else p
    return ' '.join(palabra(p) for p in texto.split())


def responder(pregunta, plan, entradas, otros=()):
    """Responde una pregunta sobre un plan sin bloqueos.

    entradas: los argumentos con los que se armó el plan (ver armar_plan)
    otros:    lista de (esquema, qué tendría que cambiar), como la que muestra la app
    Devuelve {'texto': Markdown, 'reglas': reglas en las que se apoya}.
    """
    texto = _normalizar(pregunta[:LARGO_MAXIMO])
    # Los temas de salud se buscan también en el texto original, por si una corrección tapara un síntoma
    for version, temas in [(texto, TEMAS_DE_SALUD), (_corregir(texto), TEMAS)]:
        consulta = Consulta(version, plan, entradas, otros)
        for tema in temas:
            if respuesta := tema(consulta):
                return respuesta
    return _no_sabe(consulta)


def sugerencias(plan):
    """Preguntas de ejemplo para este plan."""
    dias = len(plan['rutina']['sesiones'])
    preguntas = ["¿Por qué me tocó este esquema?", "¿De dónde salen mis calorías?", "¿Cuándo subo el peso?",
                 f"¿Qué pasa si entreno {dias - 1 if dias > 2 else dias + 1} días?"]
    if plan['menu']['opciones']:
        usados = {n for comida in plan['menu']['opciones'][0]['comidas'] for n in comida['gramos']}
        for clave, frase in [('pescado', 'la merluza'), ('lentejas', 'las lentejas'), ('avena', 'la avena')]:
            if ALIMENTOS[clave].nombre in usados:
                return [*preguntas, f"¿Con qué reemplazo {frase}?"]
    return preguntas
