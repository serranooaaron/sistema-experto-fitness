# engine/platos.py
# Platos del menú de ejemplo, según lo que pide el objetivo. Cada enfoque tiene dos opciones de día completo.
#
# - 'saciante' (para bajar de peso): mucha verdura, legumbres, fruta entera y proteína magra. Ocupan más
#   lugar en el plato con menos calorías por gramo.
# - 'energetico' (para ganar músculo, fuerza o mantenerse): más cereales, papa, batata y fruta.
#
# La selección de platos es criterio del proyecto; las fuentes de cada enfoque están en el README.

from collections import namedtuple

# nombre: puede llevar {0}, {1}... con el alimento que quedó en ese lugar
# ingredientes: (opciones en orden de preferencia, porción de partida, mínimo, máximo), en gramos.
#   Se usa la primera opción que admitan las restricciones. Un mínimo de 0 significa que puede no aparecer,
#   así que ese alimento no va en el nombre del plato.
Plato = namedtuple('Plato', 'nombre preparacion ingredientes')

ACEITE = (('aceite',), 5, 5, 25)

# En cada comida, los platos van en orden de preferencia: se usa el primero que admitan las restricciones
PLATOS = {
    'saciante': [
        {
            'Desayuno': [
                Plato('Omelette de espinaca con {3}', "Batí el huevo con las claras y cocinalo con la espinaca en una sartén antiadherente.", [
                    (('huevo',), 50, 50, 150), (('clara',), 99, 0, 132), (('espinaca',), 50, 50, 100),
                    (('pan', 'galletas_arroz'), 45, 18, 120), (('naranja',), 140, 70, 280)]),
                Plato('Revuelto de tofu y espinaca con {2}', "Desarmá el tofu con un tenedor y saltealo con la espinaca y cúrcuma o pimentón.", [
                    (('tofu',), 120, 50, 200), (('espinaca',), 50, 50, 100),
                    (('pan', 'galletas_arroz'), 45, 18, 120), (('naranja',), 140, 70, 280)]),
            ],
            'Almuerzo': [
                Plato('Ensalada completa de {0} y garbanzos', "Serví todo frío o tibio, con limón o vinagre y el aceite medido con cuchara.", [
                    (('pollo', 'tofu'), 130, 80, 280), (('garbanzos',), 100, 60, 260), (('lechuga',), 75, 50, 100),
                    (('tomate',), 125, 100, 200), (('zanahoria',), 50, 50, 100), ACEITE]),
            ],
            'Merienda': [
                Plato('{0} con frutillas y {2}', "Si no conseguís frutillas, usá otra fruta de estación entera, no jugo.", [
                    (('yogur', 'bebida_soja'), 250, 200, 400), (('frutillas',), 150, 100, 250),
                    (('avena', 'galletas_arroz'), 30, 18, 90), (('nueces',), 10, 0, 35)]),
            ],
            'Cena': [
                Plato('{0} al horno con calabaza y brócoli', "Horneá con limón, ajo y hierbas; agregá el aceite al servir.", [
                    (('pescado',), 180, 120, 300), (('calabaza',), 200, 150, 300), (('brocoli',), 150, 100, 200),
                    (('papa',), 75, 0, 400), ACEITE]),
                Plato('Guiso de {0} con calabaza y brócoli', "Cociná las verduras con ajo y laurel, y sumá las lentejas ya cocidas al final.", [
                    (('lentejas',), 200, 120, 400), (('calabaza',), 150, 100, 300), (('brocoli',), 150, 100, 200),
                    (('tofu',), 80, 0, 200), ACEITE]),
            ],
        },
        {
            'Desayuno': [
                Plato('{0} con ricota y tomate', "Untá la ricota, sumá el tomate en rodajas y orégano. Acompañá con la leche, sola o con café.", [
                    (('pan', 'galletas_arroz'), 60, 27, 120), (('ricota',), 80, 50, 150), (('tomate',), 75, 50, 100),
                    (('leche',), 200, 200, 400), (('manzana',), 90, 90, 180)]),
                Plato('{0} con garbanzos pisados y tomate', "Pisá los garbanzos con limón y comino para untar.", [
                    (('pan', 'galletas_arroz'), 45, 18, 120), (('garbanzos',), 80, 40, 160), (('tomate',), 75, 50, 100),
                    (('bebida_soja',), 250, 200, 400), (('manzana',), 90, 90, 180)]),
            ],
            'Almuerzo': [
                Plato('Salteado de {0}, zapallitos y morrón con arroz integral', "Cortá todo en tiras y salteá a fuego fuerte; el arroz va aparte.", [
                    (('carne', 'tofu'), 130, 80, 280), (('zapallito',), 150, 100, 250), (('morron',), 75, 50, 100),
                    (('cebolla',), 50, 25, 75), (('arroz_integral',), 100, 60, 400), ACEITE]),
            ],
            'Merienda': [
                Plato('Sándwich de {0}, lechuga y tomate', "Escurrí bien el atún y mezclalo con limón o mostaza en lugar de mayonesa.", [
                    (('atun',), 90, 60, 180), (('pan',), 60, 60, 120), (('lechuga',), 25, 25, 50),
                    (('tomate',), 50, 50, 100), (('banana',), 60, 60, 180)]),
                Plato('Galletas de arroz con {0} y tomate', "Escurrí bien el atún y mezclalo con limón o mostaza en lugar de mayonesa.", [
                    (('atun',), 90, 60, 180), (('galletas_arroz',), 27, 18, 90), (('lechuga',), 25, 25, 50),
                    (('tomate',), 50, 50, 100), (('banana',), 60, 60, 180)]),
                Plato('{0} con frutillas y nueces', "Serví la fruta entera o en trozos: llena más que en jugo.", [
                    (('yogur', 'bebida_soja'), 300, 200, 400), (('frutillas',), 150, 100, 250),
                    (('banana',), 60, 60, 180), (('nueces',), 10, 5, 35)]),
            ],
            'Cena': [
                Plato('Porotos negros salteados con {1}, morrón y espinaca', "Salteá las verduras, sumá los porotos ya cocidos y terminá con el huevo o el tofu arriba.", [
                    (('porotos',), 140, 80, 320), (('huevo', 'tofu'), 100, 50, 150), (('clara',), 66, 0, 132),
                    (('morron',), 75, 50, 100), (('espinaca',), 75, 50, 100), (('tomate',), 100, 50, 150), ACEITE]),
            ],
        },
    ],
    'energetico': [
        {
            'Desayuno': [
                Plato('Avena con {1}, banana y pasta de maní', "Cociná la avena 5 minutos y sumá la banana en rodajas y el maní. Si lleva huevo, va aparte.", [
                    (('avena',), 60, 30, 150), (('leche', 'bebida_soja'), 300, 200, 500),
                    (('banana',), 120, 60, 240), (('mani',), 15, 5, 40), (('huevo',), 50, 0, 100)]),
                Plato('Galletas de arroz con pasta de maní y banana', "Untá las galletas y sumá la banana en rodajas. Acompañá con la bebida; si lleva huevo, va aparte.", [
                    (('galletas_arroz',), 54, 27, 126), (('leche', 'bebida_soja'), 300, 200, 500),
                    (('banana',), 120, 60, 240), (('mani',), 15, 5, 40), (('huevo',), 50, 0, 100)]),
            ],
            'Almuerzo': [
                Plato('Bowl de arroz integral con {0} y verduras', "Armalo con el arroz de base, la carne o el tofu en tiras y las verduras arriba.", [
                    (('carne', 'tofu'), 150, 60, 280), (('arroz_integral',), 220, 100, 520), (('morron',), 75, 50, 100),
                    (('zanahoria',), 50, 50, 100), (('brocoli',), 75, 50, 100), (('aceite',), 10, 5, 25)]),
            ],
            'Merienda': [
                Plato('{0} con {1}, manzana y nueces', "Se puede preparar antes y llevar en un frasco.", [
                    (('yogur', 'bebida_soja'), 250, 200, 450), (('avena', 'galletas_arroz'), 40, 18, 120),
                    (('manzana',), 180, 90, 360), (('nueces',), 15, 5, 45)]),
            ],
            'Cena': [
                Plato('{0} con papas y ensalada', "Al horno con limón y hierbas; las papas, hervidas o al horno con el aceite medido.", [
                    (('pescado',), 180, 80, 320), (('papa',), 250, 100, 600), (('tomate',), 100, 75, 150),
                    (('lechuga',), 50, 50, 100), (('aceite',), 10, 5, 25)]),
                Plato('Guiso de {0} con papas y zanahoria', "Cociná las verduras con ajo y laurel, y sumá las lentejas ya cocidas al final.", [
                    (('lentejas',), 200, 120, 400), (('papa',), 150, 75, 500), (('zanahoria',), 75, 50, 100),
                    (('tomate',), 75, 50, 150), (('cebolla',), 50, 25, 75), (('tofu',), 80, 0, 200), (('aceite',), 10, 5, 25)]),
            ],
        },
        {
            'Desayuno': [
                Plato('{0} con huevo revuelto y palta', "Revolvé el huevo a fuego bajo y usá la palta en lugar de manteca.", [
                    (('pan', 'galletas_arroz'), 60, 27, 150), (('huevo',), 100, 50, 150), (('clara',), 33, 0, 132),
                    (('palta',), 40, 20, 80), (('naranja',), 140, 70, 280), (('leche', 'bebida_soja'), 200, 150, 400)]),
                Plato('{0} con tofu revuelto y palta', "Desarmá el tofu con un tenedor y saltealo con cúrcuma o pimentón.", [
                    (('pan', 'galletas_arroz'), 60, 27, 150), (('tofu',), 120, 50, 200), (('palta',), 30, 20, 60),
                    (('naranja',), 140, 70, 280), (('bebida_soja',), 200, 150, 400)]),
            ],
            'Almuerzo': [
                Plato('{1} con pollo y salsa de tomate', "Hacé la salsa con el tomate, la zanahoria rallada y la cebolla, a fuego lento.", [
                    (('pollo',), 140, 60, 300), (('fideos', 'arroz'), 200, 80, 460), (('tomate',), 150, 100, 200),
                    (('zanahoria',), 50, 25, 75), (('cebolla',), 50, 25, 75), (('aceite',), 10, 5, 25)]),
                Plato('{1} con boloñesa de lentejas', "Hacé la salsa con el tomate, la zanahoria rallada y la cebolla, a fuego lento. Sumá las lentejas y el tofu desarmado.", [
                    (('lentejas',), 160, 60, 340), (('fideos', 'arroz'), 180, 60, 460), (('tomate',), 150, 100, 200),
                    (('zanahoria',), 50, 25, 75), (('cebolla',), 50, 25, 75), (('tofu',), 60, 30, 200), ACEITE]),
            ],
            'Merienda': [
                Plato('Sándwich de {0} y tomate, con banana', "Escurrí bien el atún. Se puede preparar a la mañana y llevar en frío.", [
                    (('atun',), 90, 40, 180), (('pan',), 60, 60, 180), (('tomate',), 50, 50, 100),
                    (('palta',), 20, 0, 60), (('banana',), 120, 60, 240)]),
                Plato('Galletas de arroz con {0} y tomate, con banana', "Escurrí bien el atún. Se puede preparar a la mañana y llevar en frío.", [
                    (('atun',), 90, 40, 180), (('galletas_arroz',), 36, 18, 126), (('tomate',), 50, 50, 100),
                    (('palta',), 20, 0, 60), (('banana',), 120, 60, 240)]),
                Plato('Licuado de {0}, banana y pasta de maní', "Licuá todo con hielo.", [
                    (('leche', 'bebida_soja'), 350, 250, 500), (('banana',), 120, 60, 240),
                    (('mani',), 20, 5, 45), (('avena', 'galletas_arroz'), 30, 18, 100)]),
            ],
            'Cena': [
                Plato('{0} al horno con batata y brócoli', "Horneá la carne y la batata juntas; el brócoli, al vapor y al dente.", [
                    (('carne',), 150, 60, 300), (('batata',), 250, 100, 600), (('brocoli',), 150, 100, 200),
                    (('aceite',), 10, 5, 25)]),
                Plato('Porotos negros con arroz, palta y morrón', "Salteá el morrón con la cebolla, sumá los porotos ya cocidos y serví sobre el arroz.", [
                    (('porotos',), 200, 120, 400), (('arroz',), 150, 80, 460), (('morron',), 75, 50, 100),
                    (('tomate',), 75, 50, 100), (('cebolla',), 50, 25, 75), (('palta',), 30, 20, 70), (('tofu',), 80, 0, 200), ACEITE]),
            ],
        },
    ],
}

COMIDAS = ('Desayuno', 'Almuerzo', 'Merienda', 'Cena')

# Sin carne o sin lácteos, la proteína en polvo completa lo que no alcanzan a cubrir los demás alimentos
SUPLEMENTO = {'Desayuno': (('proteina_soja',), 0, 0, 60), 'Merienda': (('proteina_soja',), 0, 0, 60)}
