"""Huecos de la ronda 3 en `api/rutas/libros.py`: RF-178 («nada se guarda» en `apu-por-hoja`) y
RF-208 (`POST /v1/libros/hojas` no lee celdas).

Sobre `api.main.app` real con la instalación de cuentas de `tests/fixtures/sesion_web.py` y libros
FICTICIOS. Los oráculos son observaciones hechas por otra vía que el código probado:

- Lo guardado se mira con `sqlite3` directo sobre la base de la instalación (todas las tablas; con
  la clave de API solo se descuentan su último uso y su evento «accion con clave de api», con la
  sesión de navegador nada) y con la lista del historial (`GET /v1/auditorias-libro`), y el árbol
  de la carpeta de datos con sus nombres y tamaños. La misma observación SÍ cambia cuando se audita
  un libro de la empresa (que guarda su resultado en el historial): sin ese contraste la guardia no
  probaría nada.
- Que una ruta no lee celdas se observa con un libro cuyas hojas tienen el XML dañado después de la
  dimensión: leer una celda lo rechaza; pedir solo los nombres de las hojas no.
"""

from __future__ import annotations

import io
import sqlite3
import zipfile
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app
from operacion import config
from tests.fixtures.claves_api import ANFITRION, CABECERA, IP_LOCAL, crear_clave_de_prueba
from tests.fixtures.libro_apu_por_hoja import (
    libro_apu,
    libro_presupuesto,
    libro_presupuesto_por_hojas,
)
from tests.fixtures.libros_empresa import libro_limpio
from tests.fixtures.sesion_web import (
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

RUTA_APU = "/v1/libros/apu-por-hoja"
RUTA_HOJAS = "/v1/libros/hojas"
HISTORIAL = "/v1/auditorias-libro"


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    return plantilla_con_cuentas(tmp_path_factory.mktemp("huecos_api_libros"))


@pytest.fixture(autouse=True)
def _instalacion(_plantilla: Path) -> Iterator[None]:
    copiar_instalacion(_plantilla)
    yield


@pytest.fixture
def api() -> TestClient:
    return TestClient(
        app,
        base_url=ANFITRION,
        client=IP_LOCAL,
        raise_server_exceptions=False,
        headers={CABECERA: crear_clave_de_prueba()},
    )


#: Lo único que la autenticación con clave de API escribe por su cuenta (`api/proteccion.py`): la
#: marca de último uso de la clave y un evento «accion con clave de api» por cada método que
#: escribe y responde con éxito. Todo lo demás de la instalación cuenta como «guardado».
TIPO_DE_EVENTO_DE_LA_CLAVE = "accion con clave de api"


def _volcado_de_la_instalacion(*, sin_lo_de_la_clave: bool = False) -> dict[str, list[tuple]]:
    """Todas las tablas de `instalacion.db`. Con `sin_lo_de_la_clave` se dejan fuera solo la columna
    `clave_api.ultimo_uso` y las filas de `evento_acceso` de tipo `TIPO_DE_EVENTO_DE_LA_CLAVE`; el
    resto de cada tabla (otros eventos, las sesiones, el historial...) se compara entero."""
    ruta = config.ruta_instalacion()
    with closing(sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)) as bd:
        volcado = {}
        for (tabla,) in bd.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
            columnas = [f[1] for f in bd.execute(f'PRAGMA table_info("{tabla}")')]
            filtro = ""
            parametros: tuple = ()
            if sin_lo_de_la_clave and tabla == "clave_api":
                columnas = [c for c in columnas if c != "ultimo_uso"]
            if sin_lo_de_la_clave and tabla == "evento_acceso":
                filtro = " WHERE tipo <> ?"
                parametros = (TIPO_DE_EVENTO_DE_LA_CLAVE,)
            lista = ", ".join(f'"{c}"' for c in columnas)
            filas = bd.execute(f'SELECT {lista} FROM "{tabla}"{filtro}', parametros).fetchall()
            volcado[tabla] = sorted(filas, key=repr)
        return volcado


def _arbol_de_datos() -> dict[str, int]:
    """Cada archivo de la carpeta de datos con su tamaño, salvo los de SQLite que cambian solos."""
    raiz = config.carpeta_datos()
    return {
        str(p.relative_to(raiz)): p.stat().st_size
        for p in sorted(raiz.rglob("*"))
        if p.is_file() and p.suffix not in {".db-wal", ".db-shm", ".db-journal"}
    }


# --- RF-178: «nada se guarda» en la ruta de APU por hoja ---------------------------------------


@dataclass(frozen=True)
class Acceso:
    """Cómo entra quien audita: la clave de API (un programa) o la sesión (la pantalla)."""

    cliente: TestClient
    cabeceras: dict[str, str]  # las de un método que escribe
    por_clave: bool


@pytest.fixture(params=["clave de api", "sesion de navegador"])
def acceso(request: pytest.FixtureRequest, api: TestClient) -> Acceso:
    if request.param == "clave de api":
        return Acceso(api, {}, por_clave=True)
    navegador, ficha = con_cuenta(app, "ana")  # entrar escribe la sesión: queda en el «antes»
    return Acceso(navegador, protegida(ficha), por_clave=False)


def _auditar_por_hoja(acceso: Acceso, **extra):
    return acceso.cliente.post(
        RUTA_APU,
        files={"libro": ("obra.xlsx", libro_apu()), **extra.pop("files", {})},
        headers=acceso.cabeceras,
        **extra,
    )


def test_apu_por_hoja_no_deja_nada_en_la_base_ni_en_la_carpeta_de_datos(acceso: Acceso) -> None:
    """Con la clave solo se descuentan el último uso de la clave y su evento; con la sesión de la
    pantalla no se descuenta NADA: ni el volcado, ni el historial, ni la carpeta cambian."""

    def _estado():
        return (
            _volcado_de_la_instalacion(sin_lo_de_la_clave=acceso.por_clave),
            acceso.cliente.get(HISTORIAL).json(),
            _arbol_de_datos(),
        )

    antes = _estado()
    sin_presupuesto = _auditar_por_hoja(acceso)
    con_presupuesto = _auditar_por_hoja(
        acceso, files={"presupuesto": ("presupuesto.xlsx", libro_presupuesto())}
    )
    por_frentes = _auditar_por_hoja(
        acceso,
        files={"presupuesto": ("frentes.xlsx", libro_presupuesto_por_hojas())},
        data={"hoja_presupuesto": ["FRENTE A", "FRENTE B"]},
    )
    assert [r.status_code for r in (sin_presupuesto, con_presupuesto, por_frentes)] == [200] * 3
    # Hubo informe (hallazgos del libro ficticio): la ruta trabajó, y aun así no guardó.
    assert con_presupuesto.json()["hallazgos"]
    assert _estado() == antes
    assert antes[1] == []  # el historial parte vacío: ninguna fila nueva


def test_contraste_la_clave_si_deja_su_evento_y_el_volcado_lo_ve_si_no_se_descuenta(
    api: TestClient,
) -> None:
    """La exclusión es estrecha: sin ella, la misma llamada con clave SÍ cambia el volcado (el
    evento «accion con clave de api»), y con ella no; así el `== antes` de arriba no es en vacío."""
    antes_completo = _volcado_de_la_instalacion()
    antes_descontado = _volcado_de_la_instalacion(sin_lo_de_la_clave=True)
    r = api.post(RUTA_APU, files={"libro": ("obra.xlsx", libro_apu())})
    assert r.status_code == 200, r.text
    nuevos = [
        f
        for f in _volcado_de_la_instalacion()["evento_acceso"]
        if f not in antes_completo["evento_acceso"]
    ]
    assert [f[5] for f in nuevos] == [TIPO_DE_EVENTO_DE_LA_CLAVE]  # columna `tipo`
    assert _volcado_de_la_instalacion() != antes_completo
    assert _volcado_de_la_instalacion(sin_lo_de_la_clave=True) == antes_descontado


def test_contraste_un_evento_de_otro_tipo_si_se_ve_aunque_se_descuente_lo_de_la_clave(
    api: TestClient,
) -> None:
    """Una clave falsa deja un evento «fallo»: no es de lo descontado, y el volcado lo detecta."""
    antes = _volcado_de_la_instalacion(sin_lo_de_la_clave=True)
    r = api.post(RUTA_APU, files={"libro": ("obra.xlsx", libro_apu())}, headers={CABECERA: "x.y"})
    assert r.status_code == 401
    assert _volcado_de_la_instalacion(sin_lo_de_la_clave=True) != antes


def test_contraste_un_archivo_nuevo_en_la_carpeta_de_datos_si_lo_ve_el_arbol() -> None:
    antes = _arbol_de_datos()
    (config.carpeta_datos() / "huella.bin").write_bytes(b"123")
    assert _arbol_de_datos() == {**antes, "huella.bin": 3}


def test_apu_por_hoja_que_se_rechaza_tampoco_guarda_nada(api: TestClient) -> None:
    antes = (_volcado_de_la_instalacion(sin_lo_de_la_clave=True), _arbol_de_datos())
    r = _auditar_por_hoja(
        Acceso(api, {}, por_clave=True),
        files={"presupuesto": ("frentes.xlsx", libro_presupuesto_por_hojas())},
        data={"hoja_presupuesto": ["NO EXISTE"]},
    )
    assert r.status_code == 422
    despues = (_volcado_de_la_instalacion(sin_lo_de_la_clave=True), _arbol_de_datos())
    assert despues == antes


def test_contraste_auditar_un_libro_de_la_empresa_si_deja_una_fila_en_el_historial(
    api: TestClient,
) -> None:
    """La observación de arriba ve una escritura cuando la hay: la auditoría del libro la hace."""
    antes = _volcado_de_la_instalacion(sin_lo_de_la_clave=True)
    r = api.post(
        "/v1/libros/auditoria",
        files={"libro": ("libro.xlsx", libro_limpio().datos)},
        data={"fecha_devolucion": "2026-10-13"},
    )
    assert r.status_code == 200, r.text
    assert len(api.get(HISTORIAL).json()) == 1
    assert _volcado_de_la_instalacion(sin_lo_de_la_clave=True) != antes


# --- RF-208: POST /v1/libros/hojas no lee celdas -------------------------------------------------


def _con_las_hojas_danadas(datos: bytes) -> bytes:
    """El mismo libro con cada hoja bien declarada (nombre y dimensión) y sus filas rotas."""
    entrada = zipfile.ZipFile(io.BytesIO(datos))
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for item in entrada.infolist():
            contenido = entrada.read(item.filename)
            if item.filename.startswith("xl/worksheets/sheet"):
                contenido = (
                    b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/'
                    b'main"><dimension ref="A1:G9"/><sheetData><row r="1"><c r="A1"><v>1</v></c>'
                    b"<<<"
                )
            z.writestr(item, contenido)
    return salida.getvalue()


def test_hojas_dice_los_nombres_sin_leer_ninguna_celda(api: TestClient) -> None:
    danado = _con_las_hojas_danadas(libro_presupuesto_por_hojas())
    r = api.post(RUTA_HOJAS, files={"libro": ("frentes.xlsx", danado)})
    assert (r.status_code, r.json()) == (200, {"hojas": ["FRENTE A", "FRENTE B"]})


def test_contraste_leer_las_celdas_de_ese_mismo_libro_si_se_rechaza(api: TestClient) -> None:
    danado = _con_las_hojas_danadas(libro_presupuesto_por_hojas())
    r = api.post(
        RUTA_APU,
        files={"libro": ("obra.xlsx", libro_apu()), "presupuesto": ("frentes.xlsx", danado)},
        data={"hoja_presupuesto": ["FRENTE A"]},
    )
    assert r.status_code == 422
    assert "dañada" in r.json()["detalle"]
