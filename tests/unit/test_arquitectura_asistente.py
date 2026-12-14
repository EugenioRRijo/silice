"""Reglas de arquitectura de S4 en su propio archivo (S4 §5.2, maestro §3.1 RV-22; plan 0.9.0).

Capas: `aplicacion.hoja` queda DEBAJO de `asistente`. De `aplicacion`, `asistente` solo importa
`aplicacion.hoja`, `aplicacion.errores` y `aplicacion.cifras` (la regla de las cifras tecleadas, una
hoja sin dependencias, para el tope de costo); de `ui`, nada (retiro de Streamlit, F7: la hoja del
auditor paso de `ui.hoja` a `aplicacion.hoja`).
`anthropic` solo en `claude.py`; el cliente de Ollama solo en `ollama_local.py`; `keyring` solo en
`clave.py`; `streamlit` en ningun modulo del paquete.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tests.fixtures.arquitectura import RAIZ, archivos, importaciones, ruta

ASISTENTE = archivos("asistente")
PAQUETES_DE_TERCEROS = {
    "anthropic": {"asistente/proveedores/claude.py"},
    "ollama": {"asistente/proveedores/ollama_local.py"},
    "keyring": {"asistente/clave.py"},
}
#: Lo unico de `aplicacion` que puede importar `asistente` el propio paquete (ver mas abajo).
#: `aplicacion.cifras` (regla de las cifras tecleadas, 2026-10-25) es una hoja sin dependencias: el
#: tope de costo del asistente se lee con ella (`asistente.administracion._tope`).
DE_APLICACION_PERMITIDO = {
    "aplicacion",
    "aplicacion.hoja",
    "aplicacion.errores",
    "aplicacion.cifras",
}
#: En `aplicacion/` solo `entrega` (lo movio de `ui/entrega.py` la ola 4 de la sesion 2b), para
#: el anexo `ia.json` (ruling RP9-6 del plan 0.9.0, RP9-3), y `cotizaciones`, para decidir una
#: propuesta de la lectura de cotizaciones con `decidir_con_conteo` (capacidad A, §3.8 y T8;
#: ruling junto a RP9-3 en `docs/arquitectura.md`). Los dos, solo `asistente.registro`.
IMPORTAN_ASISTENTE_APLICACION = {"aplicacion/entrega.py", "aplicacion/cotizaciones.py"}
#: Lo unico de `asistente` que pueden importar esos archivos.
DE_ASISTENTE_PERMITIDO_EN_APLICACION = {"asistente", "asistente.registro"}


def _raiz(nombre: str) -> str:
    return nombre.split(".")[0]


def test_la_guardia_ve_el_paquete_y_sus_modulos():
    assert RAIZ / "asistente" / "__init__.py" in ASISTENTE
    assert RAIZ / "asistente" / "herramientas.py" in ASISTENTE


@pytest.mark.parametrize("archivo", ASISTENTE, ids=ruta)
def test_asistente_no_importa_streamlit_ni_las_capas_de_arriba(archivo):
    nombres = importaciones(archivo)
    assert not {n for n in nombres if _raiz(n) in {"streamlit", "api", "scripts"}}, ruta(archivo)
    assert not {n for n in nombres if _raiz(n) == "ui"}, ruta(archivo)


@pytest.mark.parametrize("archivo", ASISTENTE, ids=ruta)
def test_de_aplicacion_asistente_solo_importa_la_hoja_los_errores_y_las_cifras(archivo):
    # `aplicacion.hoja` queda debajo de `asistente`; nada mas de `aplicacion` (ni entrega, ni caso)
    de_aplicacion = {n for n in importaciones(archivo) if _raiz(n) == "aplicacion"}
    assert all(
        n in DE_APLICACION_PERMITIDO or n.startswith(("aplicacion.hoja.", "aplicacion.cifras."))
        for n in de_aplicacion
    ), (ruta(archivo), sorted(de_aplicacion))


@pytest.mark.parametrize("archivo", ASISTENTE, ids=ruta)
def test_asistente_solo_importa_seguridad_secretos_de_seguridad(archivo):
    de_seguridad = {n for n in importaciones(archivo) if _raiz(n) == "seguridad"}
    # `formatos_de_clave` es la tabla unica de formatos de clave (lote 16, A2): una hoja pura,
    # sin estado ni E/S, que comparten el asistente y el registro de operacion.
    permitidos = {"seguridad", "seguridad.secretos", "seguridad.formatos_de_clave"}
    assert de_seguridad <= permitidos, (ruta(archivo), de_seguridad)


@pytest.mark.parametrize("archivo", ASISTENTE, ids=ruta)
def test_cada_tercero_de_ia_solo_vive_en_su_adaptador(archivo):
    nombres = {_raiz(n) for n in importaciones(archivo)}
    for tercero, permitidos in PAQUETES_DE_TERCEROS.items():
        if tercero in nombres:
            assert ruta(archivo) in permitidos, f"{ruta(archivo)} importa {tercero}"


def test_la_hoja_y_los_adaptadores_no_importan_asistente():
    for archivo in [*archivos("adapters"), *archivos("core"), *archivos("ml")]:
        assert "asistente" not in {_raiz(n) for n in importaciones(archivo)}, ruta(archivo)
    for archivo in archivos("aplicacion/hoja"):  # el paquete de la Hoja (AUD-E5)
        assert "asistente" not in {_raiz(n) for n in importaciones(archivo)}, ruta(archivo)


def _de_asistente_fuera_del_registro(archivo: Path) -> set[str]:
    """Lo que `archivo` importa de `asistente` fuera de `asistente.registro` (y sus nombres)."""
    return {
        n
        for n in importaciones(archivo)
        if _raiz(n) == "asistente"
        and n not in DE_ASISTENTE_PERMITIDO_EN_APLICACION
        and not n.startswith("asistente.registro.")
    }


def test_aplicacion_solo_importa_el_registro_del_asistente_desde_entrega_y_cotizaciones():
    """La guardia ve los archivos (no recorre una lista vacia), nadie mas de `aplicacion/` importa
    `asistente` (F5: se retiro el puente `ui/entrega.py`) y los dos solo importan el registro."""
    vistos = {ruta(a): a for a in archivos("aplicacion")}
    assert IMPORTAN_ASISTENTE_APLICACION <= vistos.keys()
    importadores = {
        nombre
        for nombre, archivo in vistos.items()
        if "asistente" in {_raiz(n) for n in importaciones(archivo)}
    }
    assert importadores == IMPORTAN_ASISTENTE_APLICACION, importadores
    for nombre in sorted(IMPORTAN_ASISTENTE_APLICACION):
        assert _de_asistente_fuera_del_registro(vistos[nombre]) == set(), nombre


@pytest.mark.parametrize(
    ("importacion", "prohibido"),
    [
        ("from asistente.propuestas import EstadoPropuesta", "asistente.propuestas"),
        ("from asistente import propuestas", "asistente.propuestas"),
        ("import asistente.orquestador", "asistente.orquestador"),
    ],
)
def test_la_guardia_rechaza_que_aplicacion_importe_otra_cosa_del_asistente(
    tmp_path, importacion, prohibido
):
    """La prueba en rojo de T8 (§3.8): `aplicacion/cotizaciones.py` importando
    `asistente.propuestas` (que importa la Hoja) tiene que fallar; el registro pasa."""
    archivo = tmp_path / "cotizaciones.py"
    archivo.write_text(
        f"from asistente import registro as registro_ia\n{importacion}\n", encoding="utf-8"
    )
    assert prohibido in _de_asistente_fuera_del_registro(archivo)
    archivo.write_text(
        "from asistente import registro as registro_ia\n"
        "from asistente.registro import RegistroIA\n",
        encoding="utf-8",
    )
    assert _de_asistente_fuera_del_registro(archivo) == set()


# --- ningun adaptador de nube se declara local (T6, H1; capacidad A, T12) ------------------------

#: Los unicos adaptadores que pueden no enviar fuera del equipo: el doble de prueba y el modo local,
#: que lo decide por la IP resuelta del anfitrion (`ollama_local.py`, RS-8).
PUEDEN_SER_LOCALES = {"guionado.py", "ollama_local.py"}
ADAPTADORES_DE_NUBE = [
    a
    for a in archivos("asistente/proveedores")
    if a.name not in {"__init__.py", "base.py", "trabajos.py"} | PUEDEN_SER_LOCALES
]


def _clases_con_turno(archivo: Path) -> list[ast.ClassDef]:
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    return [
        nodo
        for nodo in ast.walk(arbol)
        if isinstance(nodo, ast.ClassDef)
        and any(isinstance(f, ast.FunctionDef) and f.name == "turno" for f in nodo.body)
    ]


def _se_declara_fuera_del_equipo(clase: ast.ClassDef) -> bool:
    """`envia_fuera_del_equipo = True` (o anotada) en el cuerpo de la clase: una constante, no una
    propiedad ni un argumento del constructor."""
    for nodo in clase.body:
        objetivo, valor = (
            (nodo.targets[0], nodo.value)
            if isinstance(nodo, ast.Assign) and len(nodo.targets) == 1
            else (nodo.target, nodo.value)
            if isinstance(nodo, ast.AnnAssign)
            else (None, None)
        )
        if isinstance(objetivo, ast.Name) and objetivo.id == "envia_fuera_del_equipo":
            return isinstance(valor, ast.Constant) and valor.value is True
    return False


def test_la_guardia_ve_los_adaptadores_de_nube():
    nombres = {a.name for a in ADAPTADORES_DE_NUBE}
    assert {"claude.py", "gemini.py"} <= nombres


@pytest.mark.parametrize("archivo", ADAPTADORES_DE_NUBE, ids=ruta)
def test_cada_adaptador_de_nube_declara_que_envia_fuera_del_equipo(archivo: Path):
    clases = _clases_con_turno(archivo)
    assert clases, f"{ruta(archivo)} no tiene un adaptador con `turno`"
    for clase in clases:
        assert _se_declara_fuera_del_equipo(clase), f"{ruta(archivo)}: {clase.name}"


@pytest.mark.parametrize(
    "cuerpo",
    [
        "    envia_fuera_del_equipo = False\n",
        "    @property\n    def envia_fuera_del_equipo(self):\n        return True\n",
        "    def __init__(self, nube):\n        self.envia_fuera_del_equipo = nube\n",
        "    pass\n",
    ],
)
def test_la_guardia_muerde_un_adaptador_de_nube_que_se_dice_local(tmp_path: Path, cuerpo: str):
    archivo = tmp_path / "otro.py"
    archivo.write_text(
        f"class Otro:\n{cuerpo}    def turno(self, sistema, mensajes, herramientas):\n"
        "        return None\n",
        encoding="utf-8",
    )
    (clase,) = _clases_con_turno(archivo)
    assert not _se_declara_fuera_del_equipo(clase)


def test_la_guardia_acepta_la_constante_anotada(tmp_path: Path):
    archivo = tmp_path / "otro.py"
    archivo.write_text(
        "class Otro:\n    envia_fuera_del_equipo: bool = True\n"
        "    def turno(self, sistema, mensajes, herramientas):\n        return None\n",
        encoding="utf-8",
    )
    (clase,) = _clases_con_turno(archivo)
    assert _se_declara_fuera_del_equipo(clase)
