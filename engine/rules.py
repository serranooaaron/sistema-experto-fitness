# engine/rules.py El motor implementa las +20 reglas lógicas requeridas, usando encadenamiento hacia adelante, saliencia, exlusión de ejercicios y bloqueo preventivo de seguridad


from experta import Rule, MATCH, NOT, AS, TEST, P, W
from .facts import (
    Usuario, RestriccionSalud, RestriccionNutricional, EvaluacionFisica,
    PerfilBiomecanico, EsquemaBase, EstrategiaNutricional,
    PrescripcionEntrenamiento, PrescripcionNutricional, AlertaSeguridad, Justificacion,
    FatigaAcumulada, VolumenAjustado, Recomendacion, AutorizacionMedica, BajoPeso, CondicionControlada,
    IndicacionMenu, Progresion,
)
from .explicacion import MotorExplicable

EDAD_RECUPERACION = 40          # años: desde esta edad, la capacidad de recuperación baja
SUENO_MINIMO_RECUPERACION = 6   # horas: por debajo, la recuperación queda comprometida
SUENO_RECOMENDADO = 7           # horas: por debajo, se recomienda dormir más

# Cortes de la OMS: menos de 18,5 es bajo peso y menos de 17, delgadez moderada o grave.
IMC_DERIVACION = 17
IMC_BAJO_PESO = 18.5

# --- Controles de salud previos al plan. Los temas siguen las preguntas generales del PAR-Q+. ---

# Nunca reciben plan: primero hace falta una evaluación médica.
SINTOMAS_DE_ALARMA = {
    'dolor_pecho': "El dolor de pecho necesita una evaluación médica antes de hacer ejercicio. Si lo tenés ahora, llamá a emergencias.",
    'desmayos': "Los desmayos y la pérdida de equilibrio por mareos necesitan una evaluación médica antes de empezar a entrenar.",
}

# No es que no puedan entrenar: el motor no tiene reglas para armarles un plan adecuado.
FUERA_DE_ALCANCE = {
    'supervision_medica': "Te indicaron hacer actividad física solo con supervisión médica, así que el plan lo tiene que armar ese equipo de salud.",
    'embarazo': "En el embarazo y el posparto suele recomendarse la actividad física, pero este sistema no tiene reglas para adaptar las cargas ni las calorías. Pedile el plan a tu obstetra o a un profesional especializado.",
    'enfermedad_renal': "Con una enfermedad renal, la cantidad de proteína la tiene que definir tu nefrólogo o un nutricionista. La que calcula este sistema puede ser demasiada.",
    'trastorno_alimentario': "Contar calorías y macronutrientes puede no hacerte bien si tenés o tuviste un trastorno alimentario. Es mejor armar el plan con el equipo de salud que te acompaña.",
}

# Reciben un plan adaptado solo si un profesional autorizó a entrenar. El texto es el cuidado que lo acompaña.
CONDICIONES_CON_AUTORIZACION = {
    'enfermedad_cardiaca': "Condición cardíaca: soltá el aire al hacer fuerza, sin contener la respiración, y terminá cada serie lejos del fallo. Si aparece dolor de pecho, mareo, palpitaciones o falta de aire fuera de lo normal, frená y consultá.",
    'hipertension': "Presión alta: soltá el aire al hacer fuerza, sin contener la respiración, y terminá cada serie lejos del fallo. No entrenes si la presión está descontrolada ese día.",
    'diabetes': "Diabetes: medí la glucosa antes y después de entrenar y tené a mano un carbohidrato de acción rápida. Revisá con tu médico las calorías y la medicación antes de empezar, sobre todo si el plan lleva déficit.",
    'lesion_lumbar_grave': "Lesión lumbar: respetá lo que te indicó tu médico o kinesiólogo. Frená y consultá si aparece dolor que baja por la pierna, hormigueo o pérdida de fuerza.",
    'otra_condicion': "Otra condición o tratamiento: mostrale este plan a quien te autorizó a entrenar y frená si los síntomas cambian o empeoran.",
}

# Con autorización reciben el plan, pero no un menú: en estos casos la alimentación es parte del tratamiento.
CONDICIONES_SIN_MENU = {
    'diabetes': "Con diabetes, la cantidad de carbohidratos y su horario dependen de tu tratamiento. Pedile el menú a un nutricionista.",
    'enfermedad_cardiaca': "Con una enfermedad cardíaca puede haber límites propios de sal, líquidos o grasas. Pedile el menú a un nutricionista.",
    'otra_condicion': "Algunas enfermedades y tratamientos cambian qué alimentos te convienen. Pedile el menú a un nutricionista.",
}

NOMBRES_SIN_AUTORIZACION = {
    'enfermedad_cardiaca': "una enfermedad cardíaca",
    'hipertension': "presión alta",
    'diabetes': "diabetes",
    'lesion_lumbar_grave': "una lesión lumbar grave",
    'otra_condicion': "una enfermedad crónica o un tratamiento en curso",
}


def imc(peso, altura_cm):
    return peso / (altura_cm / 100) ** 2


class MotorFitnessNutricion(MotorExplicable):

    # =========================================================================
    # REGLAS DE SEGURIDAD (Saliencia 100)
    # =========================================================================
    @Rule(
        Usuario(objetivo='fuerza', edad=MATCH.e),
        RestriccionSalud(tipo='lesion_lumbar_grave'),
        TEST(lambda e: e > 60),
        salience=100
    )
    def r01_bloqueo_fuerza_lumbar(self):
        self.declare(AlertaSeguridad(
            tipo='bloqueo_preventivo', causa='lesion_lumbar_grave',
            mensaje="Riesgo clínico: Lesión lumbar grave y objetivo de fuerza máxima en edad avanzada."
        ))
        self.declare(Justificacion(regla="R01", motivo="Bloqueo preventivo por riesgo biomecánico extremo."))

    @Rule(
        Usuario(experiencia='principiante'),
        RestriccionSalud(tipo='lesion_lumbar_grave'),
        salience=100
    )
    def r02_bloqueo_principiante_lesionado(self):
        self.declare(AlertaSeguridad(
            tipo='bloqueo_preventivo', causa='lesion_lumbar_grave',
            mensaje="Derivación médica obligatoria: Principiante con diagnóstico lumbar grave requiere kinesiólogo."
        ))
        self.declare(Justificacion(regla="R02", motivo="Protección al usuario sin experiencia motriz con lesiones graves."))

    @Rule(RestriccionSalud(tipo=MATCH.tipo), TEST(lambda tipo: tipo in SINTOMAS_DE_ALARMA), salience=100)
    def r37_bloqueo_sintoma_de_alarma(self, tipo):
        self.declare(AlertaSeguridad(tipo='bloqueo_preventivo', causa=tipo, mensaje=SINTOMAS_DE_ALARMA[tipo]))
        self.declare(Justificacion(regla="R37", motivo="Síntoma de alarma: requiere evaluación médica antes de cualquier plan."))

    @Rule(RestriccionSalud(tipo=MATCH.tipo), TEST(lambda tipo: tipo in FUERA_DE_ALCANCE), salience=100)
    def r38_bloqueo_fuera_de_alcance(self, tipo):
        self.declare(AlertaSeguridad(tipo='bloqueo_preventivo', causa=tipo, mensaje=FUERA_DE_ALCANCE[tipo]))
        self.declare(Justificacion(regla="R38", motivo="La situación declarada necesita un plan profesional: el motor no tiene reglas para adaptarlo."))

    @Rule(Usuario(peso=MATCH.peso, altura=MATCH.altura),
          TEST(lambda peso, altura: imc(peso, altura) < IMC_DERIVACION), salience=100)
    def r40_bloqueo_bajo_peso(self, peso, altura):
        self.declare(AlertaSeguridad(
            tipo='bloqueo_preventivo', causa='bajo_peso',
            mensaje="Con el peso y la altura que cargaste, el índice de masa corporal queda muy por debajo de lo saludable. Revisá los datos y, si son correctos, consultá a un médico o nutricionista antes de entrenar."
        ))
        self.declare(Justificacion(regla="R40", motivo=f"IMC menor a {IMC_DERIVACION}: requiere evaluación médica y nutricional."))

    # Saliencia 99: R01 y R02 ya avisan por la lesión lumbar en sus casos; esta regla no repite el aviso.
    @Rule(RestriccionSalud(tipo=MATCH.tipo), TEST(lambda tipo: tipo in CONDICIONES_CON_AUTORIZACION),
          NOT(AutorizacionMedica()), NOT(AlertaSeguridad(causa=MATCH.tipo)), salience=99)
    def r39_bloqueo_sin_autorizacion(self, tipo):
        self.declare(AlertaSeguridad(
            tipo='bloqueo_preventivo', causa=tipo,
            mensaje=f"Marcaste {NOMBRES_SIN_AUTORIZACION[tipo]}. Consultá primero con un profesional de la salud: si te autoriza a entrenar, marcá la autorización y el sistema arma un plan adaptado."
        ))
        self.declare(Justificacion(regla="R39", motivo="Condición de salud declarada sin autorización profesional para entrenar."))

    # =========================================================================
    # NIVEL 1: FATIGA (Saliencia 95). Va antes del diagnóstico de recuperación,
    # que la usa. Los perfiles sin datos de sueño ni estrés no la disparan.
    # =========================================================================
    @Rule(Usuario(sueno=MATCH.horas, estres=MATCH.estres),
          TEST(lambda horas, estres: horas < SUENO_MINIMO_RECUPERACION or estres == 'alto'), salience=95)
    def r33_diag_fatiga(self, horas, estres):
        self.declare(FatigaAcumulada())
        causas = []
        if horas < SUENO_MINIMO_RECUPERACION:
            causas.append(f"menos de {SUENO_MINIMO_RECUPERACION} horas de sueño")
        if estres == 'alto':
            causas.append("estrés alto")
        self.declare(Justificacion(regla="R33", motivo=f"Recuperación comprometida por {' y '.join(causas)}."))

    # =========================================================================
    # NIVEL 1: DIAGNÓSTICO DE SALUD (Saliencia 90)
    # =========================================================================
    @Rule(Usuario(peso=MATCH.peso, altura=MATCH.altura),
          TEST(lambda peso, altura: IMC_DERIVACION <= imc(peso, altura) < IMC_BAJO_PESO),
          NOT(AlertaSeguridad()), salience=90)
    def r41_diag_bajo_peso(self, peso, altura):
        self.declare(BajoPeso())
        self.declare(Justificacion(regla="R41", motivo="Bajo peso inferido por un IMC menor a 18,5."))

    @Rule(RestriccionSalud(tipo=MATCH.tipo), TEST(lambda tipo: tipo in CONDICIONES_CON_AUTORIZACION),
          AutorizacionMedica(), NOT(AlertaSeguridad()), salience=90)
    def r43_diag_condicion_controlada(self, tipo):
        self.declare(CondicionControlada())
        self.declare(Recomendacion(tema='salud', texto=CONDICIONES_CON_AUTORIZACION[tipo]))
        self.declare(Justificacion(regla="R43", motivo="Condición de salud con autorización profesional: el plan se adapta con cargas más livianas y cuidados propios."))

    # =========================================================================
    # NIVEL 1: DIAGNÓSTICO FÍSICO Y BIOMECÁNICO (Saliencia 90)
    # =========================================================================
    @Rule(Usuario(edad=MATCH.e, actividad=MATCH.act), TEST(lambda e, act: e < EDAD_RECUPERACION and act in ['moderado', 'fuerte']), NOT(FatigaAcumulada()), salience=90)
    def r03_diag_recuperacion_alta(self, e, act):
        self.declare(EvaluacionFisica(capacidad_recuperacion='alta'))
        self.declare(Justificacion(regla="R03", motivo="Capacidad de recuperación alta inferida por edad menor a 40 y vida activa."))

    @Rule(Usuario(edad=MATCH.e, actividad=MATCH.act), TEST(lambda e, act: e >= EDAD_RECUPERACION or act == 'sedentario'), salience=90)
    def r04_diag_recuperacion_baja(self, e, act):
        self.declare(EvaluacionFisica(capacidad_recuperacion='baja'))
        causas = []
        if e >= EDAD_RECUPERACION:
            causas.append(f"tener {EDAD_RECUPERACION} años o más")
        if act == 'sedentario':
            causas.append("una vida diaria sedentaria")
        self.declare(Justificacion(regla="R04", motivo=f"Capacidad de recuperación baja por {' y '.join(causas)}."))

    @Rule(Usuario(edad=MATCH.e, actividad='ligero'), TEST(lambda e: e < EDAD_RECUPERACION), NOT(FatigaAcumulada()), salience=90)
    def r03b_diag_recuperacion_moderada(self, e):
        self.declare(EvaluacionFisica(capacidad_recuperacion='moderada'))
        self.declare(Justificacion(regla="R03b", motivo="Capacidad de recuperación moderada inferida por edad menor a 40 con actividad diaria ligera."))

    @Rule(FatigaAcumulada(), salience=90)
    def r04b_diag_recuperacion_baja_por_fatiga(self):
        self.declare(EvaluacionFisica(capacidad_recuperacion='baja'))
        self.declare(Justificacion(regla="R04b", motivo="Capacidad de recuperación baja por fatiga acumulada, aunque la edad y la actividad permitirían más."))

    @Rule(RestriccionSalud(tipo='dolor_lumbar') | RestriccionSalud(tipo='lesion_lumbar_grave'), salience=90)
    def r05_diag_biomec_axial(self):
        self.declare(PerfilBiomecanico(restriccion_axial=True))
        self.declare(Justificacion(regla="R05", motivo="Se establece perfil de restricción axial por antecedentes lumbares."))

    @Rule(RestriccionSalud(tipo='molestia_hombro'), salience=90)
    def r06_diag_biomec_overhead(self):
        self.declare(PerfilBiomecanico(restriccion_overhead=True))
        self.declare(Justificacion(regla="R06", motivo="Se establece perfil de restricción de empujes verticales (overhead)."))

    @Rule(RestriccionSalud(tipo='molestia_rodilla'), salience=90)
    def r26_diag_biomec_rodilla(self):
        self.declare(PerfilBiomecanico(restriccion_rodilla=True))
        self.declare(Justificacion(regla="R26", motivo="Se establece perfil de restricción de rodilla: sin flexión profunda con carga ni zancadas."))

    @Rule(RestriccionSalud(tipo='molestia_muneca'), salience=90)
    def r27_diag_biomec_muneca(self):
        self.declare(PerfilBiomecanico(restriccion_muneca=True))
        self.declare(Justificacion(regla="R27", motivo="Se establece perfil de restricción de muñeca: sin extensión de muñeca bajo carga."))

    @Rule(RestriccionNutricional(tipo='veganismo'), salience=90)
    def r30_diag_vegano_es_vegetariano(self):
        self.declare(RestriccionNutricional(tipo='vegetarianismo'))
        self.declare(Justificacion(regla="R30", motivo="El veganismo incluye las restricciones del vegetarianismo: se aplican también sus reglas."))

    # =========================================================================
    # NIVEL 2: DEFINICIÓN DE ESTRATEGIA (Saliencia 70)
    # =========================================================================
    @Rule(Usuario(experiencia='principiante'), EvaluacionFisica(capacidad_recuperacion='baja'), NOT(AlertaSeguridad()), salience=70)
    def r07_estr_principiante_baja(self):
        self.declare(EsquemaBase(tipo='Fullbody', volumen='bajo_adaptativo'))
        self.declare(Justificacion(regla="R07", motivo="Esquema base Fullbody de bajo volumen para principiantes con menor recuperación."))

    @Rule(Usuario(experiencia='principiante'), EvaluacionFisica(capacidad_recuperacion=MATCH.cap), TEST(lambda cap: cap in ['alta', 'moderada']), NOT(AlertaSeguridad()), salience=70)
    def r08_estr_principiante_alta(self, cap):
        self.declare(EsquemaBase(tipo='Fullbody', volumen='moderado'))
        self.declare(Justificacion(regla="R08", motivo="Esquema base Fullbody estándar para adaptación neuromuscular."))

    @Rule(Usuario(experiencia='intermedio'), NOT(AlertaSeguridad()), salience=70)
    def r09_estr_intermedio(self):
        self.declare(EsquemaBase(tipo='Torso/Pierna', volumen='moderado'))
        self.declare(Justificacion(regla="R09", motivo="Esquema Torso/Pierna asignado por experiencia intermedia."))

    @Rule(Usuario(experiencia='avanzado', dias_disponibles=MATCH.d), TEST(lambda d: d >= 4), NOT(AlertaSeguridad()), salience=70)
    def r10_estr_avanzado_alta_frecuencia(self, d):
        self.declare(EsquemaBase(tipo='Push/Pull/Legs', volumen='alto'))
        self.declare(Justificacion(regla="R10", motivo="Esquema avanzado dividido (Push/Pull/Legs) para maximizar volumen tolerado con 4+ días."))

    @Rule(Usuario(experiencia='avanzado', dias_disponibles=MATCH.d), TEST(lambda d: d < 4), NOT(AlertaSeguridad()), salience=70)
    def r10b_estr_avanzado_baja_frecuencia(self, d):
        self.declare(EsquemaBase(tipo='Torso/Pierna', volumen='alto'))
        self.declare(Justificacion(regla="R10b", motivo="Esquema avanzado compactado (Torso/Pierna) adaptado a menos de 4 días disponibles."))

    @Rule(Usuario(objetivo='perdidagrasa'), NOT(BajoPeso()), NOT(AlertaSeguridad()), salience=70)
    def r11_estr_nut_deficit(self):
        self.declare(EstrategiaNutricional(enfoque='deficit_hipocalorico'))
        self.declare(Justificacion(regla="R11", motivo="Estrategia nutricional seteada en déficit calórico para pérdida de grasa."))

    @Rule(Usuario(objetivo='hipertrofia'), NOT(AlertaSeguridad()), salience=70)
    def r12_estr_nut_superavit(self):
        self.declare(EstrategiaNutricional(enfoque='superavit_hipercalorico'))
        self.declare(Justificacion(regla="R12", motivo="Estrategia nutricional seteada en superávit para síntesis muscular."))

    @Rule(Usuario(objetivo=MATCH.obj), TEST(lambda obj: obj in ['fuerza', 'mantenimiento']), NOT(AlertaSeguridad()), salience=70)
    def r12b_estr_nut_mantenimiento(self, obj):
        self.declare(EstrategiaNutricional(enfoque='mantenimiento_calorico'))
        self.declare(Justificacion(regla="R12b", motivo="Estrategia nutricional seteada en normocalórica para fuerza o mantenimiento."))

    @Rule(Usuario(objetivo='perdidagrasa'), BajoPeso(), NOT(AlertaSeguridad()), salience=70)
    def r42_estr_nut_sin_deficit(self):
        self.declare(EstrategiaNutricional(enfoque='mantenimiento_calorico'))
        self.declare(Recomendacion(tema='salud', texto="Tu peso ya está por debajo de lo saludable para tu altura, así que el plan mantiene las calorías en lugar de bajarlas. Antes de buscar perder grasa, consultá a un nutricionista."))
        self.declare(Justificacion(regla="R42", motivo="Con bajo peso no se aplica déficit calórico: la estrategia pasa a mantenimiento."))

    # =========================================================================
    # NIVEL 3: PRESCRIPCIÓN FINAL ENTRENAMIENTO Y EXCLUSIONES (Saliencia 50)
    # =========================================================================
    @Rule(EsquemaBase(tipo='Fullbody', volumen='bajo_adaptativo'), NOT(AlertaSeguridad()), salience=50)
    def r13_pres_fb_bajo(self):
        self.declare(PrescripcionEntrenamiento(esquema="Fullbody Adaptativo", series_por_grupo="2 series", series_min=2, series_max=2, repeticiones="12 a 15 reps", descanso="90 a 120 seg"))
        self.declare(Justificacion(regla="R13", motivo="Prescripción de bajo volumen y alto rango de repeticiones para priorizar técnica y recuperación."))

    @Rule(EsquemaBase(tipo='Fullbody', volumen='moderado'), NOT(AlertaSeguridad()), salience=50)
    def r14_pres_fb_mod(self):
        self.declare(PrescripcionEntrenamiento(esquema="Fullbody Estándar", series_por_grupo="3 series", series_min=3, series_max=3, repeticiones="10 a 12 reps", descanso="90 seg"))
        self.declare(Justificacion(regla="R14", motivo="Prescripción de volumen moderado para la adaptación neuromuscular del principiante."))

    @Rule(EsquemaBase(tipo='Torso/Pierna', volumen='moderado'), NOT(AlertaSeguridad()), salience=50)
    def r15_pres_tp_mod(self):
        self.declare(PrescripcionEntrenamiento(esquema="División Torso / Pierna", series_por_grupo="3 a 4 series", series_min=3, series_max=4, repeticiones="8 a 12 reps", descanso="90 a 120 seg"))
        self.declare(Justificacion(regla="R15", motivo="Prescripción de volumen moderado repartida en sesiones de torso y de pierna."))

    @Rule(EsquemaBase(tipo='Torso/Pierna', volumen='alto'), NOT(AlertaSeguridad()), salience=50)
    def r15b_pres_tp_alto(self):
        self.declare(PrescripcionEntrenamiento(esquema="División Torso / Pierna (alto volumen)", series_por_grupo="4 series", series_min=4, series_max=4, repeticiones="6 a 10 reps", descanso="120 seg"))
        self.declare(Justificacion(regla="R15b", motivo="Volumen alto concentrado en Torso/Pierna para un avanzado con menos de 4 días."))

    @Rule(EsquemaBase(tipo='Push/Pull/Legs', volumen='alto'), NOT(AlertaSeguridad()), salience=50)
    def r16_pres_ppl_alto(self):
        self.declare(PrescripcionEntrenamiento(esquema="Push / Pull / Legs", series_por_grupo="4 a 5 series", series_min=4, series_max=5, repeticiones="6 a 10 reps", descanso="120 seg"))
        self.declare(Justificacion(regla="R16", motivo="Prescripción de volumen alto distribuida en empuje, tracción y pierna."))

    @Rule(PerfilBiomecanico(restriccion_axial=True), NOT(AlertaSeguridad()), salience=50)
    def r17_pres_excl_axial(self):
        self.declare(PrescripcionEntrenamiento(ejercicio_excluido="Sentadilla Libre con Barra / Peso Muerto Convencional", ejercicio_reemplazo="Prensa 45° / Sentadilla Búlgara / Hip Thrust"))
        self.declare(Justificacion(regla="R17", motivo="Sustitución de cargas axiales compresivas debido a restricción biomecánica lumbar."))

    @Rule(PerfilBiomecanico(restriccion_overhead=True), NOT(AlertaSeguridad()), salience=50)
    def r18_pres_excl_overhead(self):
        self.declare(PrescripcionEntrenamiento(ejercicio_excluido="Press Militar con Barra / Jalón Trasnuca", ejercicio_reemplazo="Press de Hombro Neutro con Mancuernas / Elevaciones Laterales"))
        self.declare(Justificacion(regla="R18", motivo="Eliminación de empujes sobre la cabeza por restricción biomecánica de hombro."))

    @Rule(PerfilBiomecanico(restriccion_rodilla=True), NOT(AlertaSeguridad()), salience=50)
    def r28_pres_excl_rodilla(self):
        self.declare(PrescripcionEntrenamiento(ejercicio_excluido="Sentadilla Libre / Goblet / Hack / Búlgara / Estocadas", ejercicio_reemplazo="Prensa 45° / Sentadilla al Cajón / Subida a Cajón Bajo, con rango controlado"))
        self.declare(Justificacion(regla="R28", motivo="Sustitución de flexiones profundas de rodilla con carga por variantes de rango controlado."))

    @Rule(PerfilBiomecanico(restriccion_muneca=True), NOT(AlertaSeguridad()), salience=50)
    def r29_pres_excl_muneca(self):
        self.declare(PrescripcionEntrenamiento(ejercicio_excluido="Press de Banca / Press Militar / Curl con Barra Recta / Flexiones / Fondos", ejercicio_reemplazo="Mancuernas en Agarre Neutro / Máquinas / Poleas"))
        self.declare(Justificacion(regla="R29", motivo="Eliminación de agarres que cargan la muñeca en extensión."))

    # =========================================================================
    # NIVEL 3: PRESCRIPCIÓN FINAL NUTRICIONAL (Saliencia 50)
    # =========================================================================
    @Rule(EstrategiaNutricional(enfoque='deficit_hipocalorico'), RestriccionNutricional(tipo='vegetarianismo'), NOT(AlertaSeguridad()), salience=50)
    def r19_pres_nut_deficit_veg(self):
        self.declare(PrescripcionNutricional(pauta="Déficit calórico vegetariano: Priorizar tofu, tempeh, legumbres, proteína aislada y fibras para saciedad con bajo aporte graso; controlar vitamina B12 y hierro."))
        self.declare(Justificacion(regla="R19", motivo="Ajuste de fuentes proteicas vegetales concentradas para lograr déficit sin perder masa magra."))

    @Rule(EstrategiaNutricional(enfoque='superavit_hipercalorico'), RestriccionNutricional(tipo='celiaquia'), NOT(AlertaSeguridad()), salience=50)
    def r20_pres_nut_sup_cel(self):
        self.declare(PrescripcionNutricional(pauta="Superávit sin TACC: Aumentar carbohidratos mediante arroz, quinoa, batata y harina de maíz; elegir productos certificados y evitar trigo, avena no certificada, cebada y centeno."))
        self.declare(Justificacion(regla="R20", motivo="Selección de carbohidratos calóricamente densos libres de gluten para superávit."))

    @Rule(EstrategiaNutricional(enfoque='deficit_hipocalorico'), NOT(RestriccionNutricional(tipo='vegetarianismo')), NOT(AlertaSeguridad()), salience=50)
    def r21_pres_nut_deficit_std(self):
        self.declare(PrescripcionNutricional(pauta="Priorizar proteína magra (pollo, huevos, pescados) y vegetales fibrosos. Reducir carbohidratos en comidas alejadas del entrenamiento."))
        self.declare(Justificacion(regla="R21", motivo="Recomendación estándar de déficit para optimizar saciedad y rendimiento."))

    @Rule(EstrategiaNutricional(enfoque='superavit_hipercalorico'), NOT(RestriccionNutricional(tipo='celiaquia')), NOT(AlertaSeguridad()), salience=50)
    def r22_pres_nut_sup_std(self):
        self.declare(PrescripcionNutricional(pauta="Superávit estándar: Aumentar la ingesta de carbohidratos complejos (avena, arroz, pasta) alrededor del entrenamiento para maximizar el rendimiento y la recuperación."))
        self.declare(Justificacion(regla="R22", motivo="Recomendación estándar de superávit para apoyar el crecimiento muscular."))

    @Rule(EstrategiaNutricional(enfoque='mantenimiento_calorico'), NOT(AlertaSeguridad()), salience=50)
    def r23_pres_nut_mant_std(self):
        self.declare(PrescripcionNutricional(pauta="Mantenimiento calórico: Balancear macronutrientes asegurando un aporte proteico adecuado para sostener la masa muscular y el nivel de fuerza."))
        self.declare(Justificacion(regla="R23", motivo="Recomendación de mantenimiento enfocada en sostener el rendimiento y la composición corporal actual."))

    # =========================================================================
    # NIVEL 3: ADAPTACIONES NUTRICIONALES COMPLEMENTARIAS (Saliencia 40)
    # Se suman a la pauta de la estrategia cuando no hay una regla específica
    # para esa combinación (R19 cubre déficit + vegetarianismo; R20, superávit + celiaquía).
    # =========================================================================
    @Rule(RestriccionNutricional(tipo='vegetarianismo'), NOT(RestriccionNutricional(tipo='veganismo')), EstrategiaNutricional(enfoque=MATCH.enf), TEST(lambda enf: enf != 'deficit_hipocalorico'), NOT(AlertaSeguridad()), salience=40)
    def r24_pres_nut_vegetariano(self, enf):
        self.declare(PrescripcionNutricional(pauta="Adaptación vegetariana: cubrir la proteína con legumbres, tofu, tempeh, huevos y lácteos, combinando legumbres con cereales; controlar vitamina B12 y hierro."))
        self.declare(Justificacion(regla="R24", motivo="Fuentes proteicas vegetales para sostener la estrategia calórica sin carne."))

    @Rule(RestriccionNutricional(tipo='celiaquia'), EstrategiaNutricional(enfoque=MATCH.enf), TEST(lambda enf: enf != 'superavit_hipercalorico'), NOT(AlertaSeguridad()), salience=40)
    def r25_pres_nut_celiaquia(self, enf):
        self.declare(PrescripcionNutricional(pauta="Adaptación sin TACC: elegir productos certificados y evitar trigo, avena no certificada, cebada y centeno; usar arroz, papa, batata, quinoa y maíz como fuente de carbohidratos."))
        self.declare(Justificacion(regla="R25", motivo="Exclusión del gluten para que la pauta sea segura en celiaquía."))

    @Rule(RestriccionNutricional(tipo='lactosa'), NOT(RestriccionNutricional(tipo='veganismo')), EstrategiaNutricional(), NOT(AlertaSeguridad()), salience=40)
    def r31_pres_nut_lactosa(self):
        self.declare(PrescripcionNutricional(pauta="Adaptación sin lactosa: usar leche y yogur deslactosados o bebidas vegetales fortificadas con calcio; los quesos duros estacionados se toleran mejor; si se usa proteína en polvo, que sea aislada de suero o vegetal."))
        self.declare(Justificacion(regla="R31", motivo="Reemplazo de los lácteos con lactosa sin perder el aporte de proteína y calcio."))

    @Rule(RestriccionNutricional(tipo='veganismo'), EstrategiaNutricional(), NOT(AlertaSeguridad()), salience=40)
    def r32_pres_nut_vegano(self):
        self.declare(PrescripcionNutricional(pauta="Adaptación vegana: cubrir la proteína con legumbres, tofu, tempeh y proteína vegetal en polvo, combinando legumbres con cereales; suplementar vitamina B12 y cuidar calcio, hierro y omega-3 (semillas de lino o chía, nueces)."))
        self.declare(Justificacion(regla="R32", motivo="Fuentes proteicas exclusivamente vegetales y suplementación de B12, que no aportan los alimentos de origen vegetal."))

    # =========================================================================
    # NIVEL 4: AJUSTE POR FATIGA O SALUD Y RECOMENDACIONES (Saliencia 45)
    # Refina la prescripción ya emitida: modifica el hecho en lugar de crear otro.
    # =========================================================================
    def _restar_una_serie(self, prescripcion, smin, smax):
        """Baja una serie por ejercicio (mínimo 2) y devuelve el texto nuevo."""
        nuevo_min, nuevo_max = max(2, smin - 1), max(2, smax - 1)
        texto = f"{nuevo_min} series" if nuevo_min == nuevo_max else f"{nuevo_min} a {nuevo_max} series"
        self.declare(VolumenAjustado())
        self.modify(prescripcion, series_min=nuevo_min, series_max=nuevo_max, series_por_grupo=texto)
        return texto

    @Rule(AS.prescripcion << PrescripcionEntrenamiento(esquema=W(), series_min=MATCH.smin, series_max=MATCH.smax),
          FatigaAcumulada(), Usuario(experiencia=MATCH.exp), TEST(lambda exp: exp != 'principiante'),
          NOT(VolumenAjustado()), NOT(AlertaSeguridad()), salience=45)
    def r34_ajuste_volumen_por_fatiga(self, prescripcion, smin, smax, exp):
        texto = self._restar_una_serie(prescripcion, smin, smax)
        self.declare(Justificacion(regla="R34", motivo=f"Una serie menos por ejercicio ({texto}) mientras dure la fatiga, para no acumular más de lo que se recupera."))

    @Rule(AS.prescripcion << PrescripcionEntrenamiento(esquema=W(), repeticiones=MATCH.reps), CondicionControlada(),
          TEST(lambda reps: int(reps.split()[0]) < 10), NOT(AlertaSeguridad()), salience=45)
    def r44_ajuste_repeticiones_por_salud(self, prescripcion, reps):
        self.modify(prescripcion, repeticiones="10 a 15 reps")
        self.declare(Justificacion(regla="R44", motivo="Más repeticiones con menos peso (10 a 15) por la condición de salud declarada."))

    # Saliencia 44: si R34 ya restó una serie por fatiga, no se resta otra.
    @Rule(AS.prescripcion << PrescripcionEntrenamiento(esquema=W(), series_min=MATCH.smin, series_max=MATCH.smax),
          CondicionControlada(), TEST(lambda smax: smax > 2),
          NOT(VolumenAjustado()), NOT(AlertaSeguridad()), salience=44)
    def r45_ajuste_volumen_por_salud(self, prescripcion, smin, smax):
        texto = self._restar_una_serie(prescripcion, smin, smax)
        self.declare(Justificacion(regla="R45", motivo=f"Una serie menos por ejercicio ({texto}) por la condición de salud declarada."))

    @Rule(Usuario(sueno=MATCH.horas), TEST(lambda horas: horas < SUENO_RECOMENDADO), NOT(AlertaSeguridad()), salience=45)
    def r35_recomendacion_sueno(self, horas):
        self.declare(Recomendacion(texto="Apuntar a dormir de 7 a 9 horas: la recuperación muscular y la regulación del apetito dependen del sueño. Ayudan un horario fijo para acostarse y levantarse, y evitar pantallas y cafeína en las horas previas."))
        self.declare(Justificacion(regla="R35", motivo="Recomendación de sueño por dormir menos de 7 horas."))

    @Rule(Usuario(estres='alto'), NOT(AlertaSeguridad()), salience=45)
    def r36_recomendacion_estres(self):
        self.declare(Recomendacion(texto="Con estrés alto conviene sumar actividad de baja intensidad (caminatas, movilidad, respiración), entrenar lejos del fallo y no agregar volumen hasta que baje."))
        self.declare(Justificacion(regla="R36", motivo="Recomendación de manejo del estrés por nivel de estrés alto."))

    # --- Menú de ejemplo ---

    @Rule(RestriccionSalud(tipo=MATCH.tipo), TEST(lambda tipo: tipo in CONDICIONES_SIN_MENU), NOT(AlertaSeguridad()), salience=30)
    def r46_menu_derivado(self, tipo):
        self.declare(IndicacionMenu(accion='derivar', texto=CONDICIONES_SIN_MENU[tipo]))
        self.declare(Justificacion(regla="R46", motivo="La alimentación es parte del tratamiento de la condición declarada: el menú lo define un profesional."))

    @Rule(RestriccionSalud(tipo='hipertension'), NOT(AlertaSeguridad()), salience=30)
    def r47_menu_con_poca_sal(self):
        self.declare(IndicacionMenu(accion='avisar', texto="Por la presión alta, cociná sin agregar sal y elegí los productos envasados con menos sodio (pan, atún)."))
        self.declare(Justificacion(regla="R47", motivo="Con presión alta conviene limitar la sal."))

    @Rule(RestriccionNutricional(tipo='celiaquia'), NOT(AlertaSeguridad()), salience=30)
    def r48_menu_sin_tacc(self):
        self.declare(IndicacionMenu(accion='avisar', texto="Todos los productos envasados, también los que no llevan harina, tienen que tener el logo sin TACC o sin gluten."))
        self.declare(Justificacion(regla="R48", motivo="En celiaquía, un producto sin harina puede tener gluten por contaminación."))

    @Rule(EstrategiaNutricional(enfoque='deficit_hipocalorico'), NOT(IndicacionMenu(accion='derivar')), NOT(AlertaSeguridad()), salience=29)
    def r54_platos_saciantes(self):
        self.declare(IndicacionMenu(accion='elegir', enfoque='saciante', texto="Platos con mucha verdura, legumbres, fruta entera y proteína magra: llenan más con menos calorías. La proteína va repartida en las cuatro comidas para cuidar el músculo mientras bajás de peso."))
        self.declare(Justificacion(regla="R54", motivo="Para bajar de peso conviene elegir platos con pocas calorías por gramo y proteína en cada comida."))

    @Rule(EstrategiaNutricional(enfoque=MATCH.enfoque), TEST(lambda enfoque: enfoque != 'deficit_hipocalorico'), NOT(IndicacionMenu(accion='derivar')), NOT(AlertaSeguridad()), salience=29)
    def r55_platos_energeticos(self, enfoque):
        self.declare(IndicacionMenu(accion='elegir', enfoque='energetico', texto="Platos con más cereales, papa, batata y fruta, para tener energía al entrenar. La proteína va repartida en las cuatro comidas para ayudar a recuperar y ganar músculo."))
        self.declare(Justificacion(regla="R55", motivo="Sin déficit de calorías, los platos con más carbohidratos ayudan a rendir en el entrenamiento."))

    # --- Progresión: una sola por plan. Gana la primera que corresponde, de más cuidadosa a menos. ---

    @Rule(CondicionControlada(), NOT(Progresion()), NOT(AlertaSeguridad()), salience=28)
    def r49_progresion_por_salud(self):
        self.declare(Progresion(semanas=4, ritmo='cuidado'))
        self.declare(Justificacion(regla="R49", motivo="Con una condición de salud se avanza de a poco, lejos del fallo y con descarga cada 4 semanas."))

    @Rule(FatigaAcumulada(), NOT(Progresion()), NOT(AlertaSeguridad()), salience=27)
    def r50_progresion_por_fatiga(self):
        self.declare(Progresion(semanas=4, ritmo='cuidado'))
        self.declare(Justificacion(regla="R50", motivo="Con poco sueño o estrés alto conviene descargar antes: cada 4 semanas."))

    @Rule(Usuario(experiencia='principiante'), NOT(Progresion()), NOT(AlertaSeguridad()), salience=26)
    def r51_progresion_principiante(self):
        self.declare(Progresion(semanas=6, ritmo='gradual'))
        self.declare(Justificacion(regla="R51", motivo="Un principiante entrena con menos carga y tarda más en acumular fatiga: la descarga llega a las 6 semanas."))

    @Rule(Usuario(experiencia=MATCH.exp), TEST(lambda exp: exp != 'principiante'), NOT(Progresion()), NOT(AlertaSeguridad()), salience=25)
    def r52_progresion_estandar(self, exp):
        self.declare(Progresion(semanas=5, ritmo='normal'))
        self.declare(Justificacion(regla="R52", motivo="Con más volumen y peso, cuatro semanas de avance y una de descarga."))

    @Rule(AS.progresion << Progresion(ritmo=MATCH.ritmo), PerfilBiomecanico(), TEST(lambda ritmo: ritmo != 'cuidado'), NOT(AlertaSeguridad()), salience=24)
    def r53_progresion_por_lesion(self, progresion, ritmo):
        self.modify(progresion, ritmo='cuidado')
        self.declare(Justificacion(regla="R53", motivo="Con una lesión o restricción, el peso sube como mucho un 5 % y se dejan siempre 3 repeticiones en reserva."))
