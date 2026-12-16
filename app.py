#Interfaz, La aplicación web toma las entradas, evalúa el motor de inferencia y despliega las conclusiones junto con la traza de inferencia explicativa

# app.py

from datetime import date

import streamlit as st
import pandas as pd
from engine.facts import Usuario, RestriccionSalud, RestriccionNutricional
from engine.rules import MotorFitnessNutricion
from engine.calculations import calcular_metabolismo
from engine.routine import rutina_desde_hechos
from utils.helpers import OBJETIVOS
from utils.pdf_generator import generar_pdf, plan_desde_hechos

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
    lesion_lumbar_grave = st.checkbox("Lesión Lumbar Grave (Hernia/Diagnóstico Clínico)")
    molestia_hombro = st.checkbox("Molestia en Hombro")
    molestia_rodilla = st.checkbox("Molestia en Rodilla")
    molestia_muneca = st.checkbox("Molestia en Muñeca")
    
    st.subheader("🥗 Restricciones Alimentarias")
    celiaquia = st.checkbox("Celiaquía (Sin TACC)")
    vegetarianismo = st.checkbox("Vegetarianismo")
    veganismo = st.checkbox("Veganismo", help="Sin ningún alimento de origen animal. Incluye las pautas vegetarianas.")
    lactosa = st.checkbox("Intolerancia a la Lactosa")

if st.button("🚀 Generar Plan Personalizado"):
    # 1. Ejecutar Cálculos Metabólicos Base
    metabolismo = calcular_metabolismo(edad, peso, altura, sexo, actividad, objetivo)
    
    # 2. Inicializar y Ejecutar Motor de Inferencia (Experta)
    engine = MotorFitnessNutricion()
    engine.reset()
    
    # Declarar hechos iniciales
    engine.declare(Usuario(
        edad=edad, peso=peso, altura=altura, sexo=sexo,
        actividad=actividad,  # Variable agregada para que el motor evalúe correctamente
        experiencia=experiencia, objetivo=objetivo, dias_disponibles=dias,
        sueno=sueno, estres=estres,
    ))
    
    if lesion_lumbar_grave:
        engine.declare(RestriccionSalud(tipo='lesion_lumbar_grave'))
    if lesion_lumbar:
        engine.declare(RestriccionSalud(tipo='dolor_lumbar'))
    if molestia_hombro:
        engine.declare(RestriccionSalud(tipo='molestia_hombro'))
    if molestia_rodilla:
        engine.declare(RestriccionSalud(tipo='molestia_rodilla'))
    if molestia_muneca:
        engine.declare(RestriccionSalud(tipo='molestia_muneca'))
        
    if celiaquia:
        engine.declare(RestriccionNutricional(tipo='celiaquia'))
    if vegetarianismo:
        engine.declare(RestriccionNutricional(tipo='vegetarianismo'))
    if veganismo:
        engine.declare(RestriccionNutricional(tipo='veganismo'))
    if lactosa:
        engine.declare(RestriccionNutricional(tipo='lactosa'))
        
    engine.run()
    
    # 3. Procesar Resultados de la Memoria de Trabajo
    hechos = list(engine.facts.values())
    
    # Verificar si hubo un Bloqueo Preventivo de Seguridad (RF-06 / Criterio 5)
    alertas = [h for h in hechos if h.get('tipo') == 'bloqueo_preventivo']
    
    if alertas:
        st.error(f"⛔ **BLOQUEO PREVENTIVO DE SEGURIDAD**")
        st.warning(alertas[0]['mensaje'])
        st.info("Por favor, consulte con un profesional médico o kinesiólogo antes de iniciar una rutina.")
    else:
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
                       experiencia=experiencia, objetivo=objetivo, dias=dias, sueno=sueno, estres=estres)
        pdf = generar_pdf(plan_desde_hechos(usuario, hechos, metabolismo, rutina, date.today().strftime('%d/%m/%Y')))
        # on_click="ignore": descargar no vuelve a ejecutar la app, así el plan sigue en pantalla
        st.download_button("📄 Descargar plan en PDF", data=pdf, file_name="plan-entrenamiento-nutricion.pdf",
                           mime="application/pdf", on_click="ignore")
        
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

        recomendaciones = [h['texto'] for h in hechos if type(h).__name__ == 'Recomendacion']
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

        # 4. Mostrar Traza de Inferencia Explicativa (RF-05 / Criterio 3)
        st.markdown("---")
        st.subheader("🔍 Traza de Inferencia (Explicabilidad del Motor Expert)")
        st.caption("A continuación se detallan las reglas lógicas disparadas que justifican la recomendación emitida:")
        
        justificaciones = [h for h in hechos if 'regla' in h and 'motivo' in h]
        df_traza = pd.DataFrame(justificaciones)[['regla', 'motivo']]
        st.table(df_traza)