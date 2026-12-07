"""Caracterización de la validación de perfiles y de la heurística de retroceso (L3b2).

Fija, con casos construidos y mensajes escritos a mano, cada salida temprana de
`perfil._construir`, `perfil_apu_por_hoja._construir`, `retroceso._conjunto` y
`retroceso._cuerpo_repetido`, y el orden en que se informan los fallos (gana el primero).
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

import pytest

from adapters.hoja_empresa import perfil as p
from adapters.hoja_empresa import perfil_apu_por_hoja as pah
from adapters.hoja_empresa import retroceso as r
from adapters.hoja_empresa.perfil import PerfilInvalido

_PERFILES = Path(p.__file__).parent / "perfiles"
_BORRAR = object()


def _json(nombre: str) -> dict[str, Any]:
    return json.loads((_PERFILES / f"{nombre}.json").read_text(encoding="utf-8"))


def _con(base: dict[str, Any], *cambios: tuple[tuple[Any, ...], Any]) -> dict[str, Any]:
    d = copy.deepcopy(base)
    for ruta, valor in cambios:
        nodo = d
        for k in ruta[:-1]:
            nodo = nodo[k]
        if valor is _BORRAR:
            del nodo[ruta[-1]]
        else:
            nodo[ruta[-1]] = valor
    return d


# --- perfil._construir ---------------------------------------------------------------------------

_A = _json("arenaza")
_PRIMER_ROTULO = next(iter(_A["apu"]["rotulos"]))
_PRIMERA_PROG = next(iter(_A["programacion"]))
_PRIMER_PAPEL = next(iter(_A["estilo"]["paleta"]))

_CASOS_PERFIL = [
    ((), [1], "perfil 'arenaza': la raíz debe ser un objeto"),
    ((("nombre",), _BORRAR), None, "perfil 'arenaza': nombre debe ser un texto no vacío"),
    ((("nombre",), "otro"), None, "nombre 'otro' no coincide con el del archivo (arenaza.json)"),
    ((("hojas",), []), None, "perfil 'arenaza': hojas debe ser un objeto"),
    ((("hojas", "AUX"), _BORRAR), None, "perfil 'arenaza': hojas: faltan ['AUX']"),
    ((("apu",), 3), None, "perfil 'arenaza': apu debe ser un objeto"),
    (
        (("apu", "celda_titulo"), "titulo"),
        None,
        "perfil 'arenaza': apu.celda_titulo no es una celda: 'titulo'",
    ),
    (
        (("apu", "rotulos", _PRIMER_ROTULO), 1),
        None,
        f"perfil 'arenaza': apu.rotulos.{_PRIMER_ROTULO} debe ser un objeto",
    ),
    (
        (("apu", "rotulos", _PRIMER_ROTULO, "variantes"), []),
        None,
        f"apu.rotulos.{_PRIMER_ROTULO}.variantes debe ser una lista no vacía de textos",
    ),
    (
        (("apu", "rotulos", _PRIMER_ROTULO, "columna"), "a1"),
        None,
        f"apu.rotulos.{_PRIMER_ROTULO}.columna debe ser una letra de columna (A, G, AB…), no 'a1'",
    ),
    (
        (("patron_codigo_insumo",), "("),
        None,
        "perfil 'arenaza': patron_codigo_insumo no compila: missing ), unterminated subpattern "
        "at position 0",
    ),
    (
        (("parametros", "fcas"), _BORRAR),
        None,
        "perfil 'arenaza': parametros: faltan ['fcas']",
    ),
    (
        (("portada", "rotulos", "cliente"), _BORRAR),
        None,
        "perfil 'arenaza': portada.rotulos: faltan ['cliente']",
    ),
    (
        (("presupuesto", "encabezado"), {}),
        None,
        "perfil 'arenaza': presupuesto.encabezado no puede estar vacío",
    ),
    (
        (("presupuesto", "filas_especiales", "iva"), []),
        None,
        "presupuesto.filas_especiales.iva debe ser una lista no vacía de textos",
    ),
    (
        (("programacion", _PRIMERA_PROG, "hoja"), "NO EXISTE"),
        None,
        f"programacion.{_PRIMERA_PROG}.hoja 'NO EXISTE' no está en hojas",
    ),
    (
        (("estilo", "paleta", _PRIMER_PAPEL), "ZZZZZZ"),
        None,
        f"estilo.paleta.{_PRIMER_PAPEL}: color hex de 6 cifras, no 'ZZZZZZ'",
    ),
    (
        (("estilo", "paleta", _PRIMER_PAPEL), 5),
        None,
        f"estilo.paleta.{_PRIMER_PAPEL}: color hex de 6 cifras, no 5",
    ),
    (
        (("estilo", "paleta", "Mal Papel"), "FFFFFF"),
        None,
        "estilo.paleta.Mal Papel: color hex de 6 cifras, no 'FFFFFF'",
    ),
    (
        (("estilo", "fuente"), ""),
        None,
        "perfil 'arenaza': estilo.fuente debe ser un texto no vacío",
    ),
    (
        (("gastos", "columna_gastado"), _BORRAR),
        None,
        "perfil 'arenaza': gastos: faltan ['columna_gastado']",
    ),
]


@pytest.mark.parametrize(("cambio", "crudo", "mensaje"), _CASOS_PERFIL)
def test_perfil_cada_fallo_dice_lo_mismo(cambio, crudo, mensaje):
    entrada = crudo if crudo is not None else _con(_A, cambio)
    with pytest.raises(PerfilInvalido) as exc:
        p._construir("arenaza", entrada)
    assert mensaje in str(exc.value)
    assert str(exc.value).startswith("perfil 'arenaza': ")


def test_perfil_valido_se_construye_con_sus_campos():
    perfil = p._construir("arenaza", copy.deepcopy(_A))
    assert perfil.nombre == "arenaza"
    assert set(perfil.hojas) == set(p._HOJAS)
    assert set(perfil.rotulos_apu) == set(p.Rotulo)
    assert tuple(perfil.filas_especiales) == p._ESPECIALES
    assert set(perfil.programacion) == set(p._PROGRAMACION)
    assert perfil.programacion[_PRIMERA_PROG][0] in perfil.hojas
    assert dict(perfil.paleta) == _A["estilo"]["paleta"]
    assert perfil.fuente == _A["estilo"]["fuente"]


def test_perfil_gana_el_primer_fallo_en_el_orden_de_la_validacion():
    # nombre, hojas, apu, patrón, parámetros, portada, presupuesto, programación, paleta.
    todo_roto = _con(
        _A,
        (("hojas", "AUX"), _BORRAR),
        (("patron_codigo_insumo",), "("),
        (("parametros", "fcas"), _BORRAR),
        (("estilo", "paleta", _PRIMER_PAPEL), "x"),
    )
    with pytest.raises(PerfilInvalido, match=re.escape("hojas: faltan ['AUX']")):
        p._construir("arenaza", todo_roto)
    todo_roto["hojas"]["AUX"] = "AUX"
    with pytest.raises(PerfilInvalido, match="patron_codigo_insumo no compila"):
        p._construir("arenaza", todo_roto)
    todo_roto["patron_codigo_insumo"] = "x"
    with pytest.raises(PerfilInvalido, match=re.escape("parametros: faltan ['fcas']")):
        p._construir("arenaza", todo_roto)
    todo_roto["parametros"]["fcas"] = "FCAS"
    with pytest.raises(PerfilInvalido, match="estilo.paleta"):
        p._construir("arenaza", todo_roto)


# --- perfil_apu_por_hoja._construir --------------------------------------------------------------

_B = _json("apu_por_hoja")

_CASOS_APU_POR_HOJA = [
    ((("nombre",), "otro"), "nombre 'otro' no coincide con el del archivo (apu_por_hoja.json)"),
    ((("tipo",), "x"), "tipo debe ser «apu_por_hoja»"),
    ((("tipo",), _BORRAR), "tipo debe ser «apu_por_hoja»"),
    ((("bloques", "equipos"), _BORRAR), "bloques: faltan ['equipos']"),
    ((("bloques", "equipos"), 4), "bloques.equipos debe ser un objeto"),
    (
        (("bloques", "equipos", "fin"), []),
        "bloques.equipos.fin debe ser una lista no vacía de textos",
    ),
    (
        (("bloques", "materiales", "columnas", "precio"), _BORRAR),
        "bloques.materiales.columnas: faltan ['precio']",
    ),
    (
        (("bloques", "materiales", "columnas", "bono"), ["Bono"]),
        "bloques.materiales.columnas: no se conocen ['bono']",
    ),
    (
        (("unidades",), {"m3": ""}),
        "unidades.m3: debe traducirse a una unidad no vacía",
    ),
    (
        (("unidades",), {"m3": 5}),
        "unidades.m3: debe traducirse a una unidad no vacía",
    ),
    (
        (("unidades",), {"  ": "m"}),
        "unidades.  : debe traducirse a una unidad no vacía",
    ),
    (
        (("patron_banda",), "x" * (pah.MAX_PATRON_BANDA + 1)),
        f"patron_banda: pasa de {pah.MAX_PATRON_BANDA} caracteres",
    ),
    ((("patron_banda",), ""), "patron_banda debe ser un texto no vacío"),
    (
        (("patron_banda",), "("),
        "patron_banda no compila: missing ), unterminated subpattern at position 0",
    ),
    (
        (("patron_banda",), "(?P<minimo>a+)+(?P<maximo>b)"),
        "patron_banda: una repetición dentro de otra sin un separador fijo detrás: con algunos "
        "textos tardaría sin fin; escríbalo de otro modo",
    ),
    (
        (("patron_banda",), "(?P<minimo>a)(?P=minimo)(?P<maximo>b)"),
        "patron_banda: una referencia hacia atrás: con algunos textos",
    ),
    (
        (("patron_banda",), "(?P<minimo>a)"),
        "patron_banda debe tener los grupos «minimo» y «maximo»",
    ),
    ((("presupuesto",), []), "presupuesto debe ser un objeto"),
    (
        (("presupuesto", "hojas"), ["A"]),
        "presupuesto: declare «hoja» o «hojas», no las dos",
    ),
    ((("lado_de_los_porcentajes",), "centro"), "lado_de_los_porcentajes debe ser «derecha»"),
    ((("lado_de_los_porcentajes",), 3), "lado_de_los_porcentajes debe ser «derecha»"),
    ((("prefijo_hoja",), _BORRAR), "prefijo_hoja debe ser un texto no vacío"),
    ((("cabecera", "unidad"), _BORRAR), "cabecera: faltan ['unidad']"),
    ((("porcentajes", "x"), ["x"]), "porcentajes: no se conocen ['x']"),
    ((("precio_unitario",), []), "precio_unitario debe ser una lista no vacía de textos"),
    (
        (("presupuesto", "encabezado", "codigo"), _BORRAR),
        "presupuesto.encabezado: faltan ['codigo']",
    ),
]


@pytest.mark.parametrize(("cambio", "mensaje"), _CASOS_APU_POR_HOJA)
def test_apu_por_hoja_cada_fallo_dice_lo_mismo(cambio, mensaje):
    with pytest.raises(PerfilInvalido) as exc:
        pah._construir("apu_por_hoja", _con(_B, cambio), "paquete")
    texto = str(exc.value)
    assert texto.startswith("perfil 'apu_por_hoja': ")
    assert mensaje in texto


def test_apu_por_hoja_raiz_no_objeto():
    with pytest.raises(PerfilInvalido, match="la raíz debe ser un objeto"):
        pah._construir("apu_por_hoja", [], "paquete")


def test_apu_por_hoja_valido_conserva_sus_campos():
    perfil = pah._construir("apu_por_hoja", copy.deepcopy(_B), "local")
    assert perfil.origen == "local"
    assert perfil.hoja_presupuesto == "PRESUPUESTO"
    assert perfil.hojas_presupuesto == ("PRESUPUESTO",)
    assert perfil.lado_de_los_porcentajes == "derecha"
    assert perfil.patron_banda == _B["patron_banda"]
    assert tuple(perfil.bloques) == pah.BLOQUES


def test_apu_por_hoja_sin_patron_ni_unidades_ni_lado_usa_los_valores_por_omision():
    crudo = _con(
        _B,
        (("patron_banda",), _BORRAR),
        (("unidades",), _BORRAR),
        (("lado_de_los_porcentajes",), _BORRAR),
    )
    perfil = pah._construir("apu_por_hoja", crudo, "paquete")
    assert perfil.patron_banda is None
    assert dict(perfil.unidades) == {}
    assert perfil.lado_de_los_porcentajes == "derecha"
    nulo = _con(_B, (("patron_banda",), None))
    assert pah._construir("apu_por_hoja", nulo, "paquete").patron_banda is None


def test_apu_por_hoja_unidades_se_recortan_y_el_patron_en_el_limite_pasa():
    patron = "(?P<minimo>a)(?P<maximo>b)"
    crudo = _con(_B, (("unidades",), {"m3": " m³ "}), (("patron_banda",), patron))
    perfil = pah._construir("apu_por_hoja", crudo, "paquete")
    assert dict(perfil.unidades) == {"m3": "m³"}
    justo = patron + "x" * (pah.MAX_PATRON_BANDA - len(patron))
    assert pah._construir("apu_por_hoja", _con(_B, (("patron_banda",), justo)), "p").patron_banda


def test_apu_por_hoja_gana_el_primer_fallo():
    roto = _con(
        _B,
        (("tipo",), "x"),
        (("bloques", "equipos"), _BORRAR),
        (("patron_banda",), "("),
        (("lado_de_los_porcentajes",), "centro"),
    )
    with pytest.raises(PerfilInvalido, match="tipo debe ser"):
        pah._construir("apu_por_hoja", roto, "paquete")
    roto["tipo"] = "apu_por_hoja"
    with pytest.raises(PerfilInvalido, match="bloques: faltan"):
        pah._construir("apu_por_hoja", roto, "paquete")
    roto["bloques"]["equipos"] = copy.deepcopy(_B["bloques"]["equipos"])
    with pytest.raises(PerfilInvalido, match="patron_banda no compila"):
        pah._construir("apu_por_hoja", roto, "paquete")
    roto["patron_banda"] = _B["patron_banda"]
    with pytest.raises(PerfilInvalido, match="lado_de_los_porcentajes"):
        pah._construir("apu_por_hoja", roto, "paquete")


# --- retroceso -----------------------------------------------------------------------------------

_T = r._TODOS


def _atomo(patron: str):
    return r._sre.parse(patron)[0]


_CONJUNTOS = [
    ("a", frozenset("aA")),
    ("[^a]", _T - {"a", "A"}),
    ("[^\\d]", _T - r._clase(r"\d")),
    (".", _T - {"\n"}),
    ("[a-c]", frozenset("abcABC")),
    ("[ab]", frozenset("abAB")),
    ("[\\d_]", r._clase(r"\d") | {"_"}),
    ("[\\D]", r._clase(r"\D")),
    (r"\d", r._clase(r"\d")),
    ("^", None),
    ("a?", None),
    ("(a)", None),
    ("a|b", frozenset("abAB")),
    ("a|bc", None),
    (r"[]", frozenset("")),
]


@pytest.mark.parametrize(("patron", "esperado"), _CONJUNTOS)
def test_conjunto_de_un_atomo(patron, esperado):
    op, av = _atomo(patron)
    assert r._conjunto(op, av) == esperado


def test_conjunto_literal_con_mayuscula_y_ranuras_fuera_del_latin():
    assert r._conjunto(r._sre.LITERAL, ord("ñ")) == frozenset("ñÑ")
    # El rango se corta en 0x24F: no revienta con rangos enormes.
    op, av = _atomo("[a-\\uffff]")
    assert "z" in r._conjunto(op, av)
    assert "ɐ" not in r._conjunto(op, av)


_PATRONES = [
    # (patrón, qué dice `retroceso_peligroso`)
    ("abc", None),
    ("(a)(?P=x)", None),  # no compila: ver abajo (error), aquí solo bien formados
    (r"(?:\.\d{3})*", None),
    (r"(?:\w+ )*", None),
    (r"(\d+)+", "una repetición dentro de otra sin un separador fijo detrás"),
    (r"(?:a?a)+", "una repetición dentro de otra sin un separador fijo detrás"),
    (r"(?:a?){28}", "una repetición dentro de otra sin un separador fijo detrás"),
    (r"(?:\d+\.?)+", "una repetición dentro de otra con más de una parte variable"),
    (r"(a|aa)+", "una alternativa dentro de una repetición"),
    (r"(?:(a)\1)+", "una referencia hacia atrás"),
    (r"(?:(?:a+)+b)+", "una repetición dentro de otra"),
    (r"(?:(?:ab)+c)+", "una repetición dentro de otra"),
    (r"(?:a(?:bc|d)e)+", "una alternativa dentro de una repetición"),
    (r"(?:a(?=(?:b+)+c))+", "una repetición dentro de otra sin un separador fijo detrás"),
    (r"(?:a(?=b))+", None),
    (r"(?:a(?!b))+", None),
    (r"(?:^a)+", None),
    (r"(?:\d{3})+", None),
    (r"(?:(?:\d{2}){3})+", None),
    (r"(?:(?:\d+){3})+", "una repetición dentro de otra"),
    (r"(?:\d+x)+", None),
    (r"(?:x\d+)+", None),
    (r"(?:\d+\d)+", "una repetición dentro de otra sin un separador fijo detrás"),
    (r"\d+", None),
    (r"a{2}", None),
    (r"(a+)+", "una repetición dentro de otra sin un separador fijo detrás"),
    (r"(?:a+)?b", None),
    (r".*de.*", None),
    (r".*de.*km", "2 partes variables abiertas"),
    (r"\d*\d*\d*\d*", "3 partes variables abiertas"),
    (r"\d+ km", None),
    (r"(?:ab|c)+", "una alternativa dentro de una repetición"),
    (r"(?:ab|c+)*", "una alternativa dentro de una repetición"),
    (r"(?=(a+)+)", "una repetición dentro de otra sin un separador fijo detrás"),
    (r"(?:a|(?:b+)+)", "una repetición dentro de otra sin un separador fijo detrás"),
    (r"(?>a+)+", "una repetición dentro de otra sin un separador fijo detrás"),
]


@pytest.mark.parametrize(("patron", "esperado"), [c for c in _PATRONES if c[0] != "(a)(?P=x)"])
def test_retroceso_peligroso_por_patron(patron, esperado):
    resultado = r.retroceso_peligroso(patron)
    if esperado is None:
        assert resultado is None
    else:
        assert resultado is not None
        assert resultado.startswith(esperado)


def test_retroceso_referencia_hacia_atras_y_error_de_compilacion():
    assert r.retroceso_peligroso(r"(?P<a>x)(?P=a)") == "una referencia hacia atrás"
    assert r.retroceso_peligroso(r"(a)(?(1)b|c)") == "una referencia hacia atrás"
    with pytest.raises(re.error):
        r.retroceso_peligroso("(")


def test_cuerpo_repetido_mensajes_exactos():
    def cuerpo(patron: str) -> str | None:
        _, (_, _, sub) = _atomo(patron)
        return r._cuerpo_repetido(sub)

    assert cuerpo(r"(?:ab)+") is None
    assert cuerpo(r"(?:\d+\.)+") is None
    assert cuerpo(r"(?:\d+)+") == "una repetición dentro de otra sin un separador fijo detrás"
    assert cuerpo(r"(?:\d+\d+)+") == ("una repetición dentro de otra con más de una parte variable")
    assert cuerpo(r"(?:(?:ab)+)+") == "una repetición dentro de otra"
    assert cuerpo(r"(?:ab|c)+") == "una alternativa dentro de una repetición"
    assert cuerpo(r"(?:(a)\1)+") == "una referencia hacia atrás"
    assert cuerpo(r"(?:(?=(?:a+)+b)c)+") == (
        "una repetición dentro de otra sin un separador fijo detrás"
    )
    # La mirada limpia no cuenta ni como variable ni como separador.
    assert cuerpo(r"(?:(?=a)\d+\.)+") is None
    # La referencia gana a una alternativa que viene después; la primera de las dos gana.
    assert cuerpo(r"(?:(a)\1(?:bc|d))+") == "una referencia hacia atrás"
    assert cuerpo(r"(?:(?:bc|d)(a)\1)+") == "una alternativa dentro de una repetición"
    # Repetición fija de un átomo y de un cuerpo fijo: permitidas; fija no cuenta como variable.
    assert cuerpo(r"(?:(?:\d{2}){3}\d+x)+") is None
    # El separador debe ser obligatorio y no compartir caracteres con la parte variable.
    assert cuerpo(r"(?:\d+\d?)+") == ("una repetición dentro de otra con más de una parte variable")
    assert cuerpo(r"(?:\d+x?)+") == ("una repetición dentro de otra con más de una parte variable")
    assert cuerpo(r"(?:\d+x+)+") == ("una repetición dentro de otra con más de una parte variable")
    assert cuerpo(r"(?:x+\d+)+") == ("una repetición dentro de otra con más de una parte variable")
    # La parte variable al final del cuerpo se cierra con el primero (el cuerpo es circular).
    assert cuerpo(r"(?:x\d+)+") is None
    assert cuerpo(r"(?:\d*)*") == "una repetición dentro de otra sin un separador fijo detrás"
    # Anclas no cuentan.
    assert cuerpo(r"(?:^\d+$)+") == "una repetición dentro de otra sin un separador fijo detrás"
