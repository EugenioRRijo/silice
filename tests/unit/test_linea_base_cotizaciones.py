"""Pruebas de la línea base por reglas de la capacidad A (E0-03) y de su medición.

- `scripts/medicion_ia/linea_base_cotizaciones.py`: `extraer_por_reglas` (expresiones regulares y
  palabras clave; las cifras con `cifra_escrita`) y `exactitud_por_campo` (aciertos y total por
  campo, emparejando las líneas por insumo normalizado).
- `scripts/medir_cotizaciones.py`: corre la línea base sobre el banco y guarda el JSON fuera del
  repositorio. No llama a ninguna IA.

Los oráculos son cotizaciones escritas a mano en esta prueba y su lectura hecha a mano.
"""

from __future__ import annotations

import hashlib
import json
import re
from decimal import Decimal
from enum import StrEnum
from pathlib import Path

import pytest

from aplicacion.cifras import cifra_escrita
from scripts import medir_cotizaciones as mc
from scripts.medicion_ia import Extraccion, Formato, huella_lf
from scripts.medicion_ia import banco_cotizaciones as bc
from scripts.medicion_ia import linea_base_cotizaciones as lb

CAMPOS = (
    "insumo",
    "unidad",
    "precio",
    "moneda",
    "tasa_declarada",
    "fecha",
    "validez_dias",
    "proveedor",
    "iva_incluido",
    "flete_aparte",
)

WHATSAPP = """\
14/11/2026, 9:30 a. m. - Ing. Obra: Buenos días, me cotiza arena y piedra?
14/11/2026, 9:32 a. m. - Agregados Turbián C.A.: Buenos días ing, le paso precios
14/11/2026, 9:33 a. m. - Agregados Turbián C.A.: - Arena lavada: $ 22,50 el m3
14/11/2026, 9:33 a. m. - Agregados Turbián C.A.: - Piedra picada 3/4": 31 USD x m3
14/11/2026, 9:34 a. m. - Agregados Turbián C.A.: Precios a tasa BCV, + IVA. Flete aparte.
14/11/2026, 9:34 a. m. - Agregados Turbián C.A.: Válido por 3 días
"""


def _por_insumo(lineas: list[dict]) -> dict[str, dict]:
    return {linea["insumo"]: linea for linea in lineas}


# --- extraer_por_reglas: una cotización de WhatsApp leída a mano ------------------------------


def test_lee_las_lineas_de_un_chat_de_whatsapp() -> None:
    lineas = lb.extraer_por_reglas(WHATSAPP)
    assert [linea["insumo"] for linea in lineas] == ["Arena lavada", 'Piedra picada 3/4"']
    arena, piedra = lineas
    assert cifra_escrita(arena["precio"]) == Decimal("22.5")
    assert cifra_escrita(piedra["precio"]) == Decimal("31")
    for linea in lineas:
        assert linea["unidad"] == "m3"
        assert linea["moneda"] == "USD"
        assert linea["tasa_declarada"] == "BCV"
        assert linea["fecha"] == "2026-11-14"
        assert linea["validez_dias"] == 3
        assert linea["proveedor"] == "Agregados Turbián C.A."  # quien escribe la línea, no «Ing.»
        assert linea["iva_incluido"] is False
        assert linea["flete_aparte"] is True


def test_cada_propuesta_trae_los_diez_campos_y_su_fragmento() -> None:
    for linea in lb.extraer_por_reglas(WHATSAPP):
        assert tuple(linea)[: len(CAMPOS)] == CAMPOS
        assert set(linea) == {*CAMPOS, "fragmento"}
        assert linea["insumo"] in linea["fragmento"]


def test_el_precio_aparece_literal_en_el_fragmento_citado() -> None:
    # §4, regla 2 del diseño: el número que se propone está escrito en el fragmento.
    texto = "Proveedor: Concretos Ostravel\nFecha: 03/10/2026\n- Arena lavada Bs. 1.020,00 el m3\n"
    (linea,) = lb.extraer_por_reglas(texto)
    assert "1.020,00" in linea["fragmento"]
    assert cifra_escrita(linea["precio"]) == Decimal("1020")


@pytest.mark.parametrize(
    ("escrito", "moneda"),
    [
        ("$ 12,50", "USD"),
        ("$12,50", "USD"),
        ("12,50 $", "USD"),
        ("12,50 USD", "USD"),
        ("USD 12,50", "USD"),
        ("Bs. 455,00", "Bs"),
        ("Bs 455,00", "Bs"),
        ("Bs.S 455,00", "Bs"),
        ("455,00 Bs.S", "Bs"),
        ("455,00 Bs", "Bs"),
    ],
)
def test_reconoce_la_moneda_junto_al_precio(escrito: str, moneda: str) -> None:
    (linea,) = lb.extraer_por_reglas(f"- Cemento Portland tipo I: {escrito} por saco")
    assert linea["moneda"] == moneda
    assert linea["unidad"] == "saco"
    assert linea["insumo"] == "Cemento Portland tipo I"


def test_moneda_declarada_para_toda_la_cotizacion() -> None:
    texto = "Precios en dólares\nBase granular m3 ..... 18,40\nGasoil (litro) ..... 0,52\n"
    lineas = _por_insumo(lb.extraer_por_reglas(texto))
    assert set(lineas) == {"Base granular", "Gasoil"}
    assert lineas["Base granular"]["moneda"] == "USD"
    assert lineas["Base granular"]["unidad"] == "m3"
    assert lineas["Gasoil"]["unidad"] == "l"
    assert cifra_escrita(lineas["Gasoil"]["precio"]) == Decimal("0.52")


@pytest.mark.parametrize(
    ("condicion", "tasa"),
    [
        ("Precios a tasa BCV", "BCV"),
        ("Se cancela a BCV del día", "BCV"),
        ("tasa 36,5", "36,5"),
        ("Calculado a tasa: 40,25 Bs/$", "40,25"),
        # con las dos, manda la cifra: dice más que «BCV» (hallazgo 5 del árbitro)
        ("Precios a tasa BCV 36,5 Bs/$", "36,5"),
        ("Pago de contado", None),
    ],
)
def test_la_tasa_declarada(condicion: str, tasa: str | None) -> None:
    (linea,) = lb.extraer_por_reglas(f"- Arena lavada: $ 22,50 el m3\n{condicion}\n")
    assert linea["tasa_declarada"] == tasa


def test_la_linea_de_la_tasa_no_se_lee_como_un_insumo() -> None:
    lineas = lb.extraer_por_reglas("- Arena lavada: 800,00 Bs el m3\nCalculado a tasa 36,5 Bs/$\n")
    assert [linea["insumo"] for linea in lineas] == ["Arena lavada"]


def test_una_tasa_ilegible_no_se_adivina() -> None:
    (linea,) = lb.extraer_por_reglas("- Arena lavada: $ 22,50 el m3\ntasa 36.50\n")
    assert linea["tasa_declarada"] is None


@pytest.mark.parametrize(
    ("escrito", "valor"),
    [("1.250,00", Decimal("1250")), ("1250,00", Decimal("1250")), ("1250", Decimal("1250")),
     ("0,85", Decimal("0.85")), ("12.345.678,9", Decimal("12345678.9"))],
)  # fmt: skip
def test_las_cifras_se_leen_con_coma_decimal_y_punto_de_miles(escrito: str, valor: Decimal) -> None:
    (linea,) = lb.extraer_por_reglas(f"- Mezcla asfáltica en caliente: $ {escrito} la tonelada")
    assert cifra_escrita(linea["precio"]) == valor
    assert linea["unidad"] == "t"


@pytest.mark.parametrize("escrito", ["1,250.00", "22.50", "0.85"])
def test_una_cifra_anglosajona_se_descarta_sin_adivinar(escrito: str) -> None:
    (linea,) = lb.extraer_por_reglas(f"- Mezcla asfáltica en caliente: $ {escrito} la tonelada")
    assert linea["precio"] is None
    assert linea["insumo"] == "Mezcla asfáltica en caliente"


@pytest.mark.parametrize(
    ("condicion", "iva"),
    [("IVA incluido", True), ("precios con IVA incluido", True), ("incluye IVA", True),
     ("+ IVA", False), ("más IVA", False), ("no incluye IVA", False), ("precios sin IVA", False),
     ("Pago de contado", None)],
)  # fmt: skip
def test_el_iva(condicion: str, iva: bool | None) -> None:
    (linea,) = lb.extraer_por_reglas(f"- Arena lavada: $ 22,50 el m3\n{condicion}\n")
    assert linea["iva_incluido"] is iva


@pytest.mark.parametrize(
    ("condicion", "flete"),
    [("flete aparte", True), ("flete no incluido", True), ("el flete va aparte", True),
     ("no incluye flete", True), ("flete incluido", False), ("incluye flete", False),
     ("puesto en obra", False), ("Pago de contado", None)],
)  # fmt: skip
def test_el_flete(condicion: str, flete: bool | None) -> None:
    (linea,) = lb.extraer_por_reglas(f"- Arena lavada: $ 22,50 el m3\n{condicion}\n")
    assert linea["flete_aparte"] is flete


@pytest.mark.parametrize(
    ("condicion", "dias"),
    [("válido por 3 días", 3), ("validez: 5 días", 5), ("oferta válida 72 horas", 3),
     ("precios válidos por 15 días", 15), ("Pago de contado", None),
     ("oferta válida 36 horas", None), ("oferta válida 24 horas", 1)],
)  # fmt: skip
def test_la_validez(condicion: str, dias: int | None) -> None:
    (linea,) = lb.extraer_por_reglas(f"- Arena lavada: $ 22,50 el m3\n{condicion}\n")
    assert linea["validez_dias"] == dias


@pytest.mark.parametrize(
    ("encabezado", "fecha"),
    [("Fecha: 03/10/2026", "2026-10-03"), ("Fecha: 03-10-2026", "2026-10-03"),
     ("Caracas, 3 de octubre de 2026", "2026-10-03"),
     ("[03/10/26, 08:15] Concretos Ostravel: Buenos días", "2026-10-03"),
     ("Sin fecha", None), ("Fecha: 31/02/2026", None)],
)  # fmt: skip
def test_la_fecha(encabezado: str, fecha: str | None) -> None:
    (linea,) = lb.extraer_por_reglas(f"{encabezado}\n- Arena lavada: $ 22,50 el m3\n")
    assert linea["fecha"] == fecha


def test_la_fecha_del_encabezado_del_chat_manda_sobre_la_del_cuerpo() -> None:
    """Hallazgo 5 del árbitro: el precio vale el día en que se envió el mensaje, aunque el texto
    pegado antes nombre otra fecha (aquí, la de una cotización anterior que se reenvía)."""
    texto = (
        "Reenvío la cotización N.° 45 del 10/11/2026 con precios nuevos\n"
        "14/11/2026, 9:32 a. m. - Agregados Turbián C.A.: - Arena lavada: $ 22,50 el m3\n"
    )
    (linea,) = lb.extraer_por_reglas(texto)
    assert linea["fecha"] == "2026-11-14"


@pytest.mark.parametrize(
    ("texto", "proveedor"),
    [("Proveedor: Concretos Ostravel\n- Arena lavada: $ 22,50 el m3", "Concretos Ostravel"),
     ("- Arena lavada: $ 22,50 el m3\nAtte. Suministros Pirindó", "Suministros Pirindó"),
     ("[03/10/26, 08:15] Concretos Ostravel: - Arena lavada: $ 22,50 el m3", "Concretos Ostravel"),
     ("- Arena lavada: $ 22,50 el m3", None)],
)  # fmt: skip
def test_el_proveedor(texto: str, proveedor: str | None) -> None:
    (linea,) = lb.extraer_por_reglas(texto)
    assert linea["proveedor"] == proveedor


@pytest.mark.parametrize(
    "texto", ["", "   \n\n", "Buenos días, ing. Mañana le paso los precios.", "Quedo atento."]
)
def test_sin_precios_no_propone_nada(texto: str) -> None:
    assert lb.extraer_por_reglas(texto) == []


def test_unidades_escritas_de_varias_formas() -> None:
    texto = (
        "- Arena lavada: $ 22,50 por metro cúbico\n"
        "- Geotextil no tejido: $ 1,80 el m²\n"
        "- Pintura de tráfico blanca: $ 31,00 el galón\n"
        '- Tubo de concreto de 36": $ 140,00 metro lineal\n'
        "- Alquiler de vibrocompactador: $ 190,00 por día\n"
        "- Cemento asfáltico AC-20: $ 0,85 el kilo\n"
    )
    unidades = {linea["insumo"]: linea["unidad"] for linea in lb.extraer_por_reglas(texto)}
    assert unidades == {
        "Arena lavada": "m3",
        "Geotextil no tejido": "m2",
        "Pintura de tráfico blanca": "galón",
        'Tubo de concreto de 36"': "ml",
        "Alquiler de vibrocompactador": "día",
        "Cemento asfáltico AC-20": "kg",
    }


def test_los_numeros_del_nombre_del_insumo_no_son_el_precio() -> None:
    texto = 'Precios en USD\n- Emulsión asfáltica RC-250 (litro) 1,20\n- Cabilla de 1/2" kg 1,35\n'
    lineas = _por_insumo(lb.extraer_por_reglas(texto))
    assert cifra_escrita(lineas["Emulsión asfáltica RC-250"]["precio"]) == Decimal("1.2")
    assert cifra_escrita(lineas['Cabilla de 1/2"']["precio"]) == Decimal("1.35")


# --- el extractor por reglas no lee PDF ni imágenes, y lo declara ----------------------------


@pytest.mark.parametrize("formato", ["pdf", "imagen"])
def test_el_extractor_por_reglas_no_lee_pdf_ni_imagen(formato: str, tmp_path: Path) -> None:
    extraccion = lb.ExtractorPorReglas().extraer(tmp_path / f"no_existe.{formato}", formato)
    assert extraccion.leida is False
    assert extraccion.lineas == []
    assert "regla" in extraccion.motivo
    assert "PDF" in extraccion.motivo and "imagen" in extraccion.motivo


def test_el_extractor_por_reglas_lee_un_archivo_de_texto(tmp_path: Path) -> None:
    ruta = tmp_path / "c.txt"
    ruta.write_bytes(WHATSAPP.encode("utf-8"))
    extraccion = lb.ExtractorPorReglas().extraer(ruta, "texto")
    assert extraccion.leida is True
    assert extraccion.motivo is None
    assert extraccion.lineas == lb.extraer_por_reglas(WHATSAPP)


def test_el_extractor_lee_igual_un_texto_con_fin_de_linea_crlf(tmp_path: Path) -> None:
    ruta = tmp_path / "c.txt"
    ruta.write_bytes(WHATSAPP.replace("\n", "\r\n").encode("utf-8"))
    assert lb.ExtractorPorReglas().extraer(ruta, "texto").lineas == lb.extraer_por_reglas(WHATSAPP)


# --- la forma de una extracción y de un formato (hallazgo 6 del árbitro) -------------------------


@pytest.mark.parametrize(
    ("lineas", "leida", "motivo"),
    [([{"insumo": "Arena"}], False, "no la leyó"), ([], True, "un motivo de más"),
     ([], False, None), ([], False, "  "), ([], True, "")],
    ids=["no-leida-con-lineas", "leida-con-motivo", "no-leida-sin-motivo", "motivo-en-blanco",
         "leida-con-motivo-vacio"],
)  # fmt: skip
def test_una_extraccion_ilegal_no_se_puede_construir(lineas, leida: bool, motivo) -> None:
    with pytest.raises(ValueError, match="extracción"):
        Extraccion(lineas, leida=leida, motivo=motivo)


def test_una_extraccion_legal_se_construye() -> None:
    assert Extraccion([{"insumo": "Arena"}]).leida is True
    assert Extraccion([], leida=False, motivo="no lee PDF").motivo == "no lee PDF"
    assert Extraccion([]).lineas == []  # leída y sin líneas: una cotización vacía


def test_los_formatos_son_un_conjunto_cerrado() -> None:
    assert issubclass(Formato, StrEnum)
    assert {f.value for f in Formato} == {"texto", "pdf", "imagen"}
    assert bc.FORMATOS == tuple(Formato)
    with pytest.raises(ValueError):
        Formato("docx")


def test_el_extractor_por_reglas_declara_sus_formatos_con_el_enum() -> None:
    assert lb.ExtractorPorReglas().formatos == frozenset({Formato.TEXTO})


def test_el_banco_cargado_trae_el_formato_como_enum() -> None:
    _, entradas = mc.cargar_banco(bc.CARPETA_FIXTURE)
    assert all(isinstance(e.formato, Formato) for e in entradas)
    assert {e.formato for e in entradas} == set(Formato)


def test_la_huella_lf_es_la_misma_con_crlf(tmp_path: Path) -> None:
    lf, crlf = tmp_path / "lf.txt", tmp_path / "crlf.txt"
    lf.write_bytes(b"a\nb\n")
    crlf.write_bytes(b"a\r\nb\r\n")
    assert huella_lf(lf) == huella_lf(crlf) == hashlib.sha256(b"a\nb\n").hexdigest()


# --- exactitud_por_campo ---------------------------------------------------------------------


def _linea(**cambios: object) -> dict:
    base: dict[str, object] = {
        "insumo": "Arena lavada",
        "unidad": "m3",
        "precio": "1.250,00",
        "moneda": "Bs",
        "tasa_declarada": "36,5",
        "fecha": "2026-11-14",
        "validez_dias": 3,
        "proveedor": "Agregados Turbián C.A.",
        "iva_incluido": None,
        "flete_aparte": True,
    }
    base.update(cambios)
    return base


def test_exactitud_perfecta() -> None:
    verdad = [_linea(), _linea(insumo="Base granular")]
    assert lb.exactitud_por_campo(verdad, verdad) == {c: (2, 2) for c in CAMPOS}


def test_exactitud_devuelve_los_campos_en_orden() -> None:
    assert tuple(lb.exactitud_por_campo([], [_linea()])) == CAMPOS


def test_sin_propuestas_todo_es_fallo_y_sin_verdad_todo_es_cero() -> None:
    assert lb.exactitud_por_campo([], [_linea(), _linea(insumo="Gasoil")]) == {
        c: (0, 2) for c in CAMPOS
    }
    assert lb.exactitud_por_campo([_linea()], []) == {c: (0, 0) for c in CAMPOS}


def test_empareja_por_insumo_normalizado_sin_importar_el_orden() -> None:
    verdad = [_linea(), _linea(insumo="Emulsión asfáltica RC-250")]
    propuestas = [_linea(insumo="EMULSION  asfaltica rc 250"), _linea(insumo="arena LAVADA.")]
    assert lb.exactitud_por_campo(propuestas, verdad)["insumo"] == (2, 2)
    assert lb.exactitud_por_campo(propuestas, verdad)["precio"] == (2, 2)


@pytest.mark.parametrize(
    ("escrito", "en_la_clave"),
    [
        ("Piedra picada Nº 1", "Piedra picada N° 1"),
        ("Piedra picada N° 1", "Piedra picada Nº 1"),
        ("Piedra picada N.º1", "Piedra picada N° 1"),
        ("Codo de 45º", "Codo de 45°"),
    ],
)
def test_el_signo_de_ordinal_y_el_de_grado_son_el_mismo(escrito: str, en_la_clave: str) -> None:
    """Se ven iguales y se teclean uno por otro. En el ensayo del 2026-12-25 una línea bien leída
    contó como omitida y también como inventada solo por eso."""
    propuestas, verdad = [_linea(insumo=escrito)], [_linea(insumo=en_la_clave)]
    assert lb.exactitud_por_campo(propuestas, verdad) == {c: (1, 1) for c in CAMPOS}
    assert lb.lineas_sobrantes(propuestas, verdad) == 0


@pytest.mark.parametrize("escrito", ["Piedra picada Nº 2", "Piedra picada Nº 11", "Piedra picada"])
def test_el_signo_no_junta_insumos_distintos(escrito: str) -> None:
    propuestas, verdad = [_linea(insumo=escrito)], [_linea(insumo="Piedra picada N° 1")]
    assert lb.exactitud_por_campo(propuestas, verdad)["insumo"] == (0, 1)


@pytest.mark.parametrize(
    ("propuesto", "acierta"),
    [("1.250,00", True), ("1250", True), ("1250,0", True), ("1.250", True),
     ("1,250.00", False), ("1.250,01", False), (None, False), ("mil", False)],
)  # fmt: skip
def test_el_precio_se_compara_normalizado(propuesto: str | None, acierta: bool) -> None:
    resultado = lb.exactitud_por_campo([_linea(precio=propuesto)], [_linea()])
    assert resultado["precio"] == (int(acierta), 1)


@pytest.mark.parametrize(
    ("propuesta", "verdad", "acierta"),
    [("36,50", "36,5", True), ("bcv", "BCV", True), (None, None, True), ("BCV", "36,5", False),
     (None, "BCV", False), ("36,5", None, False)],
)  # fmt: skip
def test_la_tasa_se_compara_normalizada(propuesta, verdad, acierta: bool) -> None:
    resultado = lb.exactitud_por_campo(
        [_linea(tasa_declarada=propuesta)], [_linea(tasa_declarada=verdad)]
    )
    assert resultado["tasa_declarada"] == (int(acierta), 1)


def test_un_campo_distinto_solo_resta_en_ese_campo() -> None:
    resultado = lb.exactitud_por_campo([_linea(moneda="USD", flete_aparte=None)], [_linea()])
    assert resultado["moneda"] == (0, 1)
    assert resultado["flete_aparte"] == (0, 1)
    assert all(resultado[c] == (1, 1) for c in CAMPOS if c not in {"moneda", "flete_aparte"})


@pytest.mark.parametrize(
    ("propuesto", "verdadero", "acierta"),
    [(True, True, True), (None, None, True), (False, None, False), (1, True, False),
     (0, False, False), ("sí", True, False)],
)  # fmt: skip
def test_iva_y_flete_exigen_un_booleano_o_null(propuesto, verdadero, acierta: bool) -> None:
    # Un extractor que responde 1 o «sí» no dice «IVA incluido»: no se le acredita.
    resultado = lb.exactitud_por_campo(
        [_linea(iva_incluido=propuesto, flete_aparte=propuesto)],
        [_linea(iva_incluido=verdadero, flete_aparte=verdadero)],
    )
    assert resultado["iva_incluido"] == (int(acierta), 1)
    assert resultado["flete_aparte"] == (int(acierta), 1)


@pytest.mark.parametrize(("propuesto", "acierta"), [(3, True), ("3", False), (3.0, False)])
def test_la_validez_exige_un_entero(propuesto, acierta: bool) -> None:
    resultado = lb.exactitud_por_campo([_linea(validez_dias=propuesto)], [_linea()])
    assert resultado["validez_dias"] == (int(acierta), 1)


def test_el_proveedor_y_la_unidad_se_comparan_normalizados() -> None:
    resultado = lb.exactitud_por_campo(
        [_linea(proveedor="agregados turbian c a", unidad="M3")], [_linea()]
    )
    assert resultado["proveedor"] == (1, 1)
    assert resultado["unidad"] == (1, 1)


def test_empareja_por_insumo_y_no_por_posicion() -> None:
    verdad = [_linea(insumo="Arena lavada", precio="10"), _linea(insumo="Gasoil", precio="0,50")]
    propuestas = [
        _linea(insumo="Gasoil", precio="0,50"),
        _linea(insumo="Arena lavada", precio="10"),
    ]
    resultado = lb.exactitud_por_campo(propuestas, verdad)
    assert resultado["insumo"] == (2, 2)
    assert resultado["precio"] == (2, 2)


def test_una_propuesta_de_otro_insumo_no_acierta_nada() -> None:
    resultado = lb.exactitud_por_campo([_linea(insumo="Gasoil")], [_linea(insumo="Arena lavada")])
    assert resultado == {campo: (0, 1) for campo in CAMPOS}
    assert lb.lineas_sobrantes([_linea(insumo="Gasoil")], [_linea(insumo="Arena lavada")]) == 1


def test_un_insumo_propuesto_dos_veces_se_empareja_una_sola() -> None:
    verdad = [_linea()]
    propuestas = [_linea(precio="9,99"), _linea()]
    resultado = lb.exactitud_por_campo(propuestas, verdad)
    assert resultado["insumo"] == (1, 1)
    assert resultado["precio"] == (0, 1)  # cuenta la primera propuesta, no la que más conviene
    assert lb.lineas_sobrantes(propuestas, verdad) == 1


def test_las_propuestas_sobrantes_no_cambian_el_total() -> None:
    propuestas = [_linea(), _linea(insumo="Gasoil"), _linea(insumo="Cemento")]
    assert lb.exactitud_por_campo(propuestas, [_linea()])["insumo"] == (1, 1)
    assert lb.lineas_sobrantes(propuestas, [_linea()]) == 2
    assert lb.lineas_sobrantes([], [_linea()]) == 0


# --- la línea base sobre el banco ficticio --------------------------------------------------


#: Aciertos de la línea base sobre las cotizaciones en texto del banco, medidos una vez
#: (`medir_cotizaciones.py`, 2026-12-01: 137 líneas en texto). Son COTAS INFERIORES: si una regla
#: empeora, esta prueba cae; si mejora, se suben aquí a mano.
COTA_SOLO_TEXTO = {
    "insumo": 122, "unidad": 122, "precio": 89, "moneda": 122, "tasa_declarada": 122,
    "fecha": 122, "validez_dias": 111, "proveedor": 122, "iva_incluido": 109, "flete_aparte": 105,
}  # fmt: skip
#: Propuestas que no están en la verdad, medidas el mismo día: cota SUPERIOR.
COTA_SOBRANTES = 13


def test_sobre_el_banco_ninguna_regla_rinde_menos_que_lo_medido() -> None:
    textos = [c for c in bc.construir_banco() if c.formato == "texto"]
    aciertos = {campo: 0 for campo in CAMPOS}
    sobrantes = 0
    for cot in textos:
        propuestas = lb.extraer_por_reglas(cot.texto)
        sobrantes += lb.lineas_sobrantes(propuestas, list(cot.lineas))
        for campo, (bien, _) in lb.exactitud_por_campo(propuestas, list(cot.lineas)).items():
            aciertos[campo] += bien
    assert sum(len(c.lineas) for c in textos) == 137
    caidas = {c: (aciertos[c], cota) for c, cota in COTA_SOLO_TEXTO.items() if aciertos[c] < cota}
    assert caidas == {}, f"campos por debajo de su cota (aciertos, cota): {caidas}"
    assert sobrantes <= COTA_SOBRANTES


# --- medir_cotizaciones ---------------------------------------------------------------------


@pytest.fixture
def banco_en_disco(tmp_path: Path) -> Path:
    carpeta = tmp_path / "banco"
    bc.generar_banco(carpeta, binarios=False)
    return carpeta


def _medir(banco: Path, tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "repo"
    repo.mkdir(exist_ok=True)
    return mc.ejecutar(banco, tmp_path / "medicion", raiz_repo=repo)


def test_medir_escribe_el_json_con_sus_claves(banco_en_disco: Path, tmp_path: Path) -> None:
    destino, _ = _medir(banco_en_disco, tmp_path)
    carga = json.loads(destino.read_text(encoding="utf-8"))
    # la métrica también se congela con su huella (protocolo §3.6)
    assert carga["manifiesto"]["sha256_metrica"] == huella_lf(Path(mc.__file__))
    assert set(carga) == {
        "extractor",
        "manifiesto",
        "banco",
        "por_campo",
        "por_campo_solo_texto",
        # F12 (protocolo §3.5): por formato, línea completa, omitidas e inventadas
        "por_campo_por_formato",
        "linea_completa_correcta",
        "lineas_omitidas",
        "lineas_inventadas",
        # F1 de la revisión de #254: las métricas por línea, también por formato y solo en texto
        "lineas_por_formato",
        "lineas_solo_texto",
        "lineas_sobrantes",
        "no_leidas",
        "cotizaciones",
    }
    assert "por_linea" not in carga["cotizaciones"][0]  # la cuenta por línea no va al JSON
    assert carga["extractor"] == "reglas"
    assert carga["manifiesto"]["semilla_banco"] == bc.SEMILLA
    assert carga["banco"]["cotizaciones"] == len(bc.construir_banco())
    assert tuple(carga["por_campo"]) == CAMPOS
    for campo in CAMPOS:
        fila = carga["por_campo"][campo]
        assert set(fila) == {"aciertos", "total", "exactitud", "intervalo_wilson_95"}
        assert 0 <= fila["aciertos"] <= fila["total"]


def test_medir_cuenta_todas_las_lineas_de_la_verdad(banco_en_disco: Path, tmp_path: Path) -> None:
    destino, _ = _medir(banco_en_disco, tmp_path)
    carga = json.loads(destino.read_text(encoding="utf-8"))
    banco = bc.construir_banco()
    total = sum(len(c.lineas) for c in banco)
    solo_texto = sum(len(c.lineas) for c in banco if c.formato == "texto")
    assert all(carga["por_campo"][c]["total"] == total for c in CAMPOS)
    assert all(carga["por_campo_solo_texto"][c]["total"] == solo_texto for c in CAMPOS)


def test_medir_agrega_bien_la_metrica_de_cada_cotizacion(
    banco_en_disco: Path, tmp_path: Path
) -> None:
    """Solo cubre la AGREGACIÓN: que el informe sume, cotización por cotización, lo mismo que
    `exactitud_por_campo`. No valida las reglas ni la métrica (el oráculo usa las mismas
    funciones); eso lo hacen las pruebas escritas a mano de arriba y las cotas sobre el banco."""
    destino, _ = _medir(banco_en_disco, tmp_path)
    carga = json.loads(destino.read_text(encoding="utf-8"))
    esperado = {c: 0 for c in CAMPOS}
    for cot in bc.construir_banco():
        if cot.formato == "texto":
            parcial = lb.exactitud_por_campo(lb.extraer_por_reglas(cot.texto), list(cot.lineas))
            for campo in CAMPOS:
                esperado[campo] += parcial[campo][0]
    assert {c: carga["por_campo"][c]["aciertos"] for c in CAMPOS} == esperado


def test_medir_declara_las_cotizaciones_que_no_leyo(banco_en_disco: Path, tmp_path: Path) -> None:
    destino, texto = _medir(banco_en_disco, tmp_path)
    carga = json.loads(destino.read_text(encoding="utf-8"))
    no_texto = [c.id for c in bc.construir_banco() if c.formato != "texto"]
    assert [n["id"] for n in carga["no_leidas"]] == no_texto
    assert all("regla" in n["motivo"] for n in carga["no_leidas"])
    assert f"No leyó {len(no_texto)} cotizaciones" in texto


def test_el_resumen_va_con_coma_decimal_y_en_cp1252(banco_en_disco: Path, tmp_path: Path) -> None:
    destino, texto = _medir(banco_en_disco, tmp_path)
    texto.encode("cp1252")
    assert "Exactitud por campo" in texto
    for campo in CAMPOS:
        assert f"- {campo}: " in texto
    assert " %" in texto and "," in texto
    assert re.search(r"[0-9]\.[0-9]", texto.split("Informe JSON:")[0]) is None  # sin punto decimal
    assert str(destino) in texto


def test_medir_se_niega_a_escribir_dentro_del_repositorio(banco_en_disco: Path) -> None:
    with pytest.raises(ValueError, match="repositorio"):
        mc.ejecutar(banco_en_disco, mc.RAIZ / "docs")


def test_main_con_salida_dentro_del_repositorio_devuelve_2(
    banco_en_disco: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert mc.main(["--banco", str(banco_en_disco), "--salida", str(mc.RAIZ / "docs")]) == 2
    assert "repositorio" in capsys.readouterr().out


def test_main_no_sobrescribe_un_informe_y_devuelve_2(
    banco_en_disco: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _main_en(banco_en_disco, tmp_path) == 0
    capsys.readouterr()
    assert _main_en(banco_en_disco, tmp_path) == 2
    assert "ya existe" in capsys.readouterr().out


def test_medir_no_sobrescribe_un_informe(banco_en_disco: Path, tmp_path: Path) -> None:
    _medir(banco_en_disco, tmp_path)
    with pytest.raises(mc.DestinoInvalido, match="ya existe"):
        _medir(banco_en_disco, tmp_path)


def test_un_defecto_del_programa_no_se_disfraza_de_error_de_entrada(
    banco_en_disco: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Solo `BancoInvalido` y `DestinoInvalido` son errores de entrada (código 2); un ValueError
    # que nace de un defecto sale con su traza.
    class Defectuoso:
        nombre = "defectuoso"
        formatos = frozenset({"texto"})

        def extraer(self, ruta: Path, formato: str):
            raise ValueError("defecto del extractor")

    monkeypatch.setitem(mc.EXTRACTORES, "defectuoso", Defectuoso)
    repo = tmp_path / "repo"
    repo.mkdir()
    argv = ["--banco", str(banco_en_disco), "--salida", str(tmp_path / "m"),
            "--raiz-repo", str(repo), "--extractor", "defectuoso"]  # fmt: skip
    with pytest.raises(ValueError, match="defecto del extractor"):
        mc.main(argv)


def test_ningun_extractor_llama_a_una_ia_y_la_ia_pide_el_adaptador_de_t12() -> None:
    # T11 registra «ia» (reproduce las grabaciones de la corrida; se mide con `ejecutar_ia`). Sin
    # el adaptador real de T12 no se puede crear con `EXTRACTORES`, y `main` lo dice y sale con 2.
    assert set(mc.EXTRACTORES) == {"reglas", "ia"}
    with pytest.raises(mc.AdaptadorDeIANoDisponible):
        mc.EXTRACTORES["ia"]()
    assert mc.main(["--banco", "x", "--salida", "y", "--extractor", "ia"]) == 2
    with pytest.raises(SystemExit):
        mc.main(["--banco", "x", "--salida", "y", "--extractor", "otro"])


def test_main_devuelve_0_e_imprime_el_resumen(
    banco_en_disco: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    argv = ["--banco", str(banco_en_disco), "--salida", str(tmp_path / "m"), "--raiz-repo",
            str(repo), "--extractor", "reglas"]  # fmt: skip
    assert mc.main(argv) == 0
    assert "Exactitud por campo" in capsys.readouterr().out


def test_main_sin_indice_devuelve_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    codigo = mc.main(["--banco", str(vacia), "--salida", str(tmp_path / "m"), "--raiz-repo",
                      str(repo)])  # fmt: skip
    assert codigo == 2
    assert "indice.json" in capsys.readouterr().out


# --- el banco se valida al entrar (ub-mode: los datos se comprueban donde entran) ---------------


def _reescribir_verdad(banco: Path, cot_id: str, cambio) -> None:
    ruta = banco / f"{cot_id}.json"
    verdad = json.loads(ruta.read_bytes().decode("utf-8"))
    cambio(verdad)
    ruta.write_bytes(json.dumps(verdad, ensure_ascii=False).encode("utf-8"))


def _main_en(banco: Path, tmp_path: Path) -> int:
    repo = tmp_path / "repo"
    repo.mkdir(exist_ok=True)
    return mc.main(["--banco", str(banco), "--salida", str(tmp_path / "m"), "--raiz-repo",
                    str(repo)])  # fmt: skip


@pytest.mark.parametrize(
    ("cambio", "dice"),
    [
        (lambda v: v["lineas"][0].update(precio="1,250.00"), "precio"),
        (lambda v: v["lineas"][0].update(precio="0"), "precio"),
        (lambda v: v["lineas"][0].update(moneda="EUR"), "moneda"),
        (lambda v: v["lineas"][0].pop("flete_aparte"), "flete_aparte"),
        (lambda v: v["lineas"][0].update(fecha="14/11/2026"), "fecha"),
        (lambda v: v["lineas"][0].update(validez_dias="3"), "validez_dias"),
        (lambda v: v["lineas"][0].update(iva_incluido="sí"), "iva_incluido"),
        (lambda v: v["lineas"][0].update(tasa_declarada="36.5"), "tasa_declarada"),
        (lambda v: v.update(lineas=[]), "líneas"),
        (lambda v: v.update(lineas=[], ilegibles=0), "líneas"),
        (lambda v: v.update(ilegibles=-1), "ilegibles"),
        (lambda v: v.update(ilegibles="1"), "ilegibles"),
        (lambda v: v.update(ilegibles=True), "ilegibles"),
    ],
)
def test_medir_rechaza_una_verdad_mal_formada(
    banco_en_disco: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], cambio, dice: str
) -> None:
    _reescribir_verdad(banco_en_disco, "COT-001", cambio)
    assert _main_en(banco_en_disco, tmp_path) == 2
    salida = capsys.readouterr().out
    assert "COT-001" in salida and dice in salida
    assert not (tmp_path / "m").exists()  # no escribe un informe a medias


def test_medir_rechaza_un_formato_desconocido(
    banco_en_disco: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ruta = banco_en_disco / "indice.json"
    indice = json.loads(ruta.read_bytes().decode("utf-8"))
    indice["cotizaciones"][0]["formato"] = "docx"
    ruta.write_bytes(json.dumps(indice).encode("utf-8"))
    assert _main_en(banco_en_disco, tmp_path) == 2
    assert "docx" in capsys.readouterr().out


def test_medir_rechaza_una_verdad_que_falta(
    banco_en_disco: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (banco_en_disco / "COT-002.json").unlink()
    assert _main_en(banco_en_disco, tmp_path) == 2
    assert "COT-002.json" in capsys.readouterr().out


def _reescribir_indice(banco: Path, cambio) -> None:
    ruta = banco / "indice.json"
    indice = json.loads(ruta.read_bytes().decode("utf-8"))
    cambio(indice)
    ruta.write_bytes(json.dumps(indice, ensure_ascii=False).encode("utf-8"))


def test_medir_rechaza_un_indice_sin_cotizaciones(
    banco_en_disco: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _reescribir_indice(banco_en_disco, lambda i: i.update(cotizaciones=[]))
    assert _main_en(banco_en_disco, tmp_path) == 2
    assert "ninguna cotización" in capsys.readouterr().out


def test_medir_rechaza_un_texto_que_falta(
    banco_en_disco: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (banco_en_disco / "COT-001.txt").unlink()
    assert _main_en(banco_en_disco, tmp_path) == 2
    assert "COT-001.txt" in capsys.readouterr().out
    assert not (tmp_path / "m").exists()


@pytest.mark.parametrize("clave", ["archivo", "verdad"])
def test_medir_rechaza_una_ruta_que_sale_del_banco(
    banco_en_disco: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], clave: str
) -> None:
    afuera = banco_en_disco.parent / "afuera.json"
    afuera.write_bytes((banco_en_disco / "COT-001.json").read_bytes())
    _reescribir_indice(
        banco_en_disco, lambda i: i["cotizaciones"][0].update({clave: "../afuera.json"})
    )
    assert _main_en(banco_en_disco, tmp_path) == 2
    assert "fuera del banco" in capsys.readouterr().out


def test_un_texto_que_no_es_utf8_se_declara_no_leido(tmp_path: Path) -> None:
    ruta = tmp_path / "c.txt"
    ruta.write_bytes("- Arena lavada: Bs. 800,00 el m³\n".encode("latin-1"))
    extraccion = lb.ExtractorPorReglas().extraer(ruta, "texto")
    assert extraccion.leida is False
    assert extraccion.lineas == []
    assert "UTF-8" in extraccion.motivo


def test_medir_acepta_cualquier_extractor_con_la_interfaz(
    banco_en_disco: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # El lugar del futuro extractor con IA: cumple `Extractor` y se registra por nombre.
    from scripts.medicion_ia import Extraccion, Extractor

    class Falso:
        nombre = "falso"
        formatos = frozenset({"texto", "pdf", "imagen"})

        def extraer(self, ruta: Path, formato: str) -> Extraccion:
            return Extraccion([])

    assert isinstance(lb.ExtractorPorReglas(), Extractor)
    assert isinstance(Falso(), Extractor)
    monkeypatch.setitem(mc.EXTRACTORES, "falso", Falso)
    with pytest.raises(mc.BancoInvalido, match="COT-004.pdf"):  # lee PDF y el banco no lo trae
        mc.ejecutar(banco_en_disco, tmp_path / "m", extractor="falso", raiz_repo=tmp_path / "r")
