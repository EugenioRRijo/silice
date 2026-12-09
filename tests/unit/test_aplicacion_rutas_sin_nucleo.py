"""Lote 8 de validación (2026-12-09): lo que las rutas de `api/rutas/` pedían al núcleo por su
cuenta vive ahora en `aplicacion/`. Estas pruebas miran esos casos de uso directamente, sin la
ruta, con oráculos escritos a mano (casos construidos; ningún dato real, NORMAS §1).
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from aplicacion import mesa, reajuste
from aplicacion.carga_de_listas import insumos_elegidos
from aplicacion.catalogo_paginado import pagina_de_insumos
from aplicacion.control_al_corte import METODOS, calcular_al_corte
from aplicacion.control_comun import ControlInvalido
from aplicacion.entrega import Resumen
from aplicacion.presupuestos_del_caso import exigir_importable
from core.catalog import PrecioLeido, abrir_sesion, crear_motor
from core.models import Insumo, TipoInsumo
from operacion.base_datos import preparar_base


@pytest.fixture
def sesion(tmp_path: Path) -> Iterator[Session]:
    """Un caso recién preparado, sin listas de precios ni tasas ni obras."""
    ruta = tmp_path / "caso.db"
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as abierta:
            yield abierta
    finally:
        motor.dispose()


def test_sin_lista_vigente_cada_insumo_va_sin_precio(sesion: Session) -> None:
    for codigo in ("I-2", "I-1", "I-3"):
        sesion.add(
            Insumo(codigo=codigo, tipo="material", descripcion=f"Insumo {codigo}", unidad="saco")
        )
    sesion.commit()
    pagina = pagina_de_insumos(sesion, limite=2, desde=1)
    assert [(insumo.codigo, precio) for insumo, precio in pagina] == [("I-2", None), ("I-3", None)]


def test_sin_tasa_del_bcv_no_hay_tasa_que_aplicar(sesion: Session) -> None:
    assert mesa.tasa_del_bcv(sesion)(date(2026, 11, 19)) is None


def test_la_mesa_de_una_carpeta_vacia_no_suma_nada(sesion: Session) -> None:
    leido = mesa.resumen_de_la_mesa(sesion, date(2026, 11, 19))
    assert (leido.moneda, leido.obras) == (None, [])
    assert (leido.cifras.valor_ganado, leido.cifras.avance) == (None, None)


def _resumen(total: Decimal) -> Resumen:
    return Resumen(
        codigo="001",
        total=total,
        hallazgos_por_severidad={},
        cadena_integra=True,
        mensaje_de_cadena="",
        empresa=None,
        firma_disponible=False,
        anexos=(),
    )


def test_el_total_canonico_cabe_en_28_decimales() -> None:
    # 1/12 = 0,08333…: 28 decimales (un «0», un «8» y 26 «3»); el siguiente es un 3, no sube.
    assert _resumen(Decimal(1) / Decimal(12)).total_canonico == "0.08" + "3" * 26
    assert _resumen(Decimal("836.80")).total_canonico == "836.80"
    assert _resumen(Decimal(0)).total_canonico == "0"


def test_las_opciones_de_la_clausula_de_reajuste() -> None:
    assert reajuste.opciones_de_la_clausula() == reajuste.OpcionesDeLaClausula(
        mecanismos=("escalatoria", "comprobacion", "ambos"),
        estructuras=("por_partida", "declarada"),
        componentes=("materiales", "equipos", "mano_obra"),
    )


def test_un_metodo_de_precios_desconocido_no_llega_a_la_base() -> None:
    """Con el corte dado, el método se juzga antes de leer nada: la sesión ni se toca."""
    assert list(METODOS) == ["ninguno", "comprobacion", "escalatoria", "declarados"]
    precios = {"metodo": "inventado", "version": "", "km": "", "r": "0", "fuente": ""}
    with pytest.raises(ControlInvalido) as error:
        calcular_al_corte(None, "Obra", date(2026, 11, 1), precios=precios, hoy=date(2026, 11, 2))  # type: ignore[arg-type]
    assert str(error.value) == (
        "método de precios 'inventado' desconocido; use ninguno, comprobacion, escalatoria, "
        "declarados"
    )


def _leido(descripcion: str) -> PrecioLeido:
    return PrecioLeido(
        tipo=TipoInsumo.MATERIAL, descripcion=descripcion, unidad="saco", precio=Decimal("10")
    )


def test_se_eligen_todas_las_grafias_de_un_desconocido() -> None:
    candidatos = [_leido("Cemento gris"), _leido("CEMENTO  GRÍS"), _leido("Arena lavada")]
    elegidos = insumos_elegidos(candidatos, ["cemento gris"], "lista.csv")
    assert [c.descripcion for c in elegidos] == ["Cemento gris", "CEMENTO  GRÍS"]


def test_un_insumo_que_no_es_desconocido_no_se_da_de_alta() -> None:
    with pytest.raises(ValueError) as error:
        insumos_elegidos([_leido("Arena lavada")], ["Cemento gris"], "lista.csv")
    assert str(error.value) == (
        "lista.csv: 'Cemento gris' no es un insumo desconocido de este archivo; solo se dan de "
        "alta los desconocidos del flujo 2a de UC-02 (un insumo catalogado o una fila rechazada "
        "por unidad no se dan de alta)"
    )


def test_un_presupuesto_de_tercero_que_no_es_un_libro_se_rechaza_sin_leerlo() -> None:
    with pytest.raises(ValueError) as error:
        exigir_importable(Path("presupuesto.csv"))  # no existe: no se lee
    assert str(error.value) == (
        "presupuesto.csv: el presupuesto de un tercero se importa de un libro .xlsx o .xlsm con "
        "las hojas Datos, Presupuesto, APU, Insumos y, opcional, Curva"
    )
    assert exigir_importable(Path("presupuesto.xlsx")) is None  # un libro pasa sin leerse aquí
