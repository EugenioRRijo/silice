"""AUD-E2, parte 2 (H07): un solo reloj consciente de zona, en `core/reloj.py`.

Oráculos a mano: Caracas es UTC−4 fijo, sin horario de verano; las 14:00 UTC son las 10:00 en
Caracas, y las 02:00 UTC del día 7 son las 22:00 del día 6. Una fecha sin zona (las guardadas antes
de AUD-E2, con el reloj del equipo) se lee como hora de Caracas.

Prueba (b) del expediente: ningún archivo de `core/` lee el reloj sin zona (`datetime.now()` sin
argumento, `datetime.utcnow()`, `datetime.today()` ni `datetime.now` pasado como reloj). Fuera del
núcleo, solo lo hacen todavía los archivos que no se tocan hasta `medicion-v1` (sellados o
congelados) y los que no pueden importar `core` (`produccion/`, RT-7; `operacion/`, por la matriz
de dependencias; un script autónomo); la lista no crece.
"""

from __future__ import annotations

import ast
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

from core import reloj

RAIZ = Path(__file__).resolve().parents[2]
CARACAS = timezone(timedelta(hours=-4))
#: Código de producción fuera del núcleo (sin `tests/`, `docs/` ni `frontend-desktop/`).
CAPAS = (
    "adapters",
    "api",
    "aplicacion",
    "asistente",
    "auditoria",
    "fusion",
    "instalador",
    "migraciones",
    "ml",
    "operacion",
    "paquete",
    "produccion",
    "scripts",
    "seguridad",
    "start.py",
)
#: Los que siguen con el reloj sin zona y por qué: los protegidos se cambian después de
#: `medicion-v1`; los demás no pueden importar `core`.
_SIN_ARISTA = "operacion -> core no está en DEPENDENCIAS_PERMITIDAS (test_arquitectura.py)"
PENDIENTES = {
    "aplicacion/hoja.py": "sellado (test_sellos_de_reglas) y congelado (experimento)",
    "api/rutas/libros.py": "sellado (test_sellos_de_reglas)",
    "asistente/registro.py": "congelado: todo asistente/*.py hasta medicion-v1",
    "operacion/eventos_perdidos.py": _SIN_ARISTA,
    "operacion/lanzador.py": _SIN_ARISTA,
    "operacion/primer_arranque.py": _SIN_ARISTA,
    "operacion/respaldo.py": _SIN_ARISTA,
    "produccion/inventario.py": "RT-7: produccion/ no importa core salvo core.contracts",
    "scripts/respaldo_local.py": "autónomo: corre sin el paquete del proyecto",
}


def _es_reloj(nodo: ast.AST, nombres: set[str]) -> bool:
    """`datetime.<nombre>` o `datetime.datetime.<nombre>`."""
    if not isinstance(nodo, ast.Attribute) or nodo.attr not in nombres:
        return False
    base = nodo.value
    return (isinstance(base, ast.Name) and base.id == "datetime") or (
        isinstance(base, ast.Attribute) and base.attr == "datetime"
    )


def _sin_zona(archivo: Path) -> list[int]:
    """Las líneas donde `archivo` lee el reloj sin zona."""
    arbol = ast.parse(archivo.read_text(encoding="utf-8"))
    con_zona = {
        id(nodo.func)
        for nodo in ast.walk(arbol)
        if isinstance(nodo, ast.Call)
        and _es_reloj(nodo.func, {"now"})
        and (nodo.args or nodo.keywords)
    }
    return sorted(
        nodo.lineno
        for nodo in ast.walk(arbol)
        if _es_reloj(nodo, {"now", "utcnow", "today"}) and id(nodo) not in con_zona
    )


def _lecturas_sin_zona(lugar: str) -> dict[str, list[int]]:
    """Por archivo de `lugar` (una carpeta o un archivo), las líneas que leen el reloj sin zona."""
    ruta = RAIZ / lugar
    hallados = {}
    for archivo in [ruta] if ruta.is_file() else sorted(ruta.rglob("*.py")):
        if lineas := _sin_zona(archivo):
            hallados[archivo.relative_to(RAIZ).as_posix()] = lineas
    return hallados


# --- el detector -------------------------------------------------------------------------------


def test_el_detector_ve_las_cuatro_formas_y_deja_pasar_la_que_trae_zona(tmp_path: Path) -> None:
    archivo = tmp_path / "relojes.py"
    archivo.write_text(
        "import datetime as dt\n"
        "from datetime import datetime\n"
        "a = datetime.now()\n"
        "b = datetime.utcnow()\n"
        "c = datetime.today()\n"
        "d = dict(reloj=datetime.now)\n"
        "e = datetime.now(ZONA)\n"
        "f = datetime.now(tz=ZONA)\n"
        "g = dt.datetime.now()\n",
        encoding="utf-8",
    )
    assert _sin_zona(archivo) == [3, 4, 5, 6, 9]


# --- (b) del expediente --------------------------------------------------------------------------


def test_ningun_archivo_del_nucleo_lee_el_reloj_sin_zona() -> None:
    assert _lecturas_sin_zona("core") == {}


def test_fuera_del_nucleo_solo_los_pendientes_leen_el_reloj_sin_zona() -> None:
    hallados = {ruta for capa in CAPAS for ruta in _lecturas_sin_zona(capa)}
    assert hallados == set(PENDIENTES)


# --- el reloj ------------------------------------------------------------------------------------


def test_ahora_trae_la_zona_de_caracas() -> None:
    antes = datetime.now(UTC)
    hora = reloj.ahora()
    despues = datetime.now(UTC)
    assert hora.utcoffset() == timedelta(hours=-4)
    assert antes <= hora <= despues


def test_una_fecha_sin_zona_se_lee_como_hora_de_caracas() -> None:
    assert reloj.en_caracas(datetime(2026, 12, 6, 10, 0)) == datetime(
        2026, 12, 6, 10, 0, tzinfo=CARACAS
    )


def test_una_fecha_con_otra_zona_se_pasa_a_caracas_sin_cambiar_el_instante() -> None:
    en_utc = datetime(2026, 12, 7, 2, 0, tzinfo=UTC)
    en_caracas = reloj.en_caracas(en_utc)
    assert en_caracas == en_utc
    assert (en_caracas.day, en_caracas.hour, en_caracas.utcoffset()) == (6, 22, timedelta(hours=-4))


def test_sin_zona_da_la_hora_de_caracas_como_se_guardaba_antes() -> None:
    assert reloj.sin_zona(datetime(2026, 12, 6, 14, 0, tzinfo=UTC)) == datetime(2026, 12, 6, 10, 0)
    assert reloj.sin_zona(datetime(2026, 12, 6, 10, 0)) == datetime(2026, 12, 6, 10, 0)


def test_ahora_sin_zona_es_la_hora_de_caracas_sin_la_zona() -> None:
    """Para las tablas y los textos que guardan la hora de Caracas sin zona (fuera del núcleo)."""
    antes = datetime.now(UTC).astimezone(CARACAS).replace(tzinfo=None)
    hora = reloj.ahora_sin_zona()
    despues = datetime.now(UTC).astimezone(CARACAS).replace(tzinfo=None)
    assert hora.tzinfo is None
    assert antes <= hora <= despues
