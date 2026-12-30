# Asistente Experto en Entrenamiento y Nutrición

**Materia:** Análisis de Datos II  
**Universidad de la Ciudad de Buenos Aires - 2026**

* **Grupo Autor (Proveedor):** G
* **Grupo Cliente:** H

**App publicada:** [se-fitness.streamlit.app](https://se-fitness.streamlit.app)

---

## Descripción del Sistema
Este proyecto es un sistema experto basado en reglas lógicas diseñado para la prescripción personalizada de rutinas de entrenamiento y pautas nutricionales. El motor de inferencia está desarrollado en Python utilizando la librería `experta` (basada en encadenamiento hacia adelante), y la interfaz gráfica está construida con `streamlit`.

Antes de armar el plan, un cuestionario de salud decide si corresponde generarlo, adaptarlo o derivar a un profesional. El sistema evalúa el perfil biométrico, nivel de experiencia, disponibilidad horaria, descanso (horas de sueño y estrés) y restricciones de salud o alimentarias del usuario para:
1. Calcular el gasto metabólico y requerimientos de macronutrientes.
2. Determinar la capacidad de recuperación física.
3. Asignar esquemas de entrenamiento biomecánicamente seguros y armar la rutina de cada día, reemplazando los ejercicios que una lesión desaconseja.
4. Explicar cada decisión: de qué datos y reglas salió cada parte del plan, y qué tendría que cambiar para recibir otro esquema.
5. Proponer un menú de ejemplo de un día, con porciones para esas calorías y macronutrientes.
6. Comparar el plan con otro escenario, cambiando un dato.
7. Responder preguntas escritas sobre el plan, con las mismas reglas y sin inteligencia artificial generativa.
8. Exportar el plan completo a PDF.

## Requisitos y Versión
* **Python:** 3.14 o 3.15, las dos versiones en las que el CI corre las pruebas. Las dependencias fijadas en `requirements.txt` (pandas 3.1, numpy 2.5) no instalan en versiones viejas. El parche de compatibilidad de experta, en `engine/__init__.py`, se aplica solo.

## Instalación y Ejecución reproducibles

1. **Clonar el repositorio y acceder a la carpeta:**
   ```bash
   git clone https://github.com/Gerago157/sistema_experto_fitness_nutricion.git
   cd sistema_experto_fitness_nutricion
   ```

2. **Instalar las dependencias fijadas:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Ejecutar la aplicación (Interfaz de Usuario):**
   ```bash
   streamlit run app.py
   ```

4. **Ejecutar los casos de prueba:**
   ```bash
   python -m unittest discover -s tests -v
   ```
   Las pruebas usan solo la biblioteca estándar (`unittest`). Cubren los bloqueos de seguridad, cada esquema de entrenamiento, la rutina semanal, el PDF, las preguntas sobre el plan, las combinaciones de restricciones alimentarias y los cálculos metabólicos. Además recorren todas las combinaciones de la interfaz para comprobar que ningún perfil queda sin rutina o sin pauta nutricional, y que ninguna rutina incluye un ejercicio que su lesión excluye. Tardan alrededor de tres minutos.

## Publicación en Streamlit Community Cloud
La app no usa base de datos, claves ni archivos propios, así que se publica directo desde el repositorio:

1. Entrar a [share.streamlit.io](https://share.streamlit.io) con la cuenta de GitHub y elegir **Create app**.
2. Repositorio `serranooaaron/sistema-experto-fitness`, rama `main`, archivo `app.py`.
3. En **Advanced settings**, elegir **Python 3.14**. Community Cloud ignora `runtime.txt`, y la versión solo se puede cambiar borrando la app y volviéndola a crear.

La app está publicada en [se-fitness.streamlit.app](https://se-fitness.streamlit.app), con Python 3.14. Si estuvo un tiempo sin visitas, se duerme, y la primera persona que entra la despierta con un botón; tarda unos segundos.

Cada cambio que entra a `main` se publica solo. Como el CI corre las pruebas en cada pull request, a `main` llega solo código probado.

Al actualizar `main`, la app publicada toma el código nuevo sin reiniciarla: `recarga.py` comprueba en cada ejecución si cambiaron los archivos de `engine/` y `utils/` y, si es así, los vuelve a importar. Streamlit lo hace solo cuando hay alguien con la app abierta.

## Grilla de Reglas del Motor de Inferencia (Base de Conocimiento)
El sistema cuenta con más de 20 reglas organizadas en 3 niveles de encadenamiento (Diagnóstico > Estrategia > Prescripción):

| ID Regla | Categoría | Condición (Antecedente) | Acción / Conclusión (Consecuente) |
| :--- | :--- | :--- | :--- |
| **R33** | Diagnóstico | Sueño < 6 h o estrés alto | Fatiga acumulada (se evalúa antes que la recuperación). |
| **R01** | Seguridad | Objetivo fuerza + Lesión lumbar grave + Edad > 60 | Bloqueo preventivo de seguridad. |
| **R02** | Seguridad | Principiante + Lesión lumbar grave | Bloqueo preventivo y derivación médica. |
| **R37** | Seguridad | Dolor de pecho o desmayos | Bloqueo preventivo: evaluación médica antes de cualquier plan. |
| **R38** | Seguridad | Embarazo o posparto, enfermedad renal, trastorno alimentario o indicación de supervisión médica | Bloqueo preventivo: el motor no tiene reglas para esos casos y deriva a un profesional. |
| **R39** | Seguridad | Lesión lumbar grave, enfermedad cardíaca, presión alta, diabetes u otra condición crónica, sin autorización médica | Bloqueo preventivo hasta contar con la autorización (no repite el aviso de R01 o R02). |
| **R40** | Seguridad | IMC < 17 | Bloqueo preventivo: evaluación médica y nutricional. |
| **R41** | Diagnóstico | IMC desde 17 y menor a 18,5 | Bajo peso. |
| **R43** | Diagnóstico | Condición de salud + Autorización médica | Condición controlada, con los cuidados propios de cada una. |
| **R03** | Diagnóstico | Edad < 40 + Actividad moderada/fuerte | Capacidad de recuperación: Alta. |
| **R03b** | Diagnóstico | Edad < 40 + Actividad ligera | Capacidad de recuperación: Moderada. |
| **R04b** | Diagnóstico | Fatiga acumulada | Capacidad de recuperación: Baja (anula R03 y R03b). |
| **R04** | Diagnóstico | Edad >= 40 o Actividad sedentaria | Capacidad de recuperación: Baja. |
| **R05** | Biomecánica | Dolor lumbar o Lesión lumbar grave | Restricción axial activada. |
| **R06** | Biomecánica | Molestia en hombro | Restricción overhead (empujes verticales) activada. |
| **R07** | Esquema | Principiante + Recuperación baja | Esquema Base: Fullbody Adaptativo (volumen bajo). |
| **R08** | Esquema | Principiante + Recuperación alta o moderada | Esquema Base: Fullbody Estándar (volumen moderado). |
| **R09** | Esquema | Intermedio | Esquema Base: Torso/Pierna (volumen moderado). |
| **R10** | Esquema | Avanzado + Días disponibles >= 4 | Esquema Base: Push/Pull/Legs (volumen alto). |
| **R10b** | Esquema | Avanzado + Días disponibles < 4 | Esquema Base: Torso/Pierna (volumen alto). |
| **R11** | Estrategia Nut. | Objetivo: Pérdida de grasa | Enfoque: Déficit hipocalórico. |
| **R12** | Estrategia Nut. | Objetivo: Hipertrofia | Enfoque: Superávit hipercalórico. |
| **R12b** | Estrategia Nut. | Objetivo: Fuerza o Mantenimiento | Enfoque: Mantenimiento (normocalórico). |
| **R42** | Estrategia Nut. | Objetivo: Pérdida de grasa + Bajo peso | Enfoque: Mantenimiento en lugar de déficit (anula R11). |
| **R13** | Prescripción | Esquema Fullbody Adaptativo | 2 series, 12-15 reps, descanso 90-120s. |
| **R14** | Prescripción | Esquema Fullbody Estándar | 3 series, 10-12 reps, descanso 90s. |
| **R15** | Prescripción | Esquema Torso/Pierna | 3-4 series, 8-12 reps, descanso 90-120s. |
| **R15b** | Prescripción | Esquema Torso/Pierna de volumen alto | 4 series, 6-10 reps, descanso 120s. |
| **R16** | Prescripción | Esquema Push/Pull/Legs | 4-5 series, 6-10 reps, descanso 120s. |
| **R17** | Adaptación | Restricción axial | Excluye Sentadilla/Peso Muerto -> Reemplaza por Prensa/Hip Thrust. |
| **R18** | Adaptación | Restricción overhead | Excluye Press Militar/Jalón -> Reemplaza por Press Neutro/Elevaciones. |
| **R19** | Pauta Nutricional | Déficit + Vegetarianismo | Pauta hiperproteica vegetal baja en grasas, con control de B12 y hierro. |
| **R20** | Pauta Nutricional | Superávit + Celiaquía | Pauta sin TACC rica en carbohidratos densos (arroz, batata), con productos certificados. |
| **R21** | Pauta Nutricional | Déficit + No vegetariano | Pauta estándar para saciedad y retención de masa magra. |
| **R22** | Pauta Nutricional | Superávit + No celíaco | Pauta estándar para maximizar rendimiento y síntesis muscular. |
| **R23** | Pauta Nutricional | Mantenimiento | Pauta normocalórica para sostener rendimiento y masa actual. |
| **R24** | Adaptación Nut. | Vegetarianismo (no vegano) + Superávit o Mantenimiento | Fuentes proteicas vegetales, control de B12 y hierro. |
| **R25** | Adaptación Nut. | Celiaquía + Déficit o Mantenimiento | Pauta sin TACC con carbohidratos sin gluten. |
| **R26** | Biomecánica | Molestia en rodilla | Restricción de rodilla activada. |
| **R27** | Biomecánica | Molestia en muñeca | Restricción de muñeca activada. |
| **R28** | Adaptación | Restricción de rodilla | Excluye sentadillas profundas y zancadas -> Prensa / Sentadilla al cajón / Subida a cajón bajo. |
| **R29** | Adaptación | Restricción de muñeca | Excluye barra recta y apoyos de manos -> Mancuernas en agarre neutro / Máquinas / Poleas. |
| **R30** | Diagnóstico Nut. | Veganismo | Se infiere también vegetarianismo, para aplicar sus reglas. |
| **R31** | Adaptación Nut. | Intolerancia a la lactosa (no vegano) | Lácteos deslactosados o bebidas vegetales fortificadas. |
| **R32** | Adaptación Nut. | Veganismo | Proteína solo vegetal y suplementación de B12. |
| **R34** | Ajuste | Fatiga + Intermedio o Avanzado | Una serie menos por ejercicio (mínimo 2); modifica la prescripción ya emitida. |
| **R44** | Ajuste | Condición controlada + Menos de 10 repeticiones | Pasa a 10-15 repeticiones, con menos peso. |
| **R45** | Ajuste | Condición controlada, si no se aplicó R34 | Una serie menos por ejercicio (mínimo 2). |
| **R46** | Menú | Diabetes, enfermedad cardíaca u otra enfermedad crónica, con autorización | No se muestra un menú: deriva a un nutricionista. |
| **R47** | Menú | Presión alta, con autorización | Aviso: cocinar sin agregar sal. |
| **R48** | Menú | Celiaquía | Aviso: productos envasados con logo sin TACC o sin gluten. |
| **R49** | Progresión | Condición controlada | Ciclo de 4 semanas, siempre con 3 repeticiones en reserva. |
| **R50** | Progresión | Fatiga acumulada, si no se aplicó R49 | Ciclo de 4 semanas, siempre con 3 repeticiones en reserva. |
| **R51** | Progresión | Principiante, si no se aplicó ninguna anterior | Ciclo de 6 semanas, con aumentos graduales. |
| **R52** | Progresión | Intermedio o avanzado, si no se aplicó ninguna anterior | Ciclo de 5 semanas. |
| **R53** | Progresión | Restricción lumbar, de hombro, de rodilla o de muñeca | El peso sube como mucho un 5 %, siempre con 3 repeticiones en reserva. |
| **R54** | Menú | Déficit calórico, si no se aplicó R46 | Platos que llenan con menos calorías. |
| **R55** | Menú | Mantenimiento o superávit calórico, si no se aplicó R46 | Platos con más energía para entrenar. |
| **R35** | Recomendación | Sueño < 7 h | Dormir de 7 a 9 horas y hábitos de higiene del sueño. |
| **R36** | Recomendación | Estrés alto | Actividad de baja intensidad, entrenar lejos del fallo y no sumar volumen. |

## Rutina semanal
Con el esquema, la prescripción y las restricciones que infiere el motor, `engine/routine.py` arma la rutina de cada día usando el catálogo de `data/exercises_db.py`.

* **Catálogo:** los ejercicios están agrupados por patrón de movimiento (sentadilla, bisagra, empuje y tracción horizontal y vertical, aislamientos, core). Cada uno lleva marcas biomecánicas: si carga la columna (`axial`), si lleva el brazo por encima de la cabeza (`overhead`), si flexiona la rodilla en profundidad con carga (`rodilla`) o si carga la muñeca en extensión (`muneca`). Los más técnicos indican además el nivel mínimo de experiencia.
* **Días:** cada esquema alterna sus sesiones (Fullbody A/B, Torso/Pierna, Push/Pull/Legs) hasta los días disponibles, con un tope de 3, 4 y 6 días respectivamente. Si sobran días, la app sugiere usarlos para caminar o hacer movilidad.
* **Reemplazos:** con restricción lumbar (R05), de hombro (R06), de rodilla (R26) o de muñeca (R27), cada ejercicio excluido se cambia por el siguiente permitido del mismo patrón, y la tabla del día dice cuál reemplaza y por qué.
* **Variedad:** cuando una sesión se repite en la semana usa otras variantes del mismo patrón, y nunca repite un ejercicio dentro del mismo día.

## Progresión del ciclo
El motor decide cuántas semanas dura el ciclo (R49 a R53) y `engine/progresion.py` arma la tabla: qué series y repeticiones buscar cada semana, cuántas repeticiones dejar en reserva y una última semana de descarga. Debajo, la app y el PDF explican cuándo subir el peso.

En qué se basa:
* **Cuándo y cuánto subir el peso:** entre 2 y 10 %, al superar por 1 o 2 repeticiones el objetivo en dos sesiones seguidas, con aumentos menores en músculos chicos ([ACSM, 2009](https://pubmed.ncbi.nlm.nih.gov/19204579/)).
* **Descarga:** suele hacerse cada 4 a 6 semanas, durante unos 7 días, con menos volumen y más lejos del fallo ([Bell y otros, 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10511399/), un consenso de entrenadores expertos).
* **No llegar al fallo:** no es obligatorio para progresar ([ACSM, 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823/)).

Son criterio del proyecto, dentro de esos rangos: la duración según el perfil, el reparto de las repeticiones entre semanas, las repeticiones en reserva de cada semana, el tope de 5 % con una condición de salud, una lesión o fatiga y bajar las series a la mitad en la descarga.

## Controles de salud
La app no genera ningún plan hasta que se responde el cuestionario de salud. Los temas siguen las preguntas generales del [PAR-Q+](https://studenthealth.uconn.edu/wp-content/uploads/sites/1709/2020/07/PARQplus_2015.pdf), un cuestionario de aptitud para la actividad física. Las respuestas se usan solo para armar el plan y no se guardan. Según el caso, el motor:
* **Deriva** ante síntomas de alarma, situaciones que no sabe adaptar o un IMC menor a 17 (R37, R38 y R40). La autorización médica no anula estos bloqueos.
* **Pide autorización médica** para las condiciones que se pueden entrenar con control (R39). Con la autorización, resta una serie, lleva las repeticiones a 10-15 y suma los cuidados de cada condición a la app y al PDF (R43, R44 y R45). Si ya se restó una serie por fatiga, no se resta otra.
* **Cambia el déficit por mantenimiento** si el objetivo es perder grasa con un IMC menor a 18,5 (R41 y R42).

Los cortes de IMC son los de la [OMS](https://apps.who.int/nutrition/landscape/help.aspx?helpid=392). Usar menos carga y más repeticiones para bajar el riesgo cardiovascular sigue la [declaración de la American Heart Association sobre entrenamiento de fuerza](https://pmc.ncbi.nlm.nih.gov/articles/PMC11209834); la cantidad exacta de series y repeticiones es un criterio propio del proyecto. Estos controles son orientativos y no reemplazan una evaluación médica.

## Descanso y fatiga
La barra lateral pide las horas de sueño y el nivel de estrés. Con menos de 6 horas o estrés alto, R33 infiere fatiga acumulada, y el plan baja el volumen de dos maneras según la experiencia:
* **Principiantes:** la capacidad de recuperación pasa a baja (R04b), así que reciben el Fullbody adaptativo de 2 series.
* **Intermedios y avanzados:** R34 modifica la prescripción ya emitida y resta una serie por ejercicio, con un mínimo de 2. El hecho `VolumenAjustado` evita que la reducción se aplique dos veces.

Con menos de 7 horas de sueño, o con estrés alto, la app y el PDF suman recomendaciones de descanso (R35 y R36). Si un perfil no trae datos de sueño ni de estrés, el motor funciona igual que antes.

## Explicación del razonamiento
Los textos de esta sección salen del motor y no están escritos para cada perfil: si cambia una regla, cambia la explicación.

* **Cómo se llegó a cada conclusión** (`engine/explicacion.py`): el motor registra cada disparo con los hechos que lo activaron. Desde cada conclusión se vuelve hacia atrás hasta los datos cargados, y la app muestra la cadena en orden. Por ejemplo: 5 h de sueño → fatiga acumulada (R33) → una serie menos por ejercicio (R34). Si no hay plan, se explica qué lo impidió.
* **Por qué no otro esquema** (`engine/alternativas.py`): se prueba en el motor el mismo perfil con la menor cantidad de cambios posible, hasta que sale cada uno de los otros esquemas. Por ejemplo, a un intermedio con 3 días le faltan nivel avanzado y 4 días o más para recibir Push/Pull/Legs. Nunca se propone dormir menos ni tener más estrés, y se respetan los bloqueos de seguridad.

La traza completa, con todas las reglas que se dispararon, sigue disponible en la app y en el PDF.

## Menú de ejemplo
El plan incluye dos opciones de un día completo, con cuatro comidas. Cada plato lleva nombre, porciones en gramos y medidas caseras, cómo prepararlo y cuánta proteína aporta. El motor decide qué tipo de platos corresponde según la estrategia calórica:
* **Para bajar de peso (R54):** mucha verdura, legumbres, fruta entera y proteína magra. Por ejemplo, omelette de espinaca, ensalada de pollo y garbanzos o merluza con calabaza y brócoli.
* **Para ganar músculo, fuerza o mantenerse (R55):** más cereales, papa, batata y fruta. Por ejemplo, avena con banana y pasta de maní, bowl de arroz integral con carne magra o fideos con pollo.

Los platos están en `engine/platos.py`. `engine/menu.py` elige los que admiten las restricciones cargadas (celiaquía, vegetarianismo, veganismo e intolerancia a la lactosa, también combinadas) y ajusta las porciones para acercarse a las calorías y los macronutrientes, con la proteína repartida entre las comidas. Muestra cuánto suma cada opción al lado del objetivo, con la fibra y las frutas y verduras, y avisa si algún macronutriente queda a más del 10 %.

En qué se basa:
* **Proteína en cada comida:** alrededor de 0,25 g por kilo, o de 20 a 40 g, repartidos cada 3 o 4 horas ([ISSN, 2017](https://pubmed.ncbi.nlm.nih.gov/28642676/)). Otra revisión apunta a 0,4 g por kilo en cuatro comidas ([Schoenfeld y Aragon, 2018](https://pubmed.ncbi.nlm.nih.gov/29497353/)).
* **Platos con pocas calorías por gramo para bajar de peso:** en 38 ensayos, las personas comieron unas 223 kcal menos con la misma cantidad de comida ([metaanálisis de 2023](https://pubmed.ncbi.nlm.nih.gov/36460778/)).
* **Frutas, verduras y fibra:** al menos 400 g y 25 g por día ([OMS](https://www.who.int/news-room/fact-sheets/detail/healthy-diet)). Con menos de 1.800 kcal, la fibra puede quedar un poco por debajo.

La elección de los platos y las porciones de partida son criterio del proyecto, y no los revisó un nutricionista.

Los valores nutricionales están en `engine/alimentos.py` y salen de [USDA FoodData Central](https://fdc.nal.usda.gov), base SR Legacy, de dominio público; cada alimento lleva su código para poder consultarlo. Son valores de Estados Unidos, así que un producto argentino puede variar un poco.

Con diabetes, enfermedad cardíaca u otra enfermedad crónica no se muestra un menú, porque la alimentación es parte del tratamiento (R46). Tampoco por debajo de 1.200 kcal, un límite prudente que es criterio del proyecto. El menú no contempla alergias, y la app lo aclara.

## Comparar escenarios
Con el plan generado, la app permite cambiar un dato (días, objetivo, sueño, estrés, actividad o experiencia) y ver qué pasaría. `engine/plan.py` arma los dos planes con el mismo motor y `engine/comparacion.py` muestra solo lo que cambia: esquema, series por semana, calorías y macronutrientes, junto con las reglas que lo explican y las indicaciones que se suman o dejan de aplicarse. Si la seguridad impide el escenario, se explica por qué.

El plan queda en pantalla mientras se usa el formulario, con un aviso si los datos ya no coinciden. La excepción son las respuestas de salud: si cambian, el plan se oculta hasta generarlo de nuevo, porque puede no ser seguro.

## Preguntas sobre el plan
Debajo del plan hay un chat para consultarlo: «¿Por qué me tocó este esquema?», «¿Con qué reemplazo la merluza?», «¿Qué pasa si entreno 3 días?». No usa un modelo generativo ni ningún servicio externo. `engine/consultas.py` reconoce el tema por las palabras de la pregunta y arma la respuesta con los datos del plan, las reglas que se dispararon y los catálogos de ejercicios y alimentos. La misma pregunta sobre el mismo plan da siempre la misma respuesta.

* **Salud primero:** dolor de pecho, mareos, dolor al entrenar, alergias, enfermedades o señales de un trastorno alimentario se revisan antes que cualquier otro tema, y la respuesta deriva a un profesional.
* **Reemplazo de alimentos:** propone hasta cuatro alimentos que admiten tus restricciones, con la porción que iguala la proteína, los carbohidratos o las grasas del original y calorías parecidas. En las verduras se usa el mismo peso.
* **Reemplazo de ejercicios:** ofrece los del mismo patrón de movimiento, según tu nivel y sin los que excluye una lesión ni los que ya están ese día.
* **Otros escenarios:** corre el motor con el dato cambiado, igual que la comparación, y respeta los bloqueos de seguridad.
* **Lo que no sabe, lo dice:** si no reconoce la pregunta, muestra sobre qué puede contestar. Tampoco recomienda suplementos ni calcula cuánto peso se va a bajar, porque no tiene reglas para eso.

Corrige errores de tipeo comunes. Las preguntas quedan solo en la sesión abierta y se borran al generar otro plan. Los grupos de alimentos equivalentes y los límites de cada reemplazo son criterio del proyecto.

## Plan en PDF
Cuando el plan se genera, el botón **Descargar plan en PDF** baja un documento A4 con el perfil cargado, los cuidados por condiciones de salud, la pauta nutricional con calorías y macronutrientes, el menú de ejemplo, las recomendaciones de descanso, el esquema y la rutina de cada día con sus reemplazos, la progresión y una planilla para anotar los pesos de cada semana. Al final van el razonamiento paso a paso, qué tendría que cambiar para recibir otro esquema y la traza de reglas que se dispararon. Si comparaste con otro escenario, el botón **Descargar el plan con esta comparación** suma esa tabla al documento. Lo arma `utils/pdf_generator.py` con reportlab, a partir de los mismos datos que muestra la app. El mismo plan genera siempre el mismo archivo, y los números van con formato argentino (2.271 kcal, 70,5 kg). Si el motor bloquea el plan por seguridad, no se ofrece la descarga.

## Cálculo metabólico
La tasa metabólica basal se calcula con Mifflin-St Jeor y se multiplica por el factor de actividad. El ajuste calórico depende del objetivo: +300 kcal en hipertrofia, −400 kcal en pérdida de grasa, y normocalórico en fuerza y mantenimiento, igual que la estrategia que infiere R12b. Con bajo peso, el objetivo de perder grasa se calcula como mantenimiento (R42). Hay tres resguardos, y la interfaz avisa cuando se aplica alguno:
* El déficit nunca baja de la tasa metabólica basal.
* Con un IMC mayor a 25, la proteína se calcula sobre el peso que corresponde a un IMC de 25.
* Los carbohidratos no bajan del 20 % de las calorías objetivo.

