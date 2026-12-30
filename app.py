#Interfaz, La aplicación web toma las entradas, evalúa el motor de inferencia y despliega las conclusiones junto con la traza de inferencia explicativa

# app.py

from datetime import date

import streamlit as st
import pandas as pd
from engine.facts import AutorizacionMedica, Usuario, RestriccionSalud, RestriccionNutricional
from engine.rules import CONDICIONES_CON_AUTORIZACION, MotorFitnessNutricion
from engine.alternativas import otros_esquemas
from engine.explicacion import explicar
from engine.calculations import calcular_metabolismo, objetivo_calorico
from engine.routine import enumerar, rutina_desde_hechos
from utils.helpers import OBJETIVOS, PREGUNTAS_SALUD
from utils.pdf_generator import generar_pdf, plan_desde_hechos


def mostrar_razonamiento(motor, hechos):
    """Cadena de cada conclusión y tabla con las reglas que se dispararon (RF-05 / Criterio 3)."""
    st.markdown("---")
    st.subheader("🔍 Cómo razonó el sistema")
    st.caption("Cada paso muestra en qué se apoyó el motor, qué concluyó y con qué regla. "
               "Una conclusión puede ser el punto de partida del paso siguiente.")
    for numero, grupo in enumerate(explicar(motor)):
        with st.expander(f"**{grupo['titulo']}**", expanded=numero == 0):
            st.markdown("\n".join(
                f"{i}. {' + '.join(paso['apoyo'])} → **{' · '.join(paso['conclusion'])}** ({paso['regla']})  \n"
                f"   {paso['motivo']}"
                for i, paso in enumerate(grupo['pasos'], start=1)))
    with st.expander("Traza completa: todas las reglas que se dispararon"):
        justificaciones = [h for h in hechos if 'regla' in h and 'motivo' in h]
        st.table(pd.DataFrame(justificaciones)[['regla', 'motivo']])


def mostrar_otros_esquemas(perfil, salud, autorizado):
    st.subheader("❓ ¿Por qué no me dio otro esquema?")
    st.caption("Con el resto de tus datos igual, esto es lo mínimo que tendría que cambiar para recibir cada uno. "
               "No es una meta: muestra qué mira el motor para decidir.")
    st.markdown("\n".join(
        f"- **{esquema}:** {enumerar(cambios) if cambios else 'no está disponible con tus respuestas de salud'}."
        for esquema, cambios in otros_esquemas(perfil, salud, autorizado)))


st.set_page_config(page_title="Sistema Experto - Entrenamiento & Nutrición", layout="wide")

st.title("🏋️‍♂️ Asistente Experto en Entrenamiento y Nutrición")
st.markdown("Sistema basado en reglas explicables para la prescripción biomecánica y nutricional personalizada.")

# Sidebar - Carga de Datos (RF-01, RF-02, RF-03, RF-04)
with st.sidebar:
    st.header("📋 Perfil del Usuario")
    edad = st.number_input("Edad", min_value=18, max_value=80, value=25)
    sexo = st.selectbox("Sexo Biológico", ["Masculino", "Femenino"])
    peso = st.number_input("Peso (kg)", min_value=40.0, max_value=200.0, value=70.0)
    altura = st.number_input("Altura (cm)", min_value=120, max_value=220, value=170)
    
    actividad = st.selectbox(
        "Nivel de Actividad Diaria",
        ["sedentario", "ligero", "moderado", "fuerte"]
    )
    
    experiencia = st.selectbox(
        "Nivel de Experiencia",
        ["principiante", "intermedio", "avanzado"]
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

if st.button("🚀 Generar Plan Personalizado"):
    if ninguna and condiciones:
        st.error("Marcaste «Ninguna de las anteriores» junto con otra opción. Revisá tus respuestas de salud.")
        st.stop()
    if not ninguna and not condiciones:
        st.error("Falta responder las preguntas de salud. Si no te pasa nada de la lista, marcá «Ninguna de las anteriores».")
        st.stop()

    # 1. Inicializar y Ejecutar Motor de Inferencia (Experta)
    engine = MotorFitnessNutricion()
    engine.reset()
    
    # Declarar hechos iniciales
    perfil = dict(edad=edad, peso=peso, altura=altura, sexo=sexo, actividad=actividad, experiencia=experiencia,
                  objetivo=objetivo, dias_disponibles=dias, sueno=sueno, estres=estres)
    engine.declare(Usuario(**perfil))

    molestias = {'lesion_lumbar_grave': lesion_lumbar_grave, 'dolor_lumbar': lesion_lumbar,
                 'molestia_hombro': molestia_hombro, 'molestia_rodilla': molestia_rodilla,
                 'molestia_muneca': molestia_muneca}
    salud = [tipo for tipo, marcada in molestias.items() if marcada] + condiciones
    for tipo in salud:
        engine.declare(RestriccionSalud(tipo=tipo))
    if autorizado:
        engine.declare(AutorizacionMedica())

    if celiaquia:
        engine.declare(RestriccionNutricional(tipo='celiaquia'))
    if vegetarianismo:
        engine.declare(RestriccionNutricional(tipo='vegetarianismo'))
    if veganismo:
        engine.declare(RestriccionNutricional(tipo='veganismo'))
    if lactosa:
        engine.declare(RestriccionNutricional(tipo='lactosa'))
        
    engine.run()
    
    # 2. Procesar Resultados de la Memoria de Trabajo
    hechos = list(engine.facts.values())
    
    # Verificar si hubo un Bloqueo Preventivo de Seguridad (RF-06 / Criterio 5)
    alertas = [h for h in hechos if h.get('tipo') == 'bloqueo_preventivo']
    
    if alertas:
        st.error(f"⛔ **BLOQUEO PREVENTIVO DE SEGURIDAD**")
        for alerta in alertas:
            st.warning(alerta['mensaje'])
        st.info("No armamos un plan con estos datos. Consultá con un profesional de la salud antes de iniciar una rutina.")
        mostrar_razonamiento(engine, hechos)
    else:
        # 3. Calcular calorías y macros con el objetivo que admitió el motor
        metabolismo = calcular_metabolismo(edad, peso, altura, sexo, actividad, objetivo_calorico(objetivo, hechos))

        esquemas = [h for h in hechos if 'esquema' in h]
        pautas_nut = [h['pauta'] for h in hechos if 'pauta' in h]
        faltantes = []
        if not esquemas:
            faltantes.append("plan de entrenamiento")
        if not pautas_nut:
            faltantes.append("pauta nutricional")

        if faltantes:
            st.warning(
                f"⚠️ **Plan incompleto:** el motor no tiene reglas para generar {' ni '.join(faltantes)} "
                "con este perfil. Revisá los datos ingresados o consultá a un profesional."
            )
        else:
            st.success("✅ Plan Generado con Éxito")

        rutina = rutina_desde_hechos(hechos, dias, experiencia)
        usuario = dict(edad=edad, sexo=sexo, peso=peso, altura=altura, actividad=actividad,
                       experiencia=experiencia, objetivo=objetivo, dias=dias, sueno=sueno, estres=estres,
                       autorizado=autorizado)
        pdf = generar_pdf(plan_desde_hechos(usuario, hechos, metabolismo, rutina, date.today().strftime('%d/%m/%Y')))
        # on_click="ignore": descargar no vuelve a ejecutar la app, así el plan sigue en pantalla
        st.download_button("📄 Descargar plan en PDF", data=pdf, file_name="plan-entrenamiento-nutricion.pdf",
                           mime="application/pdf", on_click="ignore")
        
        cuidados = [h['texto'] for h in hechos if h.get('tema') == 'salud']
        if cuidados:
            st.subheader("❤️‍🩹 Cuidados para tu salud")
            for texto in cuidados:
                st.warning(texto)

        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📊 Pauta Nutricional & Metabólica")
            st.metric("Calorías Objetivo", f"{metabolismo['calorias_target']} kcal")
            
            c1, c2, c3 = st.columns(3)
            c1.metric("Proteínas", f"{metabolismo['proteinas_g']} g")
            c2.metric("Carbohidratos", f"{metabolismo['carbos_g']} g")
            c3.metric("Grasas", f"{metabolismo['grasas_g']} g")
            
            for nota in metabolismo['notas']:
                st.caption(f"ℹ️ {nota}")

            if pautas_nut:
                st.markdown("**Indicaciones Nutricionales Especiales:**")
                for p in pautas_nut:
                    st.write(f"- {p}")

        with col2:
            st.subheader("🏋️‍♂️ Plan de Entrenamiento")
            if esquemas:
                e = esquemas[0]
                st.write(f"**Esquema:** {e['esquema']}")
                st.write(f"**Volumen:** {e['series_por_grupo']} | {e['repeticiones']}")
                st.write(f"**Descanso:** {e['descanso']}")
            
            reemplazos = [h for h in hechos if 'ejercicio_excluido' in h]
            if reemplazos:
                st.markdown("**🚫 Adaptaciones Biomecánicas (Exclusiones):**")
                for r in reemplazos:
                    st.write(f"- ~~{r['ejercicio_excluido']}~~ ➡️ **Reemplazo:** {r['ejercicio_reemplazo']}")

        recomendaciones = [h['texto'] for h in hechos if type(h).__name__ == 'Recomendacion' and h.get('tema') != 'salud']
        if recomendaciones:
            st.markdown("---")
            st.subheader("😴 Descanso y recuperación")
            for texto in recomendaciones:
                st.info(texto)

        # Rutina concreta de cada día, armada con el catálogo de ejercicios
        if rutina:
            st.markdown("---")
            st.subheader("📅 Rutina semanal")
            st.caption("Ejercicios elegidos según el esquema, tu experiencia y tus restricciones. "
                       "Si una lesión obliga a cambiar un ejercicio, la columna Adaptación dice cuál reemplaza y por qué.")
            for nota in rutina['notas']:
                st.info(nota)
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

        # 4. Explicar el plan: cadena de reglas y qué haría falta para otro esquema
        mostrar_razonamiento(engine, hechos)
        if esquemas:
            mostrar_otros_esquemas(perfil, salud, autorizado)
