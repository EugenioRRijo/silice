"""Membresía por caso: quién entra en cada carpeta de trabajo (R7, H11; tarea 25 de D-1).

Especificación `docs/especificaciones/2026-12-05-membresia-por-caso-design.md`. Una carpeta con
miembros queda para ellos y para quien revisa o administra; una sin miembros sigue abierta.

`caso_identidad` vive en la base de **cada caso** (revisión `caso_0027_identidad_caso`): una sola
fila (`id` = 1) con el `identificador` del caso, que sobrevive a mover o renombrar el archivo. Se
declara aquí, con su `MetaData` propia (`METADATA_IDENTIDAD_CASO`, en `METADATAS_CASO`), porque la
identidad es materia de acceso y la importan `operacion` (que la lee y la renueva) y `migraciones`
(que reúne las `MetaData`). La forma del identificador está en `seguridad/modelo.py`, junto a
`caso_miembro`, la tabla de la instalación que guarda los miembros.

Este módulo no importa `operacion`: cerraría el ciclo `operacion.base_datos` →
`migraciones.metadatos` → `seguridad.membresia`.
"""

from __future__ import annotations

from sqlalchemy import CheckConstraint, Column, Integer, MetaData, String, Table

from seguridad.modelo import LARGO_IDENTIFICADOR_CASO, check_identificador_caso

METADATA_IDENTIDAD_CASO = MetaData()

caso_identidad = Table(
    "caso_identidad",
    METADATA_IDENTIDAD_CASO,
    Column("id", Integer, primary_key=True),
    Column("identificador", String(LARGO_IDENTIFICADOR_CASO), nullable=False),
    CheckConstraint("id = 1", name="ck_caso_identidad_unica"),
    CheckConstraint(check_identificador_caso("identificador"), name="ck_caso_identidad_formato"),
)
