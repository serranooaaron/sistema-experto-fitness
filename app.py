#Interfaz, La aplicación web toma las entradas, evalúa el motor de inferencia y despliega las conclusiones junto con la traza de inferencia explicativa

# app.py

from datetime import date

import streamlit as st
import pandas as pd
from recarga import descartar_modulos_viejos

descartar_modulos_viejos()  # tiene que ir antes de importar engine y utils

from engine.alternativas import otros_esquemas
from engine.comparacion import comparar, detalles
from engine.consultas import LARGO_MAXIMO, responder, sugerencias
from engine.explicacion import texto_de_pasos
from engine.plan import armar_plan
from engine.routine import enumerar
from engine.rules import CONDICIONES_CON_AUTORIZACION
from utils.helpers import AVISO_MENU, OBJETIVOS, PREGUNTAS_SALUD, numero_es_ar
from utils.pdf_generator import generar_pdf

# Datos que se pueden cambiar al comparar: nombre, valores posibles y cómo se muestran
ESCENARIOS = {
    'dias_disponibles': ('Días por semana', [2, 3, 4, 5, 6], lambda v: f"{v} días"),
    'objetivo': ('Objetivo', list(OBJETIVOS), OBJETIVOS.get),
    'sueno': ('Horas de sueño', [4 + n / 2 for n in range(13)], lambda v: f"{numero_es_ar(v, 1)} h"),
    'estres': ('Nivel de estrés', ['bajo', 'moderado', 'alto'], str.capitalize),
    'actividad': ('Actividad diaria', ['sedentario', 'ligero', 'moderado', 'fuerte'], str.capitalize),
    'experiencia': ('Experiencia', ['principiante', 'intermedio', 'avanzado'], str.capitalize),
}


CONSULTAS_VISIBLES = 5  # las últimas preguntas que quedan en pantalla


def lista(textos):
    return "\n".join(f"- {texto}" for texto in textos)


def mostrar_bloqueo(plan):
    """Bloqueo preventivo de seguridad (RF-06 / Criterio 5)."""
    st.error("⛔ **BLOQUEO PREVENTIVO DE SEGURIDAD**")
    for mensaje in plan['bloqueos']:
        st.warning(mensaje)
    st.info("No armamos un plan con estos datos. Consultá con un profesional de la salud antes de iniciar una rutina.")
    mostrar_razonamiento(plan)


def mostrar_plan(plan, pdf):
    if plan['faltantes']:
        st.warning(
            f"⚠️ **Plan incompleto:** el motor no tiene reglas para generar {' ni '.join(plan['faltantes'])} "
            "con este perfil. Revisá los datos ingresados o consultá a un profesional."
        )
    else:
        st.success("✅ Plan Generado con Éxito")

    # on_click="ignore": descargar no vuelve a ejecutar la app
    st.download_button("📄 Descargar plan en PDF", data=pdf, file_name="plan-entrenamiento-nutricion.pdf",
                       mime="application/pdf", on_click="ignore")

    if plan['cuidados']:
        st.subheader("❤️‍🩹 Cuidados para tu salud")
        for texto in plan['cuidados']:
            st.warning(texto)

    col1, col2 = st.columns(2)

    with col1:
        metabolismo = plan['metabolismo']
        st.subheader("📊 Pauta Nutricional & Metabólica")
        st.metric("Calorías Objetivo", f"{metabolismo['calorias_target']} kcal")

        c1, c2, c3 = st.columns(3)
        c1.metric("Proteínas", f"{metabolismo['proteinas_g']} g")
        c2.metric("Carbohidratos", f"{metabolismo['carbos_g']} g")
        c3.metric("Grasas", f"{metabolismo['grasas_g']} g")

        for nota in metabolismo['notas']:
            st.caption(f"ℹ️ {nota}")

        if plan['pautas']:
            st.markdown("**Indicaciones Nutricionales Especiales:**")
            st.markdown(lista(plan['pautas']))

    with col2:
        st.subheader("🏋️‍♂️ Plan de Entrenamiento")
        if plan['esquema']:
            e = plan['esquema']
            st.write(f"**Esquema:** {e['esquema']}")
            st.write(f"**Volumen:** {e['series_por_grupo']} | {e['repeticiones']}")
            st.write(f"**Descanso:** {e['descanso']}")

        if plan['exclusiones']:
            st.markdown("**🚫 Adaptaciones Biomecánicas (Exclusiones):**")
            st.markdown(lista(f"~~{excluido}~~ ➡️ **Reemplazo:** {reemplazo}"
                              for excluido, reemplazo in plan['exclusiones']))

    mostrar_menu(plan['menu'])

    if plan['recomendaciones']:
        st.markdown("---")
        st.subheader("😴 Descanso y recuperación")
        for texto in plan['recomendaciones']:
            st.info(texto)

    if plan['rutina']:
        st.markdown("---")
        st.subheader("📅 Rutina semanal")
        st.caption("Ejercicios elegidos según el esquema, tu experiencia y tus restricciones. "
                   "Si una lesión obliga a cambiar un ejercicio, la columna Adaptación dice cuál reemplaza y por qué.")
        for nota in plan['rutina']['notas']:
            st.info(nota)
        mostrar_sesiones(plan['rutina'])

    if plan['progresion']:
        mostrar_progresion(plan['progresion'])


def mostrar_progresion(progresion):
    st.markdown("---")
    st.subheader("📈 Progresión del ciclo")
    st.caption("Qué buscar cada semana en los ejercicios con peso. «En reserva» son las repeticiones que todavía "
               "podrías hacer al terminar la serie: no hace falta llegar al límite.")
    tabla = pd.DataFrame(progresion['semanas']).drop(columns='descarga').set_index('semana')
    tabla.index.name = None
    st.table(tabla.rename(columns={'series': 'Series', 'repeticiones': 'Reps', 'reserva': 'En reserva'},
                          index=lambda semana: f"Semana {semana}"))
    st.markdown("\n".join(f"{i}. {paso}" for i, paso in enumerate(progresion['pasos'], start=1)))


def mostrar_menu(menu):
    st.markdown("---")
    st.subheader("🍽️ Menú de ejemplo")
    if menu['derivacion']:
        for texto in menu['derivacion']:
            st.info(texto)
        return
    st.markdown(menu['enfoque'])
    st.caption(AVISO_MENU)
    for nota in menu['notas']:
        st.info(nota)
    for pestania, opcion in zip(st.tabs([o['titulo'] for o in menu['opciones']]), menu['opciones']):
        with pestania:
            for nota in opcion['notas']:
                st.info(nota)
            # De a dos por fila: en el celular quedan en el orden del día
            for i in range(0, len(opcion['comidas']), 2):
                for columna, comida in zip(st.columns(2), opcion['comidas'][i:i + 2]):
                    columna.markdown(f"**{comida['nombre']}: {comida['plato']}**  \n"
                                     f"{comida['calorias']} kcal · {comida['proteinas']} g de proteínas\n"
                                     + lista(f"{alimento}: **{porcion}**" for alimento, porcion in comida['alimentos']))
                    columna.caption(comida['preparacion'])
            st.caption(opcion['resumen'])


def mostrar_sesiones(rutina):
    """Una pestaña por día, con los ejercicios del catálogo."""
    pestanias = st.tabs([s['titulo'] for s in rutina['sesiones']])
    for pestania, sesion in zip(pestanias, rutina['sesiones']):
        with pestania:
            # Series y descanso son iguales en todo el día: van una vez arriba y la tabla
            # queda con tres columnas, legible también en el celular.
            primero = sesion['ejercicios'][0]
            st.markdown(f"**{primero['series']} por ejercicio** · descanso de {primero['descanso']}")
            columnas = ['ejercicio', 'repeticiones']
            if any(e['nota'] for e in sesion['ejercicios']):
                columnas.append('nota')
            tabla = pd.DataFrame(sesion['ejercicios'])[columnas].rename(columns={
                'ejercicio': 'Ejercicio', 'repeticiones': 'Repeticiones', 'nota': 'Adaptación',
            })
            tabla.index = range(1, len(tabla) + 1)
            st.table(tabla)


def mostrar_comparacion(plan, entradas, otros):
    """Cambia un solo dato del plan generado y muestra qué diferencias produce."""
    st.markdown("---")
    st.subheader("⚖️ Comparar con otro escenario")
    st.caption("Cambiá un dato y mirá qué pasaría con el plan. El tuyo no se modifica.")
    perfil = entradas['perfil']
    col1, col2 = st.columns(2)
    dato = col1.selectbox("Qué querés cambiar", list(ESCENARIOS), index=None, key="comparar_dato",
                          format_func=lambda d: ESCENARIOS[d][0], placeholder="Elegí un dato")
    if dato is None:
        return
    _, valores, mostrar = ESCENARIOS[dato]
    valor = col2.selectbox("Cambiar a", [v for v in valores if v != perfil[dato]], index=None, key=f"comparar_{dato}",
                           format_func=mostrar, placeholder="Elegí el valor nuevo")
    if valor is None:
        return

    escenario = armar_plan(**{**entradas, 'perfil': {**perfil, dato: valor}})
    if escenario['bloqueos']:
        st.error("Por seguridad, el sistema no arma un plan en ese escenario.")
        for mensaje in escenario['bloqueos']:
            st.warning(mensaje)
        return

    diferencias = comparar(plan, escenario)
    columnas = [f"Tu plan: {mostrar(perfil[dato])}", f"Con: {mostrar(valor)}"]
    if diferencias['cambian']:
        st.table(pd.DataFrame([fila[1:] for fila in diferencias['cambian']], columns=columnas,
                              index=[fila[0] for fila in diferencias['cambian']]))
        if diferencias['iguales']:
            st.caption(f"Queda igual: {enumerar(diferencias['iguales']).lower()}.")
    else:
        st.info("Con ese cambio, el entrenamiento y las calorías quedan iguales.")

    for titulo, textos in detalles(diferencias):
        st.markdown(f"**{titulo}:**")
        st.markdown(lista(textos))
    if any(dato in ('Esquema', 'Días de entrenamiento') for dato, _, _ in diferencias['cambian']):
        with st.expander("Ver la rutina de este escenario"):
            mostrar_sesiones(escenario['rutina'])
    comparacion = {**diferencias, 'columnas': columnas, 'detalles': detalles(diferencias)}
    st.download_button("📄 Descargar el plan con esta comparación", data=generar_pdf(plan, otros, comparacion),
                       file_name="plan-con-comparacion.pdf", mime="application/pdf", on_click="ignore")


@st.fragment  # una pregunta actualiza solo esta sección, no toda la página
def mostrar_consultas(generado):
    """Preguntas escritas sobre el plan. Las respuestas salen de engine/consultas.py, no de un modelo generativo."""
    plan, entradas = generado['plan'], generado['entradas']
    historial = generado.setdefault('consultas', [])

    def preguntar(clave):
        pregunta = (st.session_state[clave] or '').strip()
        if clave == 'sugerencia':
            st.session_state[clave] = None  # queda libre para volver a tocarla
        if pregunta:
            historial.append((pregunta, responder(pregunta, plan, entradas, generado['otros'])))

    st.markdown("---")
    st.subheader("💬 Preguntale a tu plan")
    st.caption("Responde con las reglas del sistema y los datos de tu plan. No es una inteligencia artificial que redacta: "
               "si no sabe algo, te lo dice. Tus preguntas no se guardan.")
    for pregunta, respuesta in historial[-CONSULTAS_VISIBLES:]:
        with st.chat_message("user", avatar="🙋"):
            st.text(pregunta)
        with st.chat_message("assistant", avatar="🏋️"):
            st.markdown(respuesta['texto'])
            if respuesta['reglas']:
                st.caption(f"Reglas: {enumerar(respuesta['reglas'])}")
    st.pills("Preguntas de ejemplo", sugerencias(plan), key="sugerencia", on_change=preguntar, args=("sugerencia",))
    with st.container():  # dentro de un contenedor queda en su lugar; suelto se pega al pie de la página
        st.chat_input("Escribí tu pregunta", key="pregunta", max_chars=LARGO_MAXIMO, on_submit=preguntar, args=("pregunta",))


def mostrar_razonamiento(plan):
    """Cadena de cada conclusión y tabla con las reglas que se dispararon (RF-05 / Criterio 3)."""
    st.markdown("---")
    st.subheader("🔍 Cómo razonó el sistema")
    st.caption("Cada paso muestra en qué se apoyó el motor, qué concluyó y con qué regla. "
               "Una conclusión puede ser el punto de partida del paso siguiente.")
    for numero, grupo in enumerate(plan['explicacion']):
        with st.expander(f"**{grupo['titulo']}**", expanded=numero == 0):
            st.markdown(texto_de_pasos(grupo['pasos']))
    with st.expander("Traza completa: todas las reglas que se dispararon"):
        st.table(pd.DataFrame(plan['traza'], columns=['regla', 'motivo']))


def mostrar_otros_esquemas(otros):
    st.subheader("❓ ¿Por qué no me dio otro esquema?")
    st.caption("Con el resto de tus datos igual, esto es lo mínimo que tendría que cambiar para recibir cada uno. "
               "No es una meta: muestra qué mira el motor para decidir.")
    st.markdown(lista(f"**{esquema}:** {texto}" for esquema, texto in otros))


st.set_page_config(page_title="Sistema Experto - Entrenamiento & Nutrición", layout="wide")

st.title("🏋️‍♂️ Asistente Experto en Entrenamiento y Nutrición")
st.markdown("Sistema basado en reglas explicables para la prescripción biomecánica y nutricional personalizada.")

# Sidebar - Carga de Datos (RF-01, RF-02, RF-03, RF-04)
with st.sidebar:
    st.header("📋 Perfil del Usuario")
    edad = st.number_input("Edad", min_value=18, max_value=80, value=25)
    sexo = st.selectbox("Sexo Biológico", ["Masculino", "Femenino"])
    peso = st.number_input("Peso (kg)", min_value=40.0, max_value=200.0, value=70.0, step=0.5, format="%.1f")
    altura = st.number_input("Altura (cm)", min_value=120, max_value=220, value=170)
    
    actividad = st.selectbox(
        "Nivel de Actividad Diaria",
        ["sedentario", "ligero", "moderado", "fuerte"]
    )
    
    experiencia = st.selectbox(
        "Nivel de Experiencia",
        ["principiante", "intermedio", "avanzado"],
        key="experiencia",
    )
    
    objetivo = st.selectbox(
        "Objetivo Principal",
        list(OBJETIVOS),
        format_func=OBJETIVOS.get,
    )
    
    dias = st.slider("Días disponibles por semana", 2, 6, 3)

    st.subheader("😴 Descanso")
    sueno = st.slider("Horas de sueño por noche", 4.0, 10.0, 7.0, step=0.5, format="%.1f h")
    estres = st.select_slider("Nivel de estrés", options=["bajo", "moderado", "alto"], value="moderado",
                              help="Con menos de 6 horas de sueño o estrés alto, el plan baja el volumen.")
    
    st.subheader("🩺 Restricciones de Salud")
    lesion_lumbar = st.checkbox("Dolor / Lesión Lumbar")
    lesion_lumbar_grave = st.checkbox("Lesión Lumbar Grave (Hernia/Diagnóstico Clínico)", key="lesion_lumbar_grave")
    molestia_hombro = st.checkbox("Molestia en Hombro")
    molestia_rodilla = st.checkbox("Molestia en Rodilla")
    molestia_muneca = st.checkbox("Molestia en Muñeca")
    
    st.subheader("🥗 Restricciones Alimentarias")
    celiaquia = st.checkbox("Celiaquía (Sin TACC)")
    vegetarianismo = st.checkbox("Vegetarianismo")
    veganismo = st.checkbox("Veganismo", help="Sin ningún alimento de origen animal. Incluye las pautas vegetarianas.")
    lactosa = st.checkbox("Intolerancia a la Lactosa")

# Cuestionario de salud: sin responderlo no se genera ningún plan
st.subheader("🩺 Antes de empezar: tu salud")
st.markdown("Marcá todo lo que te pase o te hayan diagnosticado. "
            "Incluí también lo que tengas controlado con medicación. "
            "Tus respuestas se usan solo para armar este plan y no se guardan.")
preguntas = [(tipo, texto) for tipo, texto in PREGUNTAS_SALUD.items() if tipo != 'embarazo' or sexo == "Femenino"]
mitad = (len(preguntas) + 1) // 2
condiciones = []
for columna, grupo in zip(st.columns(2), (preguntas[:mitad], preguntas[mitad:])):
    with columna:
        for tipo, texto in grupo:
            if st.checkbox(texto, key=tipo):
                condiciones.append(tipo)
ninguna = st.checkbox("**Ninguna de las anteriores**", key="ninguna")

autorizado = False
if lesion_lumbar_grave or any(tipo in CONDICIONES_CON_AUTORIZACION for tipo in condiciones):
    st.caption("Para lo que marcaste hace falta que un profesional de la salud te autorice a entrenar. "
               "Con la autorización, el plan usa menos series y cargas más livianas.")
    autorizado = st.checkbox("Tengo autorización para entrenar", key="autorizado")

molestias = {'lesion_lumbar_grave': lesion_lumbar_grave, 'dolor_lumbar': lesion_lumbar,
             'molestia_hombro': molestia_hombro, 'molestia_rodilla': molestia_rodilla,
             'molestia_muneca': molestia_muneca}
alimentarias = {'celiaquia': celiaquia, 'vegetarianismo': vegetarianismo, 'veganismo': veganismo, 'lactosa': lactosa}
entradas = {
    'perfil': dict(edad=edad, peso=peso, altura=altura, sexo=sexo, actividad=actividad, experiencia=experiencia,
                   objetivo=objetivo, dias_disponibles=dias, sueno=sueno, estres=estres),
    'salud': [tipo for tipo, marcada in molestias.items() if marcada] + condiciones,
    'nutricion': [tipo for tipo, marcada in alimentarias.items() if marcada],
    'autorizado': autorizado,
}

if st.button("🚀 Generar Plan Personalizado"):
    st.session_state.pop('generado', None)
    if ninguna and condiciones:
        st.error("Marcaste «Ninguna de las anteriores» junto con otra opción. Revisá tus respuestas de salud.")
        st.stop()
    if not ninguna and not condiciones:
        st.error("Falta responder las preguntas de salud. Si no te pasa nada de la lista, marcá «Ninguna de las anteriores».")
        st.stop()

    plan = armar_plan(**entradas, fecha=date.today().strftime('%d/%m/%Y'))
    generado = {'entradas': entradas, 'plan': plan}
    if not plan['bloqueos']:
        generado['otros'] = [
            (esquema, f"{enumerar(cambios) if cambios else 'no está disponible con tus respuestas de salud'}.")
            for esquema, cambios in otros_esquemas(entradas['perfil'], entradas['salud'], autorizado)]
        generado['pdf'] = generar_pdf(plan, generado['otros'])
    st.session_state['generado'] = generado

# El plan queda guardado en la sesión: tocar el formulario o comparar no lo borra de la pantalla
generado = st.session_state.get('generado')
if generado:
    del_plan, plan = generado['entradas'], generado['plan']
    if any(del_plan[campo] != entradas[campo] for campo in ('salud', 'autorizado')):
        # Un plan armado con otras respuestas de salud puede no ser seguro: no se muestra
        st.warning("Cambiaste tus respuestas de salud. Generá el plan de nuevo para que las tenga en cuenta.")
        st.stop()
    if del_plan != entradas:
        st.warning("Cambiaste datos después de generar este plan. Volvé a generarlo para actualizarlo.")

    if plan['bloqueos']:
        mostrar_bloqueo(plan)
    else:
        mostrar_plan(plan, generado['pdf'])
        mostrar_consultas(generado)
        mostrar_comparacion(plan, del_plan, generado['otros'])
        mostrar_razonamiento(plan)
        mostrar_otros_esquemas(generado['otros'])
