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
_ATRIBUTO = "envia_fuera_del_equipo"


def _define_turno(clase: ast.ClassDef) -> bool:
    return any(
        isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef) and f.name == "turno"
        for f in clase.body
    )


def _nombre_de_base(base: ast.expr) -> str:
    if isinstance(base, ast.Name):
        return base.id
    return base.attr if isinstance(base, ast.Attribute) else ""


def _clases_con_turno(archivo: Path) -> list[ast.ClassDef]:
    """Las clases que definen `turno` (tambien `async`) y las que lo heredan de una de ellas en
    el mismo archivo (revision de seguridad de T12, H6)."""
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    clases = [n for n in ast.walk(arbol) if isinstance(n, ast.ClassDef)]
    con_turno = {c.name for c in clases if _define_turno(c)}
    cambio = True
    while cambio:
        nuevas = {
            c.name
            for c in clases
            if c.name not in con_turno and any(_nombre_de_base(b) in con_turno for b in c.bases)
        }
        con_turno |= nuevas
        cambio = bool(nuevas)
    return [c for c in clases if c.name in con_turno]


def _objetivos(objetivo: ast.expr) -> list[ast.expr]:
    if isinstance(objetivo, ast.Tuple | ast.List):
        return [o for elemento in objetivo.elts for o in _objetivos(elemento)]
    return [objetivo]


def _se_declara_fuera_del_equipo(clase: ast.ClassDef) -> bool:
    """Cada declaracion de `envia_fuera_del_equipo` en el cuerpo de la clase es la constante
    `True` (una propiedad, un metodo o una tupla no lo son), y la clase que define `turno` la
    declara al menos una vez. Una subclase que no la declara hereda la de su base."""
    declaraciones = 0
    for nodo in clase.body:
        if isinstance(nodo, ast.FunctionDef | ast.AsyncFunctionDef) and nodo.name == _ATRIBUTO:
            return False
        if isinstance(nodo, ast.Assign):
            pares = [(o, nodo.value) for t in nodo.targets for o in _objetivos(t)]
            if any(isinstance(t, ast.Tuple | ast.List) for t in nodo.targets):
                pares = [(o, None) for o, _ in pares]  # una tupla no es una constante
        elif isinstance(nodo, ast.AnnAssign):
            pares = [(nodo.target, nodo.value)]
        else:
            continue
        for objetivo, valor in pares:
            if isinstance(objetivo, ast.Name) and objetivo.id == _ATRIBUTO:
                declaraciones += 1
                if not (isinstance(valor, ast.Constant) and valor.value is True):
                    return False
    return declaraciones > 0 or not _define_turno(clase)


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
    "fuente",
    [
        "class Otro:\n    envia_fuera_del_equipo = False\n    def turno(self, s, m, h): ...\n",
        "class Otro:\n    @property\n    def envia_fuera_del_equipo(self):\n        return True\n"
        "    def turno(self, s, m, h): ...\n",
        "class Otro:\n    def __init__(self, nube):\n        self.envia_fuera_del_equipo = nube\n"
        "    def turno(self, s, m, h): ...\n",
        "class Otro:\n    def turno(self, s, m, h): ...\n",
        # H6: una segunda declaracion que la contradice, una tupla, un `turno` asincrono y una
        # subclase que hereda `turno` y se declara local
        "class Otro:\n    envia_fuera_del_equipo = True\n    envia_fuera_del_equipo = False\n"
        "    def turno(self, s, m, h): ...\n",
        "class Otro:\n    envia_fuera_del_equipo, b = True, 1\n    def turno(self, s, m, h): ...\n",
        "class Otro:\n    envia_fuera_del_equipo = False\n"
        "    async def turno(self, s, m, h): ...\n",
        "class Base:\n    envia_fuera_del_equipo = True\n    def turno(self, s, m, h): ...\n"
        "class Otro(Base):\n    envia_fuera_del_equipo = False\n",
    ],
)
def test_la_guardia_muerde_un_adaptador_de_nube_que_se_dice_local(tmp_path: Path, fuente: str):
    archivo = tmp_path / "otro.py"
    archivo.write_text(fuente, encoding="utf-8")
    clases = _clases_con_turno(archivo)
    assert clases and not all(_se_declara_fuera_del_equipo(c) for c in clases)


@pytest.mark.parametrize(
    "fuente",
    [
        "class Otro:\n    envia_fuera_del_equipo: bool = True\n    def turno(self, s, m, h): ...\n",
        "class Base:\n    envia_fuera_del_equipo = True\n    def turno(self, s, m, h): ...\n"
        "class Otro(Base):\n    pass\n",
    ],
)
def test_la_guardia_acepta_la_constante_anotada_y_la_heredada(tmp_path: Path, fuente: str):
    archivo = tmp_path / "otro.py"
    archivo.write_text(fuente, encoding="utf-8")
    clases = _clases_con_turno(archivo)
    assert clases and all(_se_declara_fuera_del_equipo(c) for c in clases)


def _clases_de_proveedores_con_turno() -> list[type]:
    """En tiempo de ejecucion: las clases de `asistente.proveedores.*` con `turno`, salvo el doble
    de prueba, el modo local y el `Protocol` de `base.py` (H6)."""
    import importlib
    import inspect
    import pkgutil

    import asistente.proveedores as paquete

    clases = []
    for info in pkgutil.iter_modules(paquete.__path__):
        if info.name in {"base", "guionado", "ollama_local"}:
            continue
        modulo = importlib.import_module(f"{paquete.__name__}.{info.name}")
        clases += [
            c
            for _, c in inspect.getmembers(modulo, inspect.isclass)
            if c.__module__ == modulo.__name__ and callable(getattr(c, "turno", None))
        ]
    return clases


def test_en_tiempo_de_ejecucion_cada_proveedor_de_nube_envia_fuera_del_equipo():
    import inspect

    clases = _clases_de_proveedores_con_turno()
    assert {c.__name__ for c in clases} >= {"ProveedorClaude", "ProveedorGemini"}
    for clase in clases:
        assert inspect.getattr_static(clase, _ATRIBUTO, None) is True, clase.__qualname__


# --- el producto no toma el transporte ni el cliente de la corrida (T12, H2) ----------------------

_SOLO_MEDICION = frozenset({"TransporteHTTP", "ClienteUnoPorUno"})


def _usa_lo_de_la_medicion(archivo: Path) -> set[str]:
    """Los nombres de `_SOLO_MEDICION` que `archivo` importa o nombra (`gemini.TransporteHTTP`)."""
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    vistos: set[str] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom):
            vistos |= {a.name for a in nodo.names} & _SOLO_MEDICION
        elif isinstance(nodo, ast.Attribute) and nodo.attr in _SOLO_MEDICION:
            vistos.add(nodo.attr)
        elif isinstance(nodo, ast.Name) and nodo.id in _SOLO_MEDICION:
            vistos.add(nodo.id)
    return vistos


def _producto() -> list[Path]:
    servicios = [a for a in ASISTENTE if a.name.startswith("servicio")]
    return [*archivos("api"), *archivos("aplicacion"), *servicios]


def test_la_guardia_del_transporte_ve_la_api_la_aplicacion_y_los_servicios():
    vistos = {ruta(a) for a in _producto()}
    assert {"api/main.py", "aplicacion/cotizaciones.py", "asistente/cotizaciones/servicio.py"} <= (
        vistos
    )


@pytest.mark.parametrize("archivo", _producto(), ids=ruta)
def test_el_producto_no_toma_el_transporte_ni_el_cliente_de_la_corrida(archivo: Path):
    assert _usa_lo_de_la_medicion(archivo) == set(), ruta(archivo)


@pytest.mark.parametrize(
    "fuente",
    [
        "from asistente.proveedores.gemini import TransporteHTTP\n",
        "from asistente.proveedores.gemini import ClienteUnoPorUno as C\n",
        "from asistente.proveedores import gemini\nt = gemini.TransporteHTTP('x')\n",
    ],
)
def test_la_guardia_del_transporte_muerde(tmp_path: Path, fuente: str):
    archivo = tmp_path / "servicio_malo.py"
    archivo.write_text(fuente, encoding="utf-8")
    assert _usa_lo_de_la_medicion(archivo)
