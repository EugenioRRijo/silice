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
    TOPE_EVIDENCIA,
    AvisarSentido,
    Causa,
    Rechazo,
    validar_aviso,
)
from fusion.historial import TOPE_MENSAJE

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


def _causa(argumentos: dict[str, object]) -> Causa:
    resultado = validar_aviso(argumentos, VISTA)
    assert isinstance(resultado, Rechazo), resultado
    return resultado.causa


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
    assert _causa(_aviso(evidencia="m3 " + "x" * 498)) is Causa.ESQUEMA


def test_la_frontera_de_las_celdas_es_4() -> None:
    cuatro = ["PRESUPUESTO!D5", "PRESUPUESTO!E5", "APU-01!F19", "APU-01!E10"]
    sin_cifras = _aviso(fila=5, tipo="componente_faltante", evidencia="un concreto sin arena")
    assert isinstance(validar_aviso({**sin_cifras, "celdas": cuatro}, VISTA), Aviso)
    cinco = [*cuatro, "APU-01!E15"]
    assert _causa({**sin_cifras, "celdas": cinco}) is Causa.ESQUEMA
    assert _causa({**sin_cifras, "celdas": []}) is Causa.ESQUEMA


# --- la tabla de hostilidad: un caso por motivo ------------------------------------------------

#: Cifras que el rastreo de `cifras_en` no lee y que antes pasaban la capa 3 citando el rendimiento
#: 1,234 (revisión de T3, H1): ancho completo, arábigo-índicas, tramos mal escritos.
_INVENTADAS = (
    "\uff11\uff12",
    "\u0661\u0662",
    ",5",
    ".5",
    "1..5",
    "12,5,3",
    "1.2.3",
    "25.000.5",
    "1,234 y deberia ser 1.2345,6",
    "1,234 o \uff11,234",
)


def _REND(**cambios: object) -> dict[str, object]:  # noqa: N802 (se lee como una constante)
    """Un aviso de rendimiento de la losa que cita su rendimiento, 1,234."""
    return _aviso(fila=5, tipo="rendimiento_fuera_de_rango", celdas=["APU-01!F19"], **cambios)


@pytest.mark.parametrize(
    ("argumentos", "causa"),
    [
        # capa 1, esquema
        (_aviso(valor_sugerido="m2"), Causa.ESQUEMA),
        ({k: v for k, v in _aviso().items() if k != "celdas"}, Causa.ESQUEMA),
        (_aviso(fila="6"), Causa.ESQUEMA),
        (_aviso(fila=True), Causa.ESQUEMA),
        (_aviso(fila=6.0), Causa.ESQUEMA),
        (_aviso(celdas="PRESUPUESTO!E6"), Causa.ESQUEMA),
        (_aviso(celdas=[6]), Causa.ESQUEMA),
        (_aviso(evidencia=None), Causa.ESQUEMA),
        (_aviso(tipo=["unidad_incorrecta"]), Causa.ESQUEMA),
        (_aviso(tipo="ortografia"), Causa.TIPO_DESCONOCIDO),
        (_aviso(tipo="UNIDAD_INCORRECTA"), Causa.TIPO_DESCONOCIDO),
        (_aviso(evidencia=""), Causa.SIN_EVIDENCIA),
        (_aviso(evidencia="   \t\n "), Causa.SIN_EVIDENCIA),
        # capa 2, referencias
        (_aviso(fila=99), Causa.FILA_INEXISTENTE),
        (_aviso(celdas=["PRESUPUESTO!Z999"]), Causa.CELDA_AJENA),
        (_aviso(celdas=["PRESUPUESTO!E5"]), Causa.CELDA_AJENA),
        (_aviso(celdas=["PRESUPUESTO!E6", "APU-01!E10"]), Causa.CELDA_AJENA),
        (_aviso(celdas=["PRESUPUESTO!E6", "PRESUPUESTO!D5"]), Causa.CELDA_AJENA),
        (
            _aviso(fila=7, tipo="partida_duplicada", celdas=["PRESUPUESTO!D7", "PRESUPUESTO!E5"]),
            Causa.CELDA_AJENA,
        ),
        (
            _aviso(
                fila=7, tipo="partida_duplicada", evidencia="repetida", celdas=["PRESUPUESTO!D7"]
            ),
            Causa.PAR_INVALIDO,
        ),
        (
            _aviso(
                fila=7,
                tipo="partida_duplicada",
                evidencia="repetida",
                celdas=["PRESUPUESTO!D7", "PRESUPUESTO!D7"],
            ),
            Causa.ESQUEMA,
        ),
        (
            _aviso(
                fila=7,
                tipo="partida_duplicada",
                evidencia="repetida en m3",
                celdas=["PRESUPUESTO!D7", "PRESUPUESTO!E7"],
            ),
            Causa.PAR_INVALIDO,
        ),
        (
            _aviso(
                fila=7, tipo="partida_duplicada", evidencia="repetida", celdas=["PRESUPUESTO!D5"]
            ),
            Causa.PAR_INVALIDO,
        ),
        (
            _aviso(
                fila=7,
                tipo="partida_duplicada",
                evidencia="repetida",
                celdas=["PRESUPUESTO!D7", "PRESUPUESTO!D5", "PRESUPUESTO!D6"],
            ),
            Causa.PAR_INVALIDO,
        ),
        # capa 3, cifras
        (
            _aviso(
                fila=5,
                tipo="rendimiento_fuera_de_rango",
                evidencia="12 m3 por día",
                celdas=["APU-01!F19", "PRESUPUESTO!E5"],
            ),
            Causa.CIFRA_NO_CITADA,
        ),
        (_aviso(evidencia="una pintura en m3 que debería ir en m2"), Causa.CIFRA_NO_CITADA),
        (
            _aviso(
                fila=5,
                tipo="componente_faltante",
                evidencia="lleva 7,5 sacos de cemento",
                celdas=["PRESUPUESTO!D5"],
            ),
            Causa.CIFRA_NO_CITADA,
        ),
        # revisión de T3: H4, celdas repetidas
        (_aviso(celdas=["PRESUPUESTO!E6"] * 2), Causa.ESQUEMA),
        (
            _aviso(fila=5, tipo="rendimiento_fuera_de_rango", celdas=["APU-01!F19"] * 4),
            Causa.ESQUEMA,
        ),
        # H2, evidencia invisible
        (_aviso(evidencia="\u200b"), Causa.SIN_EVIDENCIA),
        (_aviso(evidencia="\u2060\u200b\u00ad"), Causa.SIN_EVIDENCIA),
        (_aviso(evidencia="\u00a0\u3000"), Causa.SIN_EVIDENCIA),
        # H1, cifras que el rastreo no lee: ninguna escapa a la capa 3
        *[
            (_REND(evidencia=f"rinde {inventada}"), Causa.CIFRA_NO_CITADA)
            for inventada in _INVENTADAS
        ],
        # H6, la capa 3 es estricta también con el número de una fila
        (
            _aviso(
                fila=7,
                tipo="partida_duplicada",
                evidencia="igual a la partida 5",
                celdas=["PRESUPUESTO!D7", "PRESUPUESTO!D5"],
            ),
            Causa.CIFRA_NO_CITADA,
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
        "celdas-repetidas",
        "cuatro-celdas-iguales",
        "evidencia-de-ancho-cero",
        "evidencia-de-formato-invisible",
        "evidencia-de-blancos-unicode",
        *[f"cifra-ilegible-{i}" for i, _ in enumerate(_INVENTADAS)],
        "numero-de-fila-en-la-evidencia",
    ],
)
def test_la_tabla_de_hostilidad(argumentos, causa: Causa) -> None:
    assert _causa(argumentos) is causa


def test_un_campo_de_mas_dice_cual_es() -> None:
    rechazo = validar_aviso(_aviso(valor_sugerido="m2"), VISTA)
    assert isinstance(rechazo, Rechazo) and "valor_sugerido" in rechazo.motivo


def test_el_primer_rechazo_gana_el_esquema_antes_que_las_referencias() -> None:
    assert _causa(_aviso(fila=99, valor_sugerido="m2")) is Causa.ESQUEMA
    assert _causa(_aviso(fila=99, tipo="ortografia")) is Causa.TIPO_DESCONOCIDO
    assert _causa(_aviso(fila=99, evidencia=" ")) is Causa.SIN_EVIDENCIA
    assert _causa(_aviso(fila=99, evidencia="12")) is Causa.FILA_INEXISTENTE
    assert _causa(_aviso(celdas=["X!A1"], evidencia="12")) is Causa.CELDA_AJENA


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
        assert _causa({**rendimiento, "evidencia": inventada}) is Causa.CIFRA_NO_CITADA


def test_validar_no_cambia_los_argumentos() -> None:
    argumentos = _aviso(celdas=["PRESUPUESTO!E6"])
    copia = {k: (list(v) if isinstance(v, list) else v) for k, v in argumentos.items()}
    validar_aviso(argumentos, VISTA)
    assert argumentos == copia


# --- revisión de T3 (H3, H5, H6 y el tope) -----------------------------------------------------


@pytest.mark.parametrize(
    "argumentos",
    [
        _aviso(tipo="z" * 5000),
        {**_aviso(), "k" * 5000: 1},
        _aviso(celdas=["x" * 100_000]),
        _aviso(fila=5, celdas=["APU-01!F19"], evidencia="\uff11" * 400),
    ],
    ids=["tipo-largo", "campo-de-mas-largo", "celda-larga", "cifras-ilegibles-largas"],
)
def test_el_motivo_no_repite_mas_de_40_caracteres_de_lo_que_mando_el_modelo(argumentos) -> None:
    rechazo = validar_aviso(argumentos, VISTA)
    assert isinstance(rechazo, Rechazo), rechazo
    assert len(rechazo.motivo) <= 200, len(rechazo.motivo)


def test_la_celda_ajena_se_repite_recortada_a_40_caracteres() -> None:
    rechazo = validar_aviso(_aviso(celdas=["X" * 100]), VISTA)
    assert isinstance(rechazo, Rechazo) and rechazo.causa is Causa.CELDA_AJENA
    assert "X" * 40 in rechazo.motivo and "X" * 41 not in rechazo.motivo


def test_el_esquema_publicado_trae_el_enum_del_tipo_y_nada_mas() -> None:
    esquema = AvisarSentido.model_json_schema()
    assert esquema["properties"]["tipo"]["enum"] == [t.value for t in TipoSentido]
    assert esquema["properties"]["tipo"]["type"] == "string"
    assert set(esquema["properties"]) == {"fila", "tipo", "evidencia", "celdas"}
    assert esquema["additionalProperties"] is False
    # el enum se publica, pero el tipo sigue siendo texto: uno ajeno es `tipo_desconocido`
    assert _causa(_aviso(tipo="ortografia")) is Causa.TIPO_DESCONOCIDO


def test_el_tope_de_la_evidencia_es_el_del_mensaje_del_historial() -> None:
    assert TOPE_EVIDENCIA == TOPE_MENSAJE == 500


@pytest.mark.parametrize(
    "evidencia",
    [
        "\u202eodacilpud rorre\u202c revise la pintura",
        "pintura\u200b en paredes",
        "pintura\ten paredes",
        "pintura\nen paredes",
    ],
    ids=["bidi-u202e", "ancho-cero", "tabulador", "salto-de-linea"],
)
def test_h8_una_evidencia_con_caracteres_de_control_o_de_formato_es_esquema(evidencia) -> None:
    assert _causa(_aviso(evidencia=evidencia)) is Causa.ESQUEMA
