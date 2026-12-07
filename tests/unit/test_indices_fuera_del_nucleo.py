"""R12 y AUD-E2 (H07): toda clave foránea de las tablas de caso tiene índice.

El índice empieza por la columna de la clave. SQLite no indexa solo las claves foráneas: sin índice,
borrar o consultar por el padre recorre toda la tabla hija. La regla vive en `_sin_indice` y se mira
dos veces: en cada metadata de caso fuera del núcleo (R12, tarea 23 de D-1) y en `core.models`
(AUD-E2, parte 1, con el aval del tutor). `instalacion.db` queda fuera (otra línea).
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import MetaData

from migraciones.metadatos import METADATAS_CASO

NUCLEO, *FUERA_DEL_NUCLEO = METADATAS_CASO  # [0] es core.models


def _sin_indice(metadatas: Iterable[MetaData]) -> list[str]:
    faltan: list[str] = []
    for metadata in metadatas:
        for tabla in metadata.tables.values():
            cubiertas = {tuple(c.name for c in i.columns)[:1] for i in tabla.indexes}
            cubiertas |= {tuple(c.name for c in tabla.primary_key.columns)[:1]}
            for u in tabla.constraints:
                if u.__class__.__name__ == "UniqueConstraint":
                    cubiertas.add(tuple(c.name for c in u.columns)[:1])
            faltan += [
                f"{tabla.name}.{fk.parent.name}"
                for fk in tabla.foreign_keys
                if (fk.parent.name,) not in cubiertas
            ]
    return sorted(faltan)


def test_toda_clave_foranea_fuera_del_nucleo_tiene_indice() -> None:
    assert _sin_indice(FUERA_DEL_NUCLEO) == []


def test_toda_clave_foranea_del_nucleo_tiene_indice() -> None:
    assert _sin_indice([NUCLEO]) == []
