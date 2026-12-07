"""El Excel de la Hoja: el libro de `exportar_hoja` con las tablas del espacio y de los precios.

Es la función de Exportar Excel de la barra; solo se llama al pulsar Exportar.
"""

from __future__ import annotations

import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

from adapters.espacio import Espacio
from aplicacion.hoja.espacio import COLUMNAS, TABLAS_CON_ESTADO, filas_desde_espacio
from aplicacion.hoja.modelo import Borrador, EstadoFila, ResultadoHoja
from aplicacion.hoja.precios import FilaPrecio, tabla_de_precios
from core.budget import TablaExportable, exportar_hoja
from core.contracts import ItemComputo

# --- Excel de la hoja ---------------------------------------------------------------------------

#: Titulo de la hoja de metrajes del Excel y de cada tabla del espacio (spec §9.5).
TITULOS_TABLAS_ESPACIO = {
    "origenes": "Esp origenes",
    "ambientes": "Esp ambientes",
    "fuentes": "Esp fuentes",
    "puntos": "Esp puntos",
    "tramos": "Esp vertices",
}


def tablas_de_espacio(
    espacio: Espacio, derivados: Sequence[ItemComputo], estado: Mapping[str, EstadoFila]
) -> list[TablaExportable]:
    """Las hojas del espacio que `core` no conoce: «Espacio y metrajes» (las cantidades que deriva
    la hoja, con su origen) y una hoja por tabla editable, con el Estado de cada fila."""
    cantidades = TablaExportable(
        "Espacio y metrajes",
        ("Partida", "Descripción", "Unidad", "Cantidad", "Origen"),
        tuple(
            (i.codigo_partida, i.descripcion, i.unidad, i.cantidad, i.origen_id) for i in derivados
        ),
    )
    filas = filas_desde_espacio(espacio)
    tablas = [cantidades]
    for tabla, columnas in COLUMNAS.items():
        con_estado = tabla in TABLAS_CON_ESTADO
        encabezado = (*columnas, "Estado") if con_estado else columnas
        tablas.append(
            TablaExportable(
                TITULOS_TABLAS_ESPACIO[tabla],
                encabezado,
                tuple(
                    (
                        *(fila[c] for c in columnas),
                        *(
                            (
                                estado.get(
                                    f"{TABLAS_CON_ESTADO[tabla]}:{fila['id']}", EstadoFila(None, "")
                                ).texto,
                            )
                            if con_estado
                            else ()
                        ),
                    )
                    for fila in filas[tabla]
                ),
            )
        )
    return tablas


def exportar_excel(
    ruta: Path,
    resultado: ResultadoHoja,
    borrador: Borrador,
    *,
    trazabilidad: TablaExportable | None = None,
    precios: Sequence[FilaPrecio] = (),
    control: Sequence[TablaExportable] = (),
) -> Path:
    """Escribe el libro de la hoja (spec §9.5) con lo que muestra `resultado`: una hoja por
    pestana, mas Trazabilidad y Auditoria, con formulas vivas. Solo se llama al pulsar Exportar.
    `control` son las hojas «Valuaciones», «Valor ganado» y «Decisiones» de S2 (`ui.control`).
    """
    extras = [
        *tablas_de_espacio(borrador.espacio, resultado.items, resultado.estado),
        tabla_de_precios(precios),
        *control,
    ]
    return exportar_hoja(
        resultado.elaboracion.presupuesto,
        resultado.elaboracion.informe,
        ruta,
        borrador.parametros,
        trazabilidad=trazabilidad,
        hojas_extra=extras,
    )


def excel_de_hoja_en_bytes(
    resultado: ResultadoHoja,
    borrador: Borrador,
    *,
    trazabilidad: TablaExportable | None = None,
    precios: Sequence[FilaPrecio] = (),
    control: Sequence[TablaExportable] = (),
) -> bytes:
    """El libro de `exportar_excel` como bytes, para `st.download_button`."""
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = exportar_excel(
            Path(carpeta) / "hoja.xlsx",
            resultado,
            borrador,
            trazabilidad=trazabilidad,
            precios=precios,
            control=control,
        )
        return ruta.read_bytes()
