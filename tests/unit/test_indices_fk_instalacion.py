"""R12 (H07): toda clave foránea de `instalacion.db` tiene un índice que empieza por ella.

Complementa `test_indices_fuera_del_nucleo.py` (casos) con las `MetaData` de la instalación
(`METADATAS_INSTALACION`). SQLite no indexa solo las claves foráneas: sin índice, borrar o consultar
por el padre recorre toda la tabla hija. Cuentan como índice: uno declarado, una clave primaria
cuya primera columna es la foránea y una restricción única que empieza por ella (SQLite crea su
índice). La prueba no lleva excepciones.
"""

from __future__ import annotations

from migraciones.metadatos import METADATAS_INSTALACION


def _sin_indice() -> list[str]:
    faltan: list[str] = []
    for metadata in METADATAS_INSTALACION:
        for tabla in metadata.tables.values():
            cubiertas = {tuple(c.name for c in i.columns)[:1] for i in tabla.indexes}
            cubiertas.add(tuple(c.name for c in tabla.primary_key.columns)[:1])
            for u in tabla.constraints:
                if u.__class__.__name__ == "UniqueConstraint":
                    cubiertas.add(tuple(c.name for c in u.columns)[:1])
            faltan += [
                f"{tabla.name}.{fk.parent.name}"
                for fk in tabla.foreign_keys
                if (fk.parent.name,) not in cubiertas
            ]
    return sorted(faltan)


def test_el_modelo_indexa_toda_clave_foranea_de_la_instalacion() -> None:
    assert _sin_indice() == []
