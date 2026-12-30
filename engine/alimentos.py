# engine/alimentos.py
# Tabla de alimentos del menú de ejemplo. Los valores son por 100 g y salen de USDA FoodData Central,
# base SR Legacy (dominio público): https://fdc.nal.usda.gov. El campo fdc es el código de cada alimento ahí.

from collections import namedtuple

# contiene: lo que impide usarlo con una restricción (carne, huevo, lacteo, gluten)
# paso: de a cuántos gramos cambia la porción
# medida: cómo se nombra cada paso, en singular y plural; 'ml' para líquidos (1 ml pesa casi 1 g)
Alimento = namedtuple('Alimento', 'nombre kcal proteinas carbos grasas paso medida contiene fdc')


def _a(nombre, kcal, proteinas, carbos, grasas, fdc, paso=10, medida=None, contiene=()):
    return Alimento(nombre, kcal, proteinas, carbos, grasas, paso, medida, frozenset(contiene), fdc)


ALIMENTOS = {
    'pollo': _a('Pechuga de pollo sin piel, cocida', 165, 31.0, 0, 3.57, 171477, contiene=['carne']),
    # El valor es el del bacalao: la merluza no está en la tabla y es un pescado magro parecido
    'pescado': _a('Merluza u otro pescado blanco, cocido', 105, 22.8, 0, 0.86, 171956, contiene=['carne']),
    'huevo': _a('Huevo duro', 155, 12.6, 1.12, 10.6, 173424, 50, ('unidad', 'unidades'), ['huevo']),
    'tofu': _a('Tofu firme', 144, 17.3, 2.78, 8.72, 172475),
    'lentejas': _a('Lentejas cocidas', 116, 9.02, 20.1, 0.38, 172421, 20),
    'proteina_soja': _a('Proteína de soja aislada en polvo', 335, 88.3, 0, 3.39, 174276, 5),
    'leche': _a('Leche descremada', 34, 3.37, 4.96, 0.08, 171269, 50, 'ml', contiene=['lacteo']),
    'yogur': _a('Yogur natural descremado', 56, 5.73, 7.68, 0.18, 170887, 25, contiene=['lacteo']),
    'bebida_soja': _a('Bebida de soja sin azúcar, con calcio', 33, 2.86, 1.74, 1.61, 175215, 50, 'ml'),
    'avena': _a('Avena arrollada, en seco', 379, 13.2, 67.7, 6.52, 173904, contiene=['gluten']),
    # Los panes envasados suelen llevar leche o suero
    'pan': _a('Pan integral', 252, 12.4, 42.7, 3.5, 172688, 30, ('rebanada', 'rebanadas'), ['gluten', 'lacteo']),
    'galletas_arroz': _a('Galletas de arroz sin sal', 387, 8.2, 81.5, 2.8, 170250, 9, ('unidad', 'unidades')),
    'arroz': _a('Arroz blanco cocido', 130, 2.69, 28.2, 0.28, 169757, 20),
    'papa': _a('Papa hervida', 86, 1.71, 20.0, 0.1, 170440, 25),
    'zanahoria': _a('Zanahoria cruda', 41, 0.93, 9.58, 0.24, 170393, 25),
    'tomate': _a('Tomate', 18, 0.88, 3.89, 0.2, 170457, 25),
    'brocoli': _a('Brócoli cocido', 35, 2.38, 7.18, 0.41, 169967, 25),
    'banana': _a('Banana', 89, 1.09, 22.8, 0.33, 173944, 60, ('media unidad', 'medias unidades')),
    'manzana': _a('Manzana con cáscara', 52, 0.26, 13.8, 0.17, 171688, 90, ('media unidad', 'medias unidades')),
    'nueces': _a('Nueces', 654, 15.2, 13.7, 65.2, 170187, 5),
    'mani': _a('Pasta de maní sin sal', 598, 22.2, 22.3, 51.4, 172470, 5),
    'aceite': _a('Aceite de oliva', 884, 0, 0, 100, 171413, 5, ('cucharadita', 'cucharaditas')),
}
