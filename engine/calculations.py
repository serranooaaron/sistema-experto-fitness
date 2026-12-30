# engine/calculations.py
# Cálculos metabólicos base: Mifflin-St Jeor para la tasa metabólica basal (TMB),
# factor de actividad para el gasto diario (TDEE) y reparto de macronutrientes.

FACTORES_ACTIVIDAD = {
    'sedentario': 1.2,
    'ligero': 1.375,
    'moderado': 1.55,
    'fuerte': 1.725,
}

# Ajuste calórico y proteína por kg según el objetivo. Fuerza y mantenimiento son
# normocalóricos, igual que la estrategia que infiere la regla R12b.
AJUSTES_OBJETIVO = {
    'hipertrofia': (300, 2.0),
    'perdidagrasa': (-400, 2.2),
    'fuerza': (0, 1.8),
    'mantenimiento': (0, 1.6),
}

IMC_REFERENCIA = 25        # la proteína se calcula sobre el peso que corresponde a este IMC como máximo
PORCENTAJE_GRASAS = 0.25   # de las calorías objetivo
PORCENTAJE_MIN_CARBOS = 0.20


def objetivo_calorico(objetivo, hechos):
    """Objetivo con el que se calculan las calorías: con bajo peso, el motor cambia el déficit por mantenimiento."""
    enfoques = [h['enfoque'] for h in hechos if 'enfoque' in h]
    if objetivo == 'perdidagrasa' and 'mantenimiento_calorico' in enfoques:
        return 'mantenimiento'
    return objetivo


def calcular_metabolismo(edad, peso_kg, altura_cm, sexo, nivel_actividad, objetivo):
    if sexo.lower() == 'masculino':
        tmb = (10 * peso_kg) + (6.25 * altura_cm) - (5 * edad) + 5
    else:
        tmb = (10 * peso_kg) + (6.25 * altura_cm) - (5 * edad) - 161

    tdee = tmb * FACTORES_ACTIVIDAD.get(nivel_actividad, 1.2)
    ajuste, proteina_g_kg = AJUSTES_OBJETIVO.get(objetivo, (0, 1.6))
    notas = []

    calorias_target = tdee + ajuste
    if calorias_target < tmb:
        calorias_target = tmb
        notas.append("El déficit se limitó a la tasa metabólica basal para no comer por debajo de lo que el cuerpo gasta en reposo.")

    # Con sobrepeso, la proteína por kg de peso total sobrestima la necesidad real:
    # se usa el peso que correspondería a un IMC de 25.
    altura_m = altura_cm / 100
    peso_referencia = min(peso_kg, IMC_REFERENCIA * altura_m ** 2)
    if peso_referencia < peso_kg:
        notas.append(f"La proteína se calculó sobre un peso de referencia de {round(peso_referencia)} kg (IMC 25).")

    proteinas_g = peso_referencia * proteina_g_kg
    grasas_g = (calorias_target * PORCENTAJE_GRASAS) / 9

    # Las calorías que quedan van a carbohidratos, con un piso del 20 %.
    carbos_min_g = calorias_target * PORCENTAJE_MIN_CARBOS / 4
    carbos_g = (calorias_target - proteinas_g * 4 - grasas_g * 9) / 4
    if carbos_g < carbos_min_g:
        carbos_g = carbos_min_g
        proteinas_g = (calorias_target - grasas_g * 9 - carbos_g * 4) / 4
        notas.append("La proteína se ajustó para que los carbohidratos no bajen del 20 % de las calorías.")

    return {
        'tmb': round(tmb),
        'tdee': round(tdee),
        'calorias_target': round(calorias_target),
        'proteinas_g': round(proteinas_g),
        'grasas_g': round(grasas_g),
        'carbos_g': round(carbos_g),
        'notas': notas,
    }
