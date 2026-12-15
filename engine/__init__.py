# Parche de compatibilidad: experta usa alias de collections que Python 3.10+ movió a collections.abc.
# Va en el paquete para que se aplique antes de cualquier import de experta (app, reglas o pruebas).
import collections
import collections.abc

for _nombre in ["Mapping", "MutableMapping", "Iterable", "Sequence"]:
    if not hasattr(collections, _nombre):
        setattr(collections, _nombre, getattr(collections.abc, _nombre))
