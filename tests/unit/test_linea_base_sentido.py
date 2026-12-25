"""Pruebas de la línea base por palabras clave de la capacidad B (E0-04) y de su medición.

- `scripts/medicion_ia/linea_base_sentido.py`: el revisor «palabras_clave». Los oráculos son APU
  escritos a mano en esta prueba (un concreto sin cemento, una pintura en m3…), con el conjunto
  EXACTO de avisos que un presupuestista esperaría de las reglas declaradas.
- `scripts/medir_sentido.py`: el emparejamiento de avisos con la clave, la detección por tipo, los
  falsos avisos y el kappa por partida, con un caso de cinco partidas calculado a mano.
"""

from __future__ import annotations

import json
import re
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from scripts import medir_sentido as ms
from scripts.medicion_ia import (
    TIPOS_SENTIDO,
    Aviso,
    Componente,
    ErrorSembrado,
    PartidaVista,
    Revisor,
    huella_lf,
)
from scripts.medicion_ia import banco_sentido as bs
from scripts.medicion_ia.linea_base_sentido import OFICIOS, RevisorPorPalabrasClave, oficio_de

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "sentido"
RAIZ = Path(__file__).resolve().parents[2]

CEMENTO = ("MT-01", "Cemento gris tipo I (ficticio)", "saco", "7")
ARENA = ("MT-02", "Arena lavada (ficticia)", "m3", "0.55")
PIEDRA = ("MT-04", "Piedra picada 3/4 (ficticia)", "m3", "0.75")
ALBANIL = ("MO-01", "Albañil de primera (ficticio)", "día", "1")
AYUDANTE = ("MO-02", "Ayudante (ficticio)", "día", "4")
PINTURA = ("MT-07", "Pintura de caucho tipo A (ficticia)", "galón", "0.08")
PINTOR = ("MO-04", "Pintor (ficticio)", "día", "1")


def partida(
    fila: int,
    descripcion: str,
    unidad: str = "m3",
    rendimiento: str | None = "6",
    componentes: tuple = (CEMENTO, ARENA, PIEDRA, ALBANIL, AYUDANTE),
    hoja: str | None = "APU-01",
) -> PartidaVista:
    """Una partida escrita a mano, con las celdas de la plantilla."""
    celdas = {"descripcion": f"PRESUPUESTO!D{fila}", "unidad": f"PRESUPUESTO!E{fila}"}
    if hoja is not None:
        celdas["rendimiento"] = f"{hoja}!F19"
    return PartidaVista(
        fila=fila,
        descripcion=descripcion,
        unidad=unidad,
        hoja=hoja,
        rendimiento=None if rendimiento is None else Decimal(rendimiento),
        componentes=tuple(
            Componente(cod, desc, u, Decimal(c), f"{hoja}!E{10 + i}")
            for i, (cod, desc, u, c) in enumerate(componentes)
        ),
        celdas=celdas,
    )


def avisos(*partidas: PartidaVista) -> set[tuple[int, str]]:
    return {(a.fila, a.tipo) for a in RevisorPorPalabrasClave().revisar(partidas)}


# --- el contrato -------------------------------------------------------------------------------


def test_la_linea_base_cumple_el_contrato_de_revisor() -> None:
    revisor = RevisorPorPalabrasClave()
    assert isinstance(revisor, Revisor)
    assert revisor.nombre == "palabras_clave"


def test_un_apu_sano_no_da_avisos() -> None:
    assert avisos(partida(5, "Concreto f'c 250 kgf/cm2 en losa")) == set()


def test_un_libro_vacio_no_da_avisos() -> None:
    assert RevisorPorPalabrasClave().revisar(()) == []


# --- componente que falta -------------------------------------------------------------------------


def test_concreto_sin_cemento() -> None:
    p = partida(5, "Concreto f'c 250 kgf/cm2 en losa", componentes=(ARENA, PIEDRA, ALBANIL))
    assert avisos(p) == {(5, "componente_faltante")}
    (aviso,) = RevisorPorPalabrasClave().revisar((p,))
    assert "cemento" in aviso.evidencia
    assert aviso.celdas == ("PRESUPUESTO!D5",)


def test_hormigon_sin_piedra_tambien_falta() -> None:
    p = partida(6, "Vaciado de HORMIGÓN en vigas", componentes=(CEMENTO, ARENA, ALBANIL))
    assert avisos(p) == {(6, "componente_faltante")}


def test_pintura_sin_pintura() -> None:
    p = partida(
        7, "Pintura de caucho en paredes", unidad="m2", rendimiento="40", componentes=(PINTOR,)
    )
    assert avisos(p) == {(7, "componente_faltante")}


def test_la_demolicion_de_friso_no_pide_cemento() -> None:
    """El orden de los oficios importa: «demolición» se lee antes que «friso»."""
    p = partida(
        8, "Demolición de friso existente", unidad="m2", rendimiento="20", componentes=(AYUDANTE,)
    )
    assert avisos(p) == set()


def test_una_partida_con_apu_y_sin_componentes_avisa_lo_que_falta() -> None:
    assert avisos(partida(9, "Concreto en losa", componentes=())) == {(9, "componente_faltante")}


def test_una_partida_sin_apu_no_se_juzga_por_sus_componentes_ni_su_rendimiento() -> None:
    p = partida(10, "Concreto en losa", rendimiento=None, componentes=(), hoja=None)
    assert avisos(p) == set()


def test_una_redaccion_fuera_del_lexico_no_se_juzga() -> None:
    assert oficio_de("Vaciado de losa maciza e=10 cm") is None
    p = partida(
        11, "Vaciado de losa maciza e=10 cm", componentes=(ARENA,), rendimiento="60", unidad="kg"
    )
    assert avisos(p) == set()


# --- por oficio: cada regla con valores escritos a mano --------------------------------------

#: (descripción, unidad propia, unidad ajena, mínimo, máximo, insumos completos, insumo que falta).
#: Los rangos y las palabras los fija esta tabla, no el módulo: si una regla cambia, la prueba cae.
_OFICIOS_A_MANO = {
    "demolicion": ("Demolición de friso existente", "m2", "kg", "8", "60",
                   ("Ayudante (ficticio)",), None),
    "excavacion": ("Excavación a máquina en tierra", "m3", "m2", "50", "300",
                   ("Retroexcavadora (ficticia)", "Operador de equipo pesado (ficticio)"),
                   "Retroexcavadora (ficticia)"),
    "acero": ("Acero de refuerzo fy 4200 en losa", "kg", "m3", "100", "600",
              ("Cabilla corrugada 3/8 (ficticia)", "Alambre dulce (ficticio)"),
              "Cabilla corrugada 3/8 (ficticia)"),
    "encofrado": ("Encofrado de madera para losa", "m2", "m3", "5", "30",
                  ("Tabla de madera para encofrado (ficticia)", "Clavos (ficticios)"),
                  "Tabla de madera para encofrado (ficticia)"),
    "concreto": ("Concreto f'c 250 kgf/cm2 en losa", "m3", "m2", "2", "15",
                 ("Cemento gris (ficticio)", "Arena lavada (ficticia)", "Piedra picada (ficticia)"),
                 "Piedra picada (ficticia)"),
    "pintura": ("Pintura de caucho en techos", "m2", "m3", "15", "120",
                ("Pintura de caucho tipo A (ficticia)", "Pintor (ficticio)"),
                "Pintura de caucho tipo A (ficticia)"),
    "ceramica": ("Colocación de cerámica en pisos", "m2", "m3", "3", "20",
                 ("Cerámica 30x30 (ficticia)", "Pego cementicio (ficticio)"),
                 "Cerámica 30x30 (ficticia)"),
    "bloque": ("Pared de bloque de arcilla de 15 cm", "m2", "kg", "4", "20",
               ("Bloque de arcilla 15 cm (ficticio)", "Cemento gris (ficticio)"),
               "Bloque de arcilla 15 cm (ficticio)"),
    "friso": ("Friso liso en paredes", "m2", "m3", "4", "30",
              ("Cemento gris (ficticio)", "Arena lavada (ficticia)"), "Arena lavada (ficticia)"),
}  # fmt: skip
_CENTESIMO = Decimal("0.01")


def _del_oficio(nombre: str, *, rendimiento=None, unidad=None, sin=None) -> PartidaVista:
    desc, propia, _, minimo, _, insumos, _ = _OFICIOS_A_MANO[nombre]
    componentes = tuple(
        (f"MT-{i:02d}", d, "und", "1") for i, d in enumerate(insumos, start=1) if d != sin
    )
    return partida(5, desc, unidad=unidad or propia, rendimiento=str(rendimiento or minimo),
                   componentes=componentes)  # fmt: skip


def test_la_tabla_a_mano_cubre_todos_los_oficios_de_la_linea_base() -> None:
    assert set(_OFICIOS_A_MANO) == {o.nombre for o in OFICIOS}


@pytest.mark.parametrize("nombre", sorted(_OFICIOS_A_MANO))
def test_cada_oficio_se_reconoce_por_su_descripcion(nombre: str) -> None:
    assert oficio_de(_OFICIOS_A_MANO[nombre][0]).nombre == nombre


@pytest.mark.parametrize("nombre", sorted(_OFICIOS_A_MANO))
def test_cada_oficio_acepta_su_minimo_y_su_maximo(nombre: str) -> None:
    _, _, _, minimo, maximo, _, _ = _OFICIOS_A_MANO[nombre]
    for valor in (minimo, maximo):
        assert avisos(_del_oficio(nombre, rendimiento=valor)) == set(), valor


@pytest.mark.parametrize("nombre", sorted(_OFICIOS_A_MANO))
def test_cada_oficio_avisa_un_rendimiento_justo_fuera_del_rango(nombre: str) -> None:
    _, _, _, minimo, maximo, _, _ = _OFICIOS_A_MANO[nombre]
    for valor in (Decimal(minimo) - _CENTESIMO, Decimal(maximo) + _CENTESIMO):
        esperado = {(5, "rendimiento_fuera_de_rango")}
        assert avisos(_del_oficio(nombre, rendimiento=valor)) == esperado, valor


@pytest.mark.parametrize("nombre", sorted(_OFICIOS_A_MANO))
def test_cada_oficio_avisa_una_unidad_ajena(nombre: str) -> None:
    ajena = _OFICIOS_A_MANO[nombre][2]
    assert avisos(_del_oficio(nombre, unidad=ajena)) == {(5, "unidad_incorrecta")}


@pytest.mark.parametrize("nombre", sorted(_OFICIOS_A_MANO))
def test_cada_oficio_avisa_su_componente_obligatorio_si_falta(nombre: str) -> None:
    falta = _OFICIOS_A_MANO[nombre][6]
    esperado = set() if falta is None else {(5, "componente_faltante")}
    assert avisos(_del_oficio(nombre, sin=falta)) == esperado


def test_la_busqueda_es_por_subcadena_y_gana_el_primer_oficio_de_la_lista() -> None:
    """Cobertura declarada: «Friso sobre bloque» se juzga como bloque (bloque va antes)."""
    assert oficio_de("Friso sobre bloque de arcilla").nombre == "bloque"
    assert oficio_de("Repintar paredes").nombre == "pintura"  # «pintar» dentro de «repintar»


def test_un_insumo_que_nombra_el_oficio_tapa_la_falta_del_obligatorio() -> None:
    """Límite declarado de las palabras clave: sin la cerámica, «Pego para cerámica» basta."""
    p = partida(
        5,
        "Colocación de cerámica en pisos",
        unidad="m2",
        rendimiento="8",
        componentes=(("MT-13", "Pego para cerámica (ficticio)", "saco", "0.25"),),
    )
    assert avisos(p) == set()


# --- rendimiento fuera de rango -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rendimiento", "esperado"),
    [
        ("6", set()),
        ("2", set()),
        ("15", set()),
        ("1.99", {(5, "rendimiento_fuera_de_rango")}),
        ("15.01", {(5, "rendimiento_fuera_de_rango")}),
        ("60", {(5, "rendimiento_fuera_de_rango")}),
    ],
    ids=["tipico", "minimo", "maximo", "bajo-el-minimo", "sobre-el-maximo", "diez-veces"],
)
def test_rendimiento_del_concreto_entre_2_y_15_m3_por_dia(rendimiento: str, esperado) -> None:
    assert avisos(partida(5, "Concreto en losa", rendimiento=rendimiento)) == esperado


def test_el_aviso_de_rendimiento_cita_su_celda_y_el_rango() -> None:
    (aviso,) = RevisorPorPalabrasClave().revisar(
        (partida(5, "Concreto en losa", rendimiento="60"),)
    )
    assert aviso.celdas == ("APU-01!F19",)
    assert "60" in aviso.evidencia and "2" in aviso.evidencia and "15" in aviso.evidencia


# --- unidad que no corresponde --------------------------------------------------------------------


def test_pintura_en_m3() -> None:
    p = partida(
        5,
        "Pintura de caucho en techos",
        unidad="m3",
        rendimiento="40",
        componentes=(PINTURA, PINTOR),
    )
    assert avisos(p) == {(5, "unidad_incorrecta")}
    (aviso,) = RevisorPorPalabrasClave().revisar((p,))
    assert aviso.celdas == ("PRESUPUESTO!E5",)


@pytest.mark.parametrize("unidad", ["m2", "M2", "m²", " m2 "])
def test_la_unidad_se_compara_normalizada(unidad: str) -> None:
    p = partida(
        5,
        "Pintura de caucho en techos",
        unidad=unidad,
        rendimiento="40",
        componentes=(PINTURA, PINTOR),
    )
    assert avisos(p) == set()


def test_una_partida_sin_apu_si_se_juzga_por_su_unidad() -> None:
    p = partida(5, "Concreto en losa", unidad="kg", rendimiento=None, componentes=(), hoja=None)
    assert avisos(p) == {(5, "unidad_incorrecta")}


# --- partida duplicada ---------------------------------------------------------------------------


def test_dos_partidas_iguales_con_otra_redaccion_avisa_la_segunda() -> None:
    a = partida(5, "Concreto f'c 250 kgf/cm2 en losa")
    b = partida(9, "Suministro y vaciado de concreto en vigas", hoja="APU-05")
    assert avisos(a, b) == {(9, "partida_duplicada")}
    (aviso,) = RevisorPorPalabrasClave().revisar((a, b))
    assert set(aviso.celdas) == {"PRESUPUESTO!D5", "PRESUPUESTO!D9"}
    assert "fila 5" in aviso.evidencia


def test_tres_copias_dan_dos_avisos() -> None:
    a, b, c = (partida(f, "Concreto en losa") for f in (5, 6, 7))
    assert avisos(a, b, c) == {(6, "partida_duplicada"), (7, "partida_duplicada")}


def test_los_mismos_insumos_con_otro_rendimiento_no_son_duplicada() -> None:
    a = partida(5, "Concreto en losa", rendimiento="6")
    b = partida(6, "Concreto en columnas", rendimiento="4")
    assert avisos(a, b) == set()


def test_otra_cantidad_de_un_insumo_no_es_duplicada() -> None:
    a = partida(5, "Concreto en losa")
    b = partida(
        6,
        "Concreto en vigas",
        componentes=(CEMENTO, ARENA, PIEDRA, ALBANIL, ("MO-02", "Ayudante (ficticio)", "día", "3")),
    )
    assert avisos(a, b) == set()


def test_otra_unidad_no_es_duplicada() -> None:
    a = partida(5, "Concreto en losa", rendimiento="6")
    b = partida(6, "Concreto en losa por metro", unidad="m2", rendimiento="6")
    assert (6, "partida_duplicada") not in avisos(a, b)


def test_dos_apu_vacios_no_son_duplicada_sino_dos_faltas() -> None:
    a = partida(5, "Concreto en losa", componentes=())
    b = partida(6, "Concreto en vigas", componentes=())
    assert avisos(a, b) == {(5, "componente_faltante"), (6, "componente_faltante")}


def test_dos_partidas_sin_apu_no_son_duplicadas_por_no_tener_insumos() -> None:
    a = partida(5, "Concreto en losa", rendimiento=None, componentes=(), hoja=None)
    b = partida(6, "Concreto en vigas", rendimiento=None, componentes=(), hoja=None)
    assert avisos(a, b) == set()


# --- la medición: emparejamiento y métricas (caso calculado a mano) -------------------------------


def _libro_l() -> tuple[PartidaVista, ...]:
    return tuple(partida(f, f"Concreto en losa {f}", rendimiento=str(f)) for f in (5, 6, 7, 8, 9))


def _clave_l() -> list[ErrorSembrado]:
    return [
        ErrorSembrado(
            "L",
            5,
            "componente_faltante",
            "se quitó MT-01",
            "MT-01 cemento",
            ("PRESUPUESTO!D5",),
            None,
        ),
        ErrorSembrado(
            "L",
            7,
            "partida_duplicada",
            "copia de la fila 6",
            "fila 6",
            ("PRESUPUESTO!D7", "PRESUPUESTO!D6"),
            6,
        ),
        ErrorSembrado(
            "L", 8, "unidad_incorrecta", "unidad m3 -> kg", "m3", ("PRESUPUESTO!E8",), None
        ),
    ]


def _aviso(fila: int, tipo: str) -> Aviso:
    return Aviso(fila=fila, tipo=tipo, evidencia="a mano", celdas=(f"PRESUPUESTO!D{fila}",))


@pytest.fixture
def medicion_l() -> ms.Medicion:
    dados = [
        _aviso(5, "componente_faltante"),
        _aviso(5, "componente_faltante"),  # repetido: cuenta una vez
        _aviso(6, "partida_duplicada"),  # sobre el par de la 7: se le acredita a la 7
        _aviso(8, "rendimiento_fuera_de_rango"),  # partida sembrada, tipo equivocado
        _aviso(9, "rendimiento_fuera_de_rango"),  # partida sana
        _aviso(99, "unidad_incorrecta"),  # no cae en ninguna partida
    ]
    return ms.medir({"L": _libro_l()}, _clave_l(), {"L": dados})


def test_medir_detecta_por_tipo(medicion_l: ms.Medicion) -> None:
    assert medicion_l.por_tipo == {
        "componente_faltante": (1, 1),
        "rendimiento_fuera_de_rango": (0, 0),
        "unidad_incorrecta": (0, 1),
        "partida_duplicada": (1, 1),
    }
    assert medicion_l.total == (2, 3)
    assert medicion_l.con_otro_tipo == 1


def test_medir_cuenta_los_falsos_avisos_una_vez_por_partida_y_tipo(medicion_l) -> None:
    assert (medicion_l.avisos, medicion_l.falsos, medicion_l.fuera_de_partida) == (4, 2, 1)


def test_medir_el_kappa_por_partida_a_mano(medicion_l: ms.Medicion) -> None:
    k = medicion_l.kappa
    assert (k.ambos_si, k.solo_experto, k.solo_silice, k.ambos_no) == (3, 0, 1, 1)
    assert k.kappa == Fraction(6, 11)
    assert (medicion_l.partidas, medicion_l.con_error) == (5, 3)


def test_medir_no_mezcla_las_filas_de_dos_libros() -> None:
    clave = [
        ErrorSembrado("A", 5, "unidad_incorrecta", "m3 -> kg", "m3", ("PRESUPUESTO!E5",), None)
    ]
    medido = ms.medir(
        {"A": _libro_l(), "B": _libro_l()}, clave, {"B": [_aviso(5, "unidad_incorrecta")]}
    )
    assert medido.total == (0, 1)
    assert medido.falsos == 1


def test_medir_sin_avisos_no_detecta_nada() -> None:
    medido = ms.medir({"L": _libro_l()}, _clave_l(), {})
    assert medido.total == (0, 3)
    assert (medido.avisos, medido.falsos) == (0, 0)
    assert medido.kappa.kappa == 0


def test_medir_acredita_la_duplicada_si_avisa_las_dos_partidas_del_par() -> None:
    dados = [_aviso(6, "partida_duplicada"), _aviso(7, "partida_duplicada")]
    medido = ms.medir({"L": _libro_l()}, _clave_l(), {"L": dados})
    assert medido.por_tipo["partida_duplicada"] == (1, 1)
    assert (medido.avisos, medido.falsos) == (1, 0)


def test_medir_un_aviso_ajeno_junto_al_correcto_es_falso_y_no_cuenta_como_otro_tipo() -> None:
    """`con_otro_tipo` cuenta las partidas sembradas que SOLO recibieron avisos de otro tipo."""
    dados = [_aviso(5, "componente_faltante"), _aviso(5, "unidad_incorrecta")]
    medido = ms.medir({"L": _libro_l()}, _clave_l(), {"L": dados})
    assert medido.por_tipo["componente_faltante"] == (1, 1)
    assert medido.falsos == 1
    assert medido.con_otro_tipo == 0


def test_medir_no_acredita_una_duplicada_por_un_aviso_de_otro_tipo_en_su_par() -> None:
    medido = ms.medir({"L": _libro_l()}, _clave_l(), {"L": [_aviso(6, "unidad_incorrecta")]})
    assert medido.por_tipo["partida_duplicada"] == (0, 1)
    assert medido.falsos == 1
    # el aviso se queda en la fila 6 (sana): no es «otro tipo» en la 7 y el kappa lo ve en la 6
    assert medido.con_otro_tipo == 0
    assert (medido.kappa.ambos_si, medido.kappa.solo_silice) == (0, 1)


def test_medir_un_error_de_un_tipo_agregado_cuenta_en_lo_sembrado_y_nadie_lo_acierta() -> None:
    """Protocolo §4.5: la detección es sobre TODO lo sembrado. A mano: 4 sembrados, 1 detectado (el
    componente de la 5); la 9 lleva un error agregado y su aviso es de otro tipo: falso aviso, y
    «señalada con otro tipo» como la 8."""
    clave = [
        *_clave_l(),
        ErrorSembrado("L", 9, "agregado", "0,25 -> 0", "0,25", ("PRESUPUESTO!D9",), None),
    ]
    dados = [
        _aviso(5, "componente_faltante"),
        _aviso(8, "rendimiento_fuera_de_rango"),
        _aviso(9, "rendimiento_fuera_de_rango"),
    ]
    medido = ms.medir({"L": _libro_l()}, clave, {"L": dados})
    assert medido.por_tipo["agregado"] == (0, 1)
    assert medido.total == (1, 4)
    assert (medido.falsos, medido.con_otro_tipo) == (2, 2)
    assert (medido.con_error, medido.kappa.ambos_si) == (4, 3)
    assert ms.estabilidad({"L": _libro_l()}, clave, [{"L": dados}, {"L": dados}]) == (1, 4)


# --- la herramienta sobre el banco versionado -----------------------------------------------------


@pytest.fixture(scope="module")
def informe(tmp_path_factory: pytest.TempPathFactory) -> tuple[dict, str]:
    destino, texto = ms.ejecutar(FIXTURE, tmp_path_factory.mktemp("salida"))
    return json.loads(destino.read_text(encoding="utf-8")), texto


def test_medir_el_banco_escribe_el_json_con_sus_claves(informe) -> None:
    carga, _ = informe
    assert carga["manifiesto"]["sha256_metrica"] == huella_lf(Path(ms.__file__))
    assert carga["revisor"] == "palabras_clave"
    assert set(carga) >= {"manifiesto", "banco", "deteccion", "falsos_avisos", "kappa", "avisos"}
    assert carga["manifiesto"]["semilla_banco"] == bs.SEMILLA
    assert len(carga["manifiesto"]["sha256_clave"]) == 64


def test_medir_el_banco_suma_bien_por_tipo(informe) -> None:
    carga, _ = informe
    clave = json.loads((FIXTURE / "clave.json").read_text(encoding="utf-8"))["errores"]
    por_tipo = carga["deteccion"]["por_tipo"]
    assert {t: f["total"] for t, f in por_tipo.items()} == {
        t: sum(1 for e in clave if e["tipo"] == t) for t in TIPOS_SENTIDO
    }
    assert carga["deteccion"]["total"]["total"] == len(clave)
    assert carga["deteccion"]["total"]["aciertos"] == sum(f["aciertos"] for f in por_tipo.values())


def test_el_informe_separa_los_errores_de_tipos_agregados(tmp_path: Path) -> None:
    banco = tmp_path / "banco"
    banco.mkdir()
    for ruta in FIXTURE.iterdir():
        (banco / ruta.name).write_bytes(ruta.read_bytes())
    clave = json.loads((banco / "clave.json").read_text(encoding="utf-8"))
    sueltos = [e for e in clave["errores"] if e["tipo"] != "partida_duplicada"]
    for error in sueltos[:2]:
        error["tipo"] = "agregado"
    (banco / "clave.json").write_text(json.dumps(clave, ensure_ascii=False), encoding="utf-8")
    destino, texto = ms.ejecutar(banco, tmp_path / "salida")
    carga = json.loads(destino.read_text(encoding="utf-8"))
    por_tipo = carga["deteccion"]["por_tipo"]
    assert (por_tipo["agregado"]["aciertos"], por_tipo["agregado"]["total"]) == (0, 2)
    assert carga["deteccion"]["total"]["total"] == len(clave["errores"])
    assert "- tipos que agregó quien sembró (ningún sistema los conoce): 0 de 2 (0,0 %)" in texto


def test_sin_tipos_agregados_el_informe_no_los_nombra(informe) -> None:
    carga, texto = informe
    assert "agregado" not in carga["deteccion"]["por_tipo"]
    assert "agregó" not in texto


def test_la_linea_base_detecta_todos_los_tipos_y_no_todo(informe) -> None:
    """Referencia de desarrollo: ni cero (las reglas sirven) ni todo (el banco no es a su
    medida)."""
    carga, _ = informe
    por_tipo = carga["deteccion"]["por_tipo"]
    assert all(f["aciertos"] > 0 for f in por_tipo.values())
    total = carga["deteccion"]["total"]
    assert total["aciertos"] < total["total"]


def test_el_resumen_va_en_coma_decimal_y_declara_la_cota(informe) -> None:
    _, texto = informe
    assert "Wilson 95 %" in texto
    assert "COTA OPTIMISTA" in texto
    texto.encode("cp1252")
    assert re.search(r"[0-9],[0-9] %", texto)
    assert not re.search(r"[0-9]\.[0-9]+ %", texto)


def test_un_revisor_que_lee_la_clave_detecta_todo_sin_falsos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cualquier revisor con el contrato se mide igual; uno perfecto da 100 % y kappa 1."""
    clave = bs.cargar_banco(FIXTURE).clave

    class Oraculo:
        nombre = "oraculo"

        def __init__(self) -> None:
            self.libros = iter(sorted({e.libro for e in clave}))

        def revisar(self, partidas):
            libro = next(self.libros)
            return [_aviso(e.fila, e.tipo) for e in clave if e.libro == libro]

    monkeypatch.setitem(ms.REVISORES, "oraculo", Oraculo)
    destino, _ = ms.ejecutar(FIXTURE, tmp_path, revisor="oraculo")
    carga = json.loads(destino.read_text(encoding="utf-8"))
    assert carga["deteccion"]["total"]["aciertos"] == len(clave)
    assert carga["falsos_avisos"]["falsos"] == 0
    assert carga["kappa"]["kappa"] == "1,000"


# --- errores de entrada: código 2 -----------------------------------------------------------------


def test_main_devuelve_0_e_imprime_el_resumen(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert ms.main(["--banco", str(FIXTURE), "--salida", str(tmp_path)]) == 0
    assert "palabras_clave" in capsys.readouterr().out


def test_main_con_un_revisor_desconocido_devuelve_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # «ia» ya es un revisor (T10, se mide con las grabaciones): el desconocido es otro.
    argumentos = ["--banco", str(FIXTURE), "--salida", str(tmp_path), "--revisor", "adivino"]
    assert ms.main(argumentos) == 2
    salida = capsys.readouterr().out
    assert "«adivino»" in salida and "palabras_clave" in salida
    assert list(tmp_path.iterdir()) == []


def test_main_con_salida_dentro_del_repositorio_devuelve_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert ms.main(["--banco", str(FIXTURE), "--salida", str(RAIZ / "tmp_medicion")]) == 2
    assert "repositorio" in capsys.readouterr().out
    assert not (RAIZ / "tmp_medicion").exists()


def test_main_no_sobrescribe_un_informe(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert ms.main(["--banco", str(FIXTURE), "--salida", str(tmp_path)]) == 0
    assert ms.main(["--banco", str(FIXTURE), "--salida", str(tmp_path)]) == 2


def test_main_con_un_banco_vacio_devuelve_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    banco = tmp_path / "banco"
    banco.mkdir()
    (banco / "indice.json").write_text(
        '{"semilla": 1, "libros": [], "clave": "clave.json"}', encoding="utf-8"
    )
    assert ms.main(["--banco", str(banco), "--salida", str(tmp_path / "s")]) == 2
    assert "ningún libro" in capsys.readouterr().out


def test_main_con_una_clave_mal_formada_devuelve_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    banco = tmp_path / "banco"
    banco.mkdir()
    for ruta in FIXTURE.iterdir():
        (banco / ruta.name).write_bytes(ruta.read_bytes())
    clave = json.loads((banco / "clave.json").read_text(encoding="utf-8"))
    clave["errores"][0]["tipo"] = "ortografia"
    (banco / "clave.json").write_text(json.dumps(clave), encoding="utf-8")
    assert ms.main(["--banco", str(banco), "--salida", str(tmp_path / "s")]) == 2
    assert "ortografia" in capsys.readouterr().out
