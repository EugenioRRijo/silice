"""RF-167 (hueco de la ronda 3): el autocompletado dice de dónde sale cada dato.

Los textos de la fuente de cada tabla de `aplicacion.consulta.buscar` están escritos aquí a mano,
letra por letra: la prueba de siempre solo exigía que no estuvieran vacíos. Los valores son los de
`adapters.vial.constantes.PARTIDAS_VIALES` (fila `subbase_granular` y `carpeta`) y los de la siembra
de la fixture; no se calcula nada con el código probado.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from aplicacion.consulta import Sugerencia, buscar
from core.catalog import abrir_sesion, crear_motor
from core.catalog.indices import Observacion, definicion_tasa, registrar_importacion
from core.models import Insumo
from operacion.base_datos import preparar_base


@pytest.fixture
def sesion(tmp_path: Path) -> Iterator[Session]:
    ruta = tmp_path / "caso.db"
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as s:
            s.add_all(
                [
                    Insumo(
                        codigo="MAT-1", tipo="material", descripcion="Cemento gris", unidad="saco"
                    ),
                    Insumo(codigo="EQ-1", tipo="equipo", descripcion="Compactador", unidad="dia"),
                    Insumo(
                        codigo="MO-1",
                        tipo="mano_obra",
                        descripcion="Albañil de primera",
                        unidad="dia",
                    ),
                ]
            )
            registrar_importacion(
                s,
                definicion_tasa("venta"),
                [Observacion(date(2026, 10, 30), Decimal("41.25"))],
                archivo="tasas.xls",
                huella="b" * 64,
                fuente="BCV, archivo ficticio",
                fecha_descarga=date(2026, 10, 31),
                responsable="prueba",
                filas_leidas=1,
                filas_rechazadas=0,
                ahora=datetime(2026, 10, 31, 8, 0),
            )
            s.commit()
            yield s
    finally:
        motor.dispose()


@pytest.mark.parametrize(
    ("tabla", "texto", "valor", "fuente"),
    [
        ("partidas_viales", "sub-base", "C-000.000.003", "Partidas viales de Sílice"),
        ("insumos", "cemento", "MAT-1", "Catálogo de la carpeta de trabajo: material"),
        ("insumos", "compactador", "EQ-1", "Catálogo de la carpeta de trabajo: equipo"),
        ("salarios_cct", "albañil", "MO-1", "Catálogo de la carpeta de trabajo: mano obra"),
        ("tasa_bcv", "30/10/2026", "2026-10-30", "BCV, tasa de venta, importación n.º 1"),
    ],
)
def test_cada_tabla_dice_su_fuente_con_el_texto_exacto(
    sesion: Session, tabla: str, texto: str, valor: str, fuente: str
) -> None:
    (hallada,) = buscar(sesion, tabla, texto)
    assert isinstance(hallada, Sugerencia)
    assert (hallada.valor, hallada.fuente) == (valor, fuente)


def test_el_codigo_de_partida_se_ofrece_con_su_etiqueta_descripcion_y_unidad(
    sesion: Session,
) -> None:
    # Por el código escrito, por palabras en otro orden y en mayúsculas.
    for texto in ("C-000.000.003", "granular SUB-BASE", "SUB-BASE"):
        primera = buscar(sesion, "partidas_viales", texto)[0]
        assert primera.valor == "C-000.000.003", texto
        assert primera.etiqueta == "Sub-base granular compactada (C-000.000.003, m3)"
        assert (primera.descripcion, primera.unidad) == ("Sub-base granular compactada", "m3")


def test_el_precio_de_la_tasa_se_lee_con_coma_decimal(sesion: Session) -> None:
    (tasa,) = buscar(sesion, "tasa_bcv", "2026-10-30")
    assert tasa.etiqueta == "30/10/2026: 41,25 Bs/USD"
