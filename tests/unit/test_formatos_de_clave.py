"""Una sola tabla de formatos de clave (lote 16, A2; auditoria ub-mode del 2026-12-09).

Antes habia tres listas que solo conocian `sk-ant-` y `-----BEGIN`: la clave de Google/Gemini
(`AIza` + 35) y la cabecera `x-goog-api-key` pasaban en claro a los registros. Las claves de esta
prueba son inventadas y se arman por partes para que ningun escaner de secretos las confunda con
una real.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from seguridad import formatos_de_clave

RAIZ = Path(__file__).resolve().parents[2]
GEMINI = "AIza" + "PRUEBA-inventada_" + "0" * 14 + "9876"
ANTHROPIC = "sk-ant-" + "api03-PRUEBA-inventada-1234"
#: Clave de Google con el prefijo `AQ.` (revision de seguridad de T6, H3), inventada y por partes.
GOOGLE_AQ = "AQ." + "Ab8PRUEBA-inventada_" + "x" * 30


@pytest.mark.parametrize(
    "texto",
    [
        f"usa {GEMINI} aqui",
        f"usa {ANTHROPIC}",
        f"clave={GOOGLE_AQ}",
        f"({GOOGLE_AQ})",
        "x-goog-api-key: valorSecreto-e123",
        "-----BEGIN PRIVATE KEY-----",
    ],
)
def test_reconoce_cada_formato(texto: str) -> None:
    assert formatos_de_clave.contiene(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "el ancho es 2,4 m",
        "AIzacorta",
        "sk-ant-",
        "",
        "Ver el anexo AQ. de la cotizacion",
        "AQ.corta",
        "XAQ." + "Ab8PRUEBA-inventada_" + "x" * 30,
    ],
)
def test_no_confunde_un_texto_comun(texto: str) -> None:
    assert not formatos_de_clave.contiene(texto)


def test_tapar_sustituye_solo_el_valor_de_la_cabecera() -> None:
    tapado = formatos_de_clave.tapar("x-goog-api-key: valorSecreto-e123 y mas", lambda _f, _v: "#")
    assert tapado == "x-goog-api-key: # y mas"


def test_una_clave_de_google_mas_larga_se_tapa_entera() -> None:
    """Revision del lote 16: con `{35}` justo, una cadena mas larga dejaba ver su cola en claro."""
    larga = "AIza" + "PRUEBAinventada" * 4  # 64 caracteres tras «AIza», inventados
    tapado = formatos_de_clave.tapar(f"clave {larga} fin", formatos_de_clave.enmascarar)
    assert tapado == f"clave AIza…{larga[-4:]} fin"


#: `asistente/privacidad.py` guardaba su propia lista hasta la revision de seguridad de T6 (H3, en
#: el carril de la capacidad A): desde entonces `contiene_secreto` delega en esta tabla.
_CONGELADOS: set[str] = set()
_PATRON_DE_FORMATO = re.compile(r"sk-ant-|AIza|AQ\.|goog-api-key|-----BEGIN")


def test_ningun_otro_modulo_de_produccion_compila_su_propio_formato_de_clave() -> None:
    propio = RAIZ / "seguridad" / "formatos_de_clave.py"
    paquetes = ("api", "aplicacion", "asistente", "operacion", "seguridad", "adapters", "ml")
    ajenos = sorted(
        ruta.relative_to(RAIZ).as_posix()
        for paquete in paquetes
        for ruta in (RAIZ / paquete).rglob("*.py")
        if ruta != propio
        and ruta.relative_to(RAIZ).as_posix() not in _CONGELADOS
        and any(
            _PATRON_DE_FORMATO.search(linea)
            for linea in ruta.read_text(encoding="utf-8").splitlines()
            if not linea.lstrip().startswith("#") and "`" not in linea
        )
    )
    assert ajenos == [], "formatos de clave fuera de seguridad/formatos_de_clave.py: " + str(ajenos)


# --- revisión de seguridad del peldaño 1 (2026-12-17): P2 y el cosmético de P8 ------------------


@pytest.mark.parametrize("antes", ["clave", "x9", "_", "key="])
def test_tapar_tapa_una_clave_aq_pegada_a_una_letra_o_cifra(antes: str) -> None:
    """P2: la detección exige un borde antes de `AQ.` (no confunde «XAQ.» en un texto), pero tapar
    no puede dejar en claro una clave pegada a otra palabra («claveAQ.…» en una traza)."""
    tapado = formatos_de_clave.tapar(f"{antes}{GOOGLE_AQ} fin", lambda _f, _v: "#")
    assert tapado == f"{antes}# fin"


def test_la_deteccion_de_aq_conserva_su_borde() -> None:
    assert not formatos_de_clave.contiene("XAQ." + "Ab8PRUEBA-inventada_" + "x" * 30)
    assert not formatos_de_clave.es_clave_de_google("X" + GOOGLE_AQ)
    assert formatos_de_clave.es_clave_de_google(GOOGLE_AQ)


def test_tapar_no_vuelve_a_tapar_lo_ya_tapado() -> None:
    """P8: la cabecera con una clave de Google adentro se tapa una sola vez («[tapada] tapada]»
    salía porque el patrón de la cabecera volvía a pasar sobre lo ya sustituido)."""
    texto = f"x-goog-api-key: {GEMINI} y {GOOGLE_AQ}"
    tapado = formatos_de_clave.tapar(texto, lambda _f, _v: "[clave tapada]")
    assert tapado == "x-goog-api-key: [clave tapada] y [clave tapada]"


def test_enmascarar_la_cabecera_con_una_clave_de_google_deja_su_formato() -> None:
    tapado = formatos_de_clave.tapar(f"x-goog-api-key: {GEMINI}", formatos_de_clave.enmascarar)
    assert tapado == "x-goog-api-key: AIza…9876"
