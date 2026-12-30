# engine/alimentos.py
# Tabla de alimentos del menú de ejemplo. Los valores son por 100 g y salen de USDA FoodData Central,
# base SR Legacy (dominio público): https://fdc.nal.usda.gov. El campo fdc es el código de cada alimento ahí.

from collections import namedtuple

# corto: cómo se lo llama en el nombre de un plato
# contiene: lo que impide usarlo con una restricción (carne, huevo, lacteo, gluten)
# paso: de a cuántos gramos cambia la porción
# medida: cómo se nombra cada paso, en singular y plural; 'ml' para líquidos (1 ml pesa casi 1 g)
# vegetal: si cuenta como verdura o fruta (la papa, la batata y las legumbres no cuentan)
Alimento = namedtuple('Alimento', 'nombre corto kcal proteinas carbos grasas fibra paso medida contiene vegetal fdc')


def _a(nombre, corto, kcal, proteinas, carbos, grasas, fibra, fdc, paso=10, medida=None, contiene=(), vegetal=False):
    return Alimento(nombre, corto, kcal, proteinas, carbos, grasas, fibra, paso, medida, frozenset(contiene), vegetal, fdc)


UNIDAD = ('unidad', 'unidades')
MEDIA = ('media unidad', 'medias unidades')

ALIMENTOS = {
    # Proteínas
    'pollo': _a('Pechuga de pollo sin piel, cocida', 'pollo', 165, 31.0, 0, 3.57, 0, 171477, contiene=['carne']),
    'carne': _a('Carne vacuna magra (peceto), cocida', 'carne magra', 163, 29.8, 0, 3.9, 0, 170633, contiene=['carne']),
    # El valor es el del bacalao: la merluza no está en la tabla y es un pescado magro parecido
    'pescado': _a('Merluza u otro pescado blanco, cocido', 'merluza', 105, 22.8, 0, 0.86, 0, 171956, contiene=['carne']),
    'atun': _a('Atún al natural, escurrido', 'atún', 86, 19.4, 0, 0.96, 0, 173709, contiene=['carne']),
    'huevo': _a('Huevo', 'huevo', 155, 12.6, 1.12, 10.6, 0, 173424, 50, UNIDAD, ['huevo']),
    'clara': _a('Clara de huevo', 'claras', 52, 10.9, 0.73, 0.17, 0, 172183, 33, ('clara', 'claras'), ['huevo']),
    'tofu': _a('Tofu firme', 'tofu', 144, 17.3, 2.78, 8.72, 2.3, 172475),
    'proteina_soja': _a('Proteína de soja aislada en polvo', 'proteína de soja', 335, 88.3, 0, 3.39, 0, 174276, 5),
    # Legumbres
    'lentejas': _a('Lentejas cocidas', 'lentejas', 116, 9.02, 20.1, 0.38, 7.9, 172421, 20),
    'garbanzos': _a('Garbanzos cocidos', 'garbanzos', 164, 8.86, 27.4, 2.59, 7.6, 173757, 20),
    'porotos': _a('Porotos negros cocidos', 'porotos negros', 132, 8.86, 23.7, 0.54, 8.7, 173735, 20),
    # Lácteos y su reemplazo
    'leche': _a('Leche descremada', 'leche', 34, 3.37, 4.96, 0.08, 0, 171269, 50, 'ml', contiene=['lacteo']),
    'yogur': _a('Yogur natural descremado', 'yogur', 56, 5.73, 7.68, 0.18, 0, 170887, 25, contiene=['lacteo']),
    'ricota': _a('Ricota semidescremada', 'ricota', 138, 11.4, 5.14, 7.91, 0, 171248, contiene=['lacteo']),
    'bebida_soja': _a('Bebida de soja sin azúcar, con calcio', 'bebida de soja', 33, 2.86, 1.74, 1.61, 0.5, 175215, 50, 'ml'),
    # Cereales, papa y batata
    'avena': _a('Avena arrollada, en seco', 'avena', 379, 13.2, 67.7, 6.52, 10.1, 173904, contiene=['gluten']),
    # Los panes envasados suelen llevar leche o suero
    'pan': _a('Pan integral', 'pan integral', 252, 12.4, 42.7, 3.5, 6.0, 172688, 30, ('rebanada', 'rebanadas'), ['gluten', 'lacteo']),
    'galletas_arroz': _a('Galletas de arroz sin sal', 'galletas de arroz', 387, 8.2, 81.5, 2.8, 4.2, 170250, 9, UNIDAD),
    'arroz': _a('Arroz blanco cocido', 'arroz', 130, 2.69, 28.2, 0.28, 0.4, 169757, 20),
    'arroz_integral': _a('Arroz integral cocido', 'arroz integral', 123, 2.74, 25.6, 0.97, 1.6, 169704, 20),
    'fideos': _a('Fideos cocidos', 'fideos', 158, 5.8, 30.9, 0.93, 1.8, 169737, 20, contiene=['gluten']),
    'papa': _a('Papa cocida', 'papa', 86, 1.71, 20.0, 0.1, 1.8, 170440, 25),
    'batata': _a('Batata cocida', 'batata', 76, 1.37, 17.7, 0.14, 2.5, 168484, 25),
    # Verduras
    'zanahoria': _a('Zanahoria cruda', 'zanahoria', 41, 0.93, 9.58, 0.24, 2.8, 170393, 25, vegetal=True),
    'tomate': _a('Tomate', 'tomate', 18, 0.88, 3.89, 0.2, 1.2, 170457, 25, vegetal=True),
    'brocoli': _a('Brócoli cocido', 'brócoli', 35, 2.38, 7.18, 0.41, 3.3, 169967, 25, vegetal=True),
    'espinaca': _a('Espinaca cruda', 'espinaca', 23, 2.86, 3.63, 0.39, 2.2, 168462, 25, vegetal=True),
    'lechuga': _a('Lechuga', 'lechuga', 15, 1.36, 2.87, 0.15, 1.3, 169249, 25, vegetal=True),
    'calabaza': _a('Calabaza cocida', 'calabaza', 40, 0.9, 10.5, 0.09, 3.2, 169296, 25, vegetal=True),
    'zapallito': _a('Zapallitos cocidos', 'zapallitos', 15, 1.14, 2.69, 0.36, 1.0, 169292, 25, vegetal=True),
    'morron': _a('Morrón rojo', 'morrón', 26, 0.99, 6.03, 0.3, 2.1, 170108, 25, vegetal=True),
    'cebolla': _a('Cebolla', 'cebolla', 40, 1.1, 9.34, 0.1, 1.7, 170000, 25, vegetal=True),
    # Frutas
    'banana': _a('Banana', 'banana', 89, 1.09, 22.8, 0.33, 2.6, 173944, 60, MEDIA, vegetal=True),
    'manzana': _a('Manzana con cáscara', 'manzana', 52, 0.26, 13.8, 0.17, 2.4, 171688, 90, MEDIA, vegetal=True),
    'naranja': _a('Naranja', 'naranja', 47, 0.94, 11.8, 0.12, 2.4, 169097, 70, MEDIA, vegetal=True),
    'frutillas': _a('Frutillas', 'frutillas', 32, 0.67, 7.68, 0.3, 2.0, 167762, 25, vegetal=True),
    # Grasas
    'palta': _a('Palta', 'palta', 160, 2.0, 8.53, 14.7, 6.7, 171705),
    'nueces': _a('Nueces', 'nueces', 654, 15.2, 13.7, 65.2, 6.7, 170187, 5),
    'mani': _a('Pasta de maní sin sal', 'pasta de maní', 598, 22.2, 22.3, 51.4, 5.0, 172470, 5),
    'aceite': _a('Aceite de oliva', 'aceite de oliva', 884, 0, 0, 100, 0, 171413, 5, ('cucharadita', 'cucharaditas')),
}
