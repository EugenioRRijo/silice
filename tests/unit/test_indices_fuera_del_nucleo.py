"""R12 (H07): toda clave foránea de las tablas de caso fuera de `core/` tiene un índice que empieza por ella.

SQLite no indexa solo las claves foráneas: sin índice, borrar o consultar por el padre recorre toda la
tabla hija. La prueba mira el esquema que entrega `create_all` de cada metadata de caso distinta del
núcleo (`core.models`, que espera el aval AUD-E2) y las instalaciones quedan fuera (otra línea).
"""

from __future__ import annotations

from migraciones.metadatos import METADATAS_CASO


def _sin_indice() -> list[str]:
    faltan: list[str] = []
    for metadata in METADATAS_CASO[1:]:  # [0] es core.models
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
    assert _sin_indice() == []
