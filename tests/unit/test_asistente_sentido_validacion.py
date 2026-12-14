"""T3 de la capacidad B: `validar_aviso`, la tabla de hostilidad (especificación de B, §3.3).

`validar_aviso(argumentos, vista)` es una función pura, en capas, y el primer rechazo gana:

1. esquema (`esquema`, `tipo_desconocido`, `sin_evidencia`);
2. referencias (`fila_inexistente`, `celda_ajena`, `par_invalido`);
3. cifras (`cifra_no_citada`): las de la evidencia están en el texto de las celdas citadas.

La vista es construida a mano (casos ficticios). Los oráculos son los motivos de la tabla de la
§3.3, un caso por motivo y su frontera (500 y 501 caracteres; 4 y 5 celdas).
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from asistente.sentido.contrato import Aviso, Componente, PartidaVista, TipoSentido
from asistente.sentido.validacion import (
    PUNTO_DECIMAL_EN_SENTIDO,
    MotivoRechazo,
    Rechazo,
    validar_aviso,
)

LOSA = PartidaVista(
    fila=5,
    descripcion="Concreto f'c 210 en losa (ficticio)",
    unidad="m3",
    hoja="APU-01",
    rendimiento=Decimal("1.234"),
    componentes=(
        Componente("MT-01", "Cemento gris (ficticio)", "saco", Decimal("7.5"), "APU-01!E10"),
        Componente("MO-01", "Albañil (ficticio)", "día", Decimal("2"), "APU-01!E15"),
    ),
    celdas={
        "descripcion": "PRESUPUESTO!D5",
        "unidad": "PRESUPUESTO!E5",
        "rendimiento": "APU-01!F19",
    },
)
PINTURA = PartidaVista(
    fila=6,
    descripcion="Pintura de caucho en paredes (ficticia)",
    unidad="m3",
    hoja="APU-02",
    rendimiento=Decimal("40"),
    componentes=(Componente("MT-05", "Pintura (ficticia)", "gal", Decimal("0.25"), "APU-02!E10"),),
    celdas={
        "descripcion": "PRESUPUESTO!D6",
        "unidad": "PRESUPUESTO!E6",
        "rendimiento": "APU-02!F19",
    },
)
VACIADO = PartidaVista(
    fila=7,
    descripcion="Vaciado de losa maciza (ficticio)",
    unidad="m3",
    hoja=None,
    rendimiento=None,
    componentes=(),
    celdas={"descripcion": "PRESUPUESTO!D7", "unidad": "PRESUPUESTO!E7"},
)
VISTA = (LOSA, PINTURA, VACIADO)


def _aviso(**cambios: object) -> dict[str, object]:
    """Un aviso válido de unidad incorrecta en la pintura; `cambios` lo vuelve hostil."""
    base: dict[str, object] = {
        "fila": 6,
        "tipo": "unidad_incorrecta",
        "evidencia": "una pintura de paredes medida en m3",
        "celdas": ["PRESUPUESTO!E6"],
    }
    base.update(cambios)
    return base


def _motivo(argumentos: dict[str, object]) -> MotivoRechazo:
    resultado = validar_aviso(argumentos, VISTA)
    assert isinstance(resultado, Rechazo), resultado
    return resultado.motivo


# --- los avisos válidos ----------------------------------------------------------------------


def test_un_aviso_valido_es_el_aviso_del_contrato() -> None:
    assert validar_aviso(_aviso(), VISTA) == Aviso(
        fila=6,
        tipo=TipoSentido.UNIDAD_INCORRECTA,
        evidencia="una pintura de paredes medida en m3",
        celdas=("PRESUPUESTO!E6",),
    )


@pytest.mark.parametrize(
    ("argumentos", "celdas"),
    [
        (
            _aviso(
                fila=5,
                tipo="rendimiento_fuera_de_rango",
                evidencia="1,234 m3 por día es muy poco para una losa",
                celdas=["APU-01!F19", "PRESUPUESTO!E5"],
            ),
            ("APU-01!F19", "PRESUPUESTO!E5"),
        ),
        (
            _aviso(
                fila=5,
                tipo="componente_faltante",
                evidencia="un concreto sin arena ni piedra",
                celdas=["PRESUPUESTO!D5"],
            ),
            ("PRESUPUESTO!D5",),
        ),
        (
            _aviso(
                fila=7,
                tipo="partida_duplicada",
                evidencia="repite la losa de concreto con otra redacción",
                celdas=["PRESUPUESTO!D7", "PRESUPUESTO!D5"],
            ),
            ("PRESUPUESTO!D7", "PRESUPUESTO!D5"),
        ),
        (  # «210» está escrito en la descripción citada
            _aviso(
                fila=5,
                tipo="componente_faltante",
                evidencia="un concreto de 210 sin arena",
                celdas=["PRESUPUESTO!D5"],
            ),
            ("PRESUPUESTO!D5",),
        ),
    ],
    ids=["S2-rendimiento", "S1-sin-cifras", "S4-con-su-par", "cifra-de-la-descripcion"],
)
def test_los_cuatro_tipos_pasan_con_sus_celdas(argumentos, celdas) -> None:
    resultado = validar_aviso(argumentos, VISTA)
    assert isinstance(resultado, Aviso), resultado
    assert resultado.celdas == celdas


def test_la_frontera_de_la_evidencia_es_500_caracteres() -> None:
    assert isinstance(validar_aviso(_aviso(evidencia="m3 " + "x" * 497), VISTA), Aviso)
    assert _motivo(_aviso(evidencia="m3 " + "x" * 498)) is MotivoRechazo.ESQUEMA


def test_la_frontera_de_las_celdas_es_4() -> None:
    cuatro = ["PRESUPUESTO!D5", "PRESUPUESTO!E5", "APU-01!F19", "APU-01!E10"]
    sin_cifras = _aviso(fila=5, tipo="componente_faltante", evidencia="un concreto sin arena")
    assert isinstance(validar_aviso({**sin_cifras, "celdas": cuatro}, VISTA), Aviso)
    cinco = [*cuatro, "APU-01!E15"]
    assert _motivo({**sin_cifras, "celdas": cinco}) is MotivoRechazo.ESQUEMA
    assert _motivo({**sin_cifras, "celdas": []}) is MotivoRechazo.ESQUEMA


# --- la tabla de hostilidad: un caso por motivo ------------------------------------------------


@pytest.mark.parametrize(
    ("argumentos", "motivo"),
    [
        # capa 1, esquema
        (_aviso(valor_sugerido="m2"), MotivoRechazo.ESQUEMA),
        ({k: v for k, v in _aviso().items() if k != "celdas"}, MotivoRechazo.ESQUEMA),
        (_aviso(fila="6"), MotivoRechazo.ESQUEMA),
        (_aviso(fila=True), MotivoRechazo.ESQUEMA),
        (_aviso(fila=6.0), MotivoRechazo.ESQUEMA),
        (_aviso(celdas="PRESUPUESTO!E6"), MotivoRechazo.ESQUEMA),
        (_aviso(celdas=[6]), MotivoRechazo.ESQUEMA),
        (_aviso(evidencia=None), MotivoRechazo.ESQUEMA),
        (_aviso(tipo=["unidad_incorrecta"]), MotivoRechazo.ESQUEMA),
        (_aviso(tipo="ortografia"), MotivoRechazo.TIPO_DESCONOCIDO),
        (_aviso(tipo="UNIDAD_INCORRECTA"), MotivoRechazo.TIPO_DESCONOCIDO),
        (_aviso(evidencia=""), MotivoRechazo.SIN_EVIDENCIA),
        (_aviso(evidencia="   \t\n "), MotivoRechazo.SIN_EVIDENCIA),
        # capa 2, referencias
        (_aviso(fila=99), MotivoRechazo.FILA_INEXISTENTE),
        (_aviso(celdas=["PRESUPUESTO!Z999"]), MotivoRechazo.CELDA_AJENA),
        (_aviso(celdas=["PRESUPUESTO!E5"]), MotivoRechazo.CELDA_AJENA),
        (_aviso(celdas=["PRESUPUESTO!E6", "APU-01!E10"]), MotivoRechazo.CELDA_AJENA),
        (_aviso(celdas=["PRESUPUESTO!E6", "PRESUPUESTO!D5"]), MotivoRechazo.CELDA_AJENA),
        (
            _aviso(fila=7, tipo="partida_duplicada", celdas=["PRESUPUESTO!D7", "PRESUPUESTO!E5"]),
            MotivoRechazo.CELDA_AJENA,
        ),
        (
            _aviso(
                fila=7, tipo="partida_duplicada", evidencia="repetida", celdas=["PRESUPUESTO!D7"]
            ),
            MotivoRechazo.PAR_INVALIDO,
        ),
        (
            _aviso(
                fila=7,
                tipo="partida_duplicada",
                evidencia="repetida",
                celdas=["PRESUPUESTO!D7", "PRESUPUESTO!D7"],
            ),
            MotivoRechazo.PAR_INVALIDO,
        ),
        (
            _aviso(
                fila=7,
                tipo="partida_duplicada",
                evidencia="repetida en m3",
                celdas=["PRESUPUESTO!D7", "PRESUPUESTO!E7"],
            ),
            MotivoRechazo.PAR_INVALIDO,
        ),
        (
            _aviso(
                fila=7, tipo="partida_duplicada", evidencia="repetida", celdas=["PRESUPUESTO!D5"]
            ),
            MotivoRechazo.PAR_INVALIDO,
        ),
        (
            _aviso(
                fila=7,
                tipo="partida_duplicada",
                evidencia="repetida",
                celdas=["PRESUPUESTO!D7", "PRESUPUESTO!D5", "PRESUPUESTO!D6"],
            ),
            MotivoRechazo.PAR_INVALIDO,
        ),
        # capa 3, cifras
        (
            _aviso(
                fila=5,
                tipo="rendimiento_fuera_de_rango",
                evidencia="12 m3 por día",
                celdas=["APU-01!F19", "PRESUPUESTO!E5"],
            ),
            MotivoRechazo.CIFRA_NO_CITADA,
        ),
        (_aviso(evidencia="una pintura en m3 que debería ir en m2"), MotivoRechazo.CIFRA_NO_CITADA),
        (
            _aviso(
                fila=5,
                tipo="componente_faltante",
                evidencia="lleva 7,5 sacos de cemento",
                celdas=["PRESUPUESTO!D5"],
            ),
            MotivoRechazo.CIFRA_NO_CITADA,
        ),
    ],
    ids=[
        "campo-de-mas-valor_sugerido",
        "falta-un-campo",
        "fila-como-texto",
        "fila-booleana",
        "fila-decimal",
        "celdas-no-es-lista",
        "celda-no-es-texto",
        "evidencia-nula",
        "tipo-no-es-texto",
        "tipo-desconocido",
        "tipo-con-otra-escritura",
        "evidencia-vacia",
        "evidencia-de-solo-espacios",
        "fila-inexistente",
        "celda-inventada",
        "celda-de-otra-partida",
        "componente-de-otra-partida",
        "descripcion-de-otra-sin-ser-S4",
        "S4-con-otra-celda-del-par",
        "S4-sin-par",
        "S4-con-par-en-la-misma-fila",
        "S4-con-otra-celda-propia-y-sin-par",
        "S4-sin-su-propia-descripcion",
        "S4-con-dos-pares",
        "cifra-inventada",
        "cifra-de-la-unidad-que-no-cita",
        "cifra-de-un-componente-no-citado",
    ],
)
def test_la_tabla_de_hostilidad(argumentos, motivo: MotivoRechazo) -> None:
    assert _motivo(argumentos) is motivo


def test_un_campo_de_mas_dice_cual_es() -> None:
    rechazo = validar_aviso(_aviso(valor_sugerido="m2"), VISTA)
    assert isinstance(rechazo, Rechazo) and "valor_sugerido" in rechazo.detalle


def test_el_primer_rechazo_gana_el_esquema_antes_que_las_referencias() -> None:
    assert _motivo(_aviso(fila=99, valor_sugerido="m2")) is MotivoRechazo.ESQUEMA
    assert _motivo(_aviso(fila=99, tipo="ortografia")) is MotivoRechazo.TIPO_DESCONOCIDO
    assert _motivo(_aviso(fila=99, evidencia=" ")) is MotivoRechazo.SIN_EVIDENCIA
    assert _motivo(_aviso(fila=99, evidencia="12")) is MotivoRechazo.FILA_INEXISTENTE
    assert _motivo(_aviso(celdas=["X!A1"], evidencia="12")) is MotivoRechazo.CELDA_AJENA


# --- la capa 3 lee con la vía del punto, con una sola constante --------------------------------


def test_la_capa_de_cifras_acepta_el_punto_decimal_y_lee_los_miles_con_la_regla() -> None:
    assert PUNTO_DECIMAL_EN_SENTIDO is True
    rendimiento = _aviso(fila=5, tipo="rendimiento_fuera_de_rango", celdas=["APU-01!F19"])
    cemento = _aviso(fila=5, tipo="componente_faltante", celdas=["APU-01!E10"])
    # «7.5» y «7,5» son el mismo número; «1,234» es el rendimiento citado
    assert isinstance(validar_aviso({**cemento, "evidencia": "7.5 sacos"}, VISTA), Aviso)
    assert isinstance(validar_aviso({**cemento, "evidencia": "7,5 sacos"}, VISTA), Aviso)
    assert isinstance(validar_aviso({**rendimiento, "evidencia": "rinde 1,234"}, VISTA), Aviso)
    # «1.234» y «1234» son mil doscientos treinta y cuatro: no es lo citado (el lado seguro)
    for inventada in ("rinde 1.234", "rinde 1234"):
        assert _motivo({**rendimiento, "evidencia": inventada}) is MotivoRechazo.CIFRA_NO_CITADA


def test_validar_no_cambia_los_argumentos() -> None:
    argumentos = _aviso(celdas=["PRESUPUESTO!E6"])
    copia = {k: (list(v) if isinstance(v, list) else v) for k, v in argumentos.items()}
    validar_aviso(argumentos, VISTA)
    assert argumentos == copia
