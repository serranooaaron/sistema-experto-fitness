# engine/explicacion.py
# Módulo de explicación: registra cada disparo de regla con los hechos en los que se apoyó
# y, a partir de ese registro, reconstruye la cadena de cada conclusión del plan.
# No hay textos por perfil: si cambia una regla, cambia la explicación.

from collections import namedtuple

from experta import KnowledgeEngine

from utils.helpers import OBJETIVOS, RESTRICCIONES, numero_es_ar
from .facts import (
    AlertaSeguridad, AutorizacionMedica, BajoPeso, CondicionControlada, EsquemaBase, EstrategiaNutricional,
    EvaluacionFisica, FatigaAcumulada, IndicacionMenu, Justificacion, PerfilBiomecanico, PrescripcionEntrenamiento,
    PrescripcionNutricional, Progresion, Recomendacion, RestriccionNutricional, RestriccionSalud, Usuario,
)

# premisas: hechos que activaron la regla; campos: datos del Usuario que la regla mira
Disparo = namedtuple('Disparo', 'premisas campos conclusiones')


def _campos_de_usuario(condicion):
    """Datos del Usuario que aparecen en la condición de una regla, aunque estén anidados (OR, NOT, AND)."""
    if isinstance(condicion, Usuario):
        return [campo for campo in condicion if not Usuario.is_special(campo)]
    if isinstance(condicion, (list, tuple)):
        return [campo for parte in condicion for campo in _campos_de_usuario(parte)]
    return []


class MotorExplicable(KnowledgeEngine):
    """Motor de experta que además guarda, en orden, de qué hechos salió cada conclusión."""

    def reset(self, **kwargs):
        super().reset(**kwargs)
        self.disparos = []
        siguiente = self.agenda.get_next  # reset() crea una agenda nueva en cada corrida

        def registrar():
            activacion = siguiente()
            if activacion is not None:
                premisas = sorted(activacion.facts, key=lambda h: h.__factid__)
                self.disparos.append(Disparo(premisas, _campos_de_usuario(activacion.rule), []))
            return activacion

        self.agenda.get_next = registrar

    def declare(self, *hechos):
        if self.running:  # lo declara una regla, no quien carga los datos
            self.disparos[-1].conclusiones.extend(hechos)
        return super().declare(*hechos)

    def datos_cargados(self):
        """Textos de todos los datos de entrada, tal como aparecen en la explicación."""
        concluidos = {_clave(h) for d in self.disparos for h in d.conclusiones}
        return [texto for h in self.facts.values() if _clave(h) not in concluidos
                for texto in describir(h, h.keys())]


def _clave(hecho):
    """Identifica un hecho por su contenido: dos reglas pueden concluir lo mismo."""
    return type(hecho), frozenset((c, v) for c, v in hecho.items() if not hecho.is_special(c))


# --- Cómo se nombra cada hecho en la explicación ---

def _numero(valor):
    return numero_es_ar(valor, 0 if float(valor).is_integer() else 1)


ACTIVIDADES = {'sedentario': 'sedentaria', 'ligero': 'ligera', 'moderado': 'moderada', 'fuerte': 'fuerte'}

DATOS_DE_USUARIO = {
    'edad': lambda v: f"{v} años",
    'peso': lambda v: f"{_numero(v)} kg",
    'altura': lambda v: f"{v} cm",
    'actividad': lambda v: f"Actividad diaria {ACTIVIDADES[v]}",
    'experiencia': lambda v: f"Nivel {v}",
    'objetivo': lambda v: f"Objetivo: {OBJETIVOS[v].lower()}",
    'dias_disponibles': lambda v: f"{v} días por semana",
    'sueno': lambda v: f"{_numero(v)} h de sueño",
    'estres': lambda v: f"Estrés {v}",
}

VOLUMENES = {'bajo_adaptativo': 'bajo', 'moderado': 'moderado', 'alto': 'alto'}

ENFOQUES = {
    'deficit_hipocalorico': 'Déficit calórico',
    'superavit_hipercalorico': 'Superávit calórico',
    'mantenimiento_calorico': 'Mantenimiento calórico',
}

ENFOQUES_MENU = {
    'saciante': 'Platos que llenan con menos calorías',
    'energetico': 'Platos con más energía para entrenar',
}

PERFILES = {
    'restriccion_axial': 'Restricción lumbar',
    'restriccion_overhead': 'Restricción de hombro',
    'restriccion_rodilla': 'Restricción de rodilla',
    'restriccion_muneca': 'Restricción de muñeca',
}


def _describir_entrenamiento(h):
    if 'esquema' in h:
        return [f"{h['esquema']}: {h['series_por_grupo']} de {h['repeticiones']}"]
    return [f"Evitar {h['ejercicio_excluido']}"]


DESCRIPCIONES = {
    RestriccionSalud: lambda h: [RESTRICCIONES[h['tipo']]],
    RestriccionNutricional: lambda h: [RESTRICCIONES[h['tipo']]],
    AutorizacionMedica: lambda h: ['Autorización médica'],
    FatigaAcumulada: lambda h: ['Fatiga acumulada'],
    BajoPeso: lambda h: ['Bajo peso'],
    CondicionControlada: lambda h: ['Condición de salud controlada'],
    EvaluacionFisica: lambda h: [f"Capacidad de recuperación {h['capacidad_recuperacion']}"],
    PerfilBiomecanico: lambda h: [texto for campo, texto in PERFILES.items() if h.get(campo)],
    EsquemaBase: lambda h: [f"Esquema {h['tipo']} de volumen {VOLUMENES[h['volumen']]}"],
    EstrategiaNutricional: lambda h: [ENFOQUES[h['enfoque']]],
    PrescripcionEntrenamiento: _describir_entrenamiento,
    PrescripcionNutricional: lambda h: ['Pauta nutricional'],
    Progresion: lambda h: [f"Ciclo de {h['semanas']} semanas, a ritmo {h['ritmo']}"],
    IndicacionMenu: lambda h: [ENFOQUES_MENU[h['enfoque']] if h['accion'] == 'elegir' else
                               'No se muestra un menú' if h['accion'] == 'derivar' else 'Aviso para el menú'],
    AlertaSeguridad: lambda h: ['No se arma un plan'],
    Recomendacion: lambda h: ['Cuidado de salud' if h.get('tema') == 'salud' else 'Consejo de descanso'],
}


def describir(hecho, campos=()):
    """Textos de un hecho; del Usuario, solo los datos pedidos. Lo interno (VolumenAjustado) no se nombra."""
    if isinstance(hecho, Usuario):
        return [texto(hecho[campo]) for campo, texto in DATOS_DE_USUARIO.items() if campo in campos and campo in hecho]
    return DESCRIPCIONES.get(type(hecho), lambda h: [])(hecho)


# --- Reconstrucción de la cadena ---

GRUPOS = [
    ('Por qué no hay plan', lambda h: isinstance(h, AlertaSeguridad)),
    ('Plan de entrenamiento', lambda h: isinstance(h, PrescripcionEntrenamiento) and 'esquema' in h),
    ('Ejercicios reemplazados', lambda h: isinstance(h, PrescripcionEntrenamiento) and 'ejercicio_excluido' in h),
    ('Progresión', lambda h: isinstance(h, Progresion)),
    ('Nutrición', lambda h: isinstance(h, PrescripcionNutricional)),
    ('Menú de ejemplo', lambda h: isinstance(h, IndicacionMenu)),
    ('Cuidados y descanso', lambda h: isinstance(h, Recomendacion)),
]


def _cadena(disparos, objetivos):
    """Va hacia atrás desde las conclusiones buscadas y devuelve los pasos en el orden en que ocurrieron."""
    pasos = {}  # número de disparo → conclusiones que interesan de ese disparo
    pendientes, vistos = list(objetivos), set()
    while pendientes:
        hecho = pendientes.pop()
        if _clave(hecho) in vistos:
            continue
        vistos.add(_clave(hecho))
        for numero, disparo in enumerate(disparos):
            if any(_clave(c) == _clave(hecho) for c in disparo.conclusiones):
                pasos.setdefault(numero, []).append(hecho)
                pendientes.extend(disparo.premisas)

    cadena = []
    for numero in sorted(pasos):
        disparo = disparos[numero]
        justificacion = next(c for c in disparo.conclusiones if isinstance(c, Justificacion))
        cadena.append({
            'regla': justificacion['regla'],
            'motivo': justificacion['motivo'],
            'apoyo': [t for p in disparo.premisas for t in describir(p, disparo.campos)],
            'conclusion': [t for c in pasos[numero] for t in describir(c)],
        })
    return cadena


def texto_de_pasos(pasos):
    """La cadena como lista numerada en Markdown (la usan la sección de razonamiento y las consultas)."""
    return "\n".join(
        f"{i}. {' + '.join(paso['apoyo'])} → **{' · '.join(paso['conclusion'])}** ({paso['regla']})  \n"
        f"   {paso['motivo']}"
        for i, paso in enumerate(pasos, start=1))


def explicar(motor):
    """Después de correr el motor: lista de {'titulo', 'pasos'}, una por cada parte del plan que tenga conclusiones."""
    hechos = list(motor.facts.values())
    grupos = [{'titulo': titulo, 'pasos': _cadena(motor.disparos, [h for h in hechos if es_del_grupo(h)])}
              for titulo, es_del_grupo in GRUPOS]
    return [g for g in grupos if g['pasos']]
