"""`GET /v1/obras/todas`: las obras de todas las carpetas (rediseño del marco, T3; spec §8 ter).

Carpetas ficticias en temporal: la de la empresa (`silice.db`, la del proceso) con «Edificio
Central»; «Carpeta Norte» con «Galpón» y «Clínica»; «Carpeta Sur» con «Vialidad». Oráculos a mano:
el orden (empresa primero, luego carpetas por nombre y obras por nombre sin distinguir
mayúsculas) y el nombre que acepta `POST /v1/casos/actual` (`Carpeta Norte.db`).

Clave de API: como en las demás rutas de `obras` y en `GET /v1/casos`, la clave ve el caso del
proceso (no elige carpeta: `POST /v1/casos/actual` le da 409), así que lista solo la carpeta de la
empresa. Quien tiene `ABRIR_CARPETA` (arma, revisa y administrador; enmienda 2026-11-05, decisión
de Eugenio: quien revisa ve todas las carpetas) lista todas; sin él, solo la carpeta abierta en la
sesión: nunca una obra que al abrirla diera 403 (foco de revisión 1).

La demostración (`demostracion.db`, con «Obra inventada») nunca se mezcla con las carpetas de la
empresa (MAYOR 2 del árbitro final de F6): fuera de ella no se lista; con ella abierta, solo ella.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest
from starlette.requests import Request

from api import caso_web, dependencias
from api.main import app
from api.rutas import obras as rutas_obras
from operacion import config
from operacion.base_datos import preparar_base
from seguridad import sesiones
from seguridad.permisos import PERMISOS, Rol
from seguridad.sesiones import SesionActiva
from tests.fixtures.carpetas_trabajo import arbol
from tests.fixtures.claves_api import CABECERA, crear_clave_de_prueba
from tests.fixtures.sesion_web import (
    cliente,
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
)

NORTE, SUR, EMPRESA = "Carpeta Norte.db", "Carpeta Sur.db", "silice.db"
OBRAS = {
    EMPRESA: ["Edificio Central"],
    NORTE: ["Galpón", "Clínica"],
    SUR: ["Vialidad"],
}
TITULO_EMPRESA = "Carpeta de la empresa"
DEMO = "demostracion.db"  # solo en las pruebas de la demostración
OBRAS_DE_LA_DEMO = {DEMO: ["Obra inventada"]}


def _obra(carpeta: str | None, titulo: str, obra: str) -> dict:
    return {"carpeta": carpeta, "carpeta_titulo": titulo, "obra": obra}


EMPRESA_1 = _obra(None, TITULO_EMPRESA, "Edificio Central")
CLINICA = _obra(NORTE, "Carpeta Norte", "Clínica")
GALPON = _obra(NORTE, "Carpeta Norte", "Galpón")
VIALIDAD = _obra(SUR, "Carpeta Sur", "Vialidad")
INVENTADA = _obra(DEMO, "demostracion", "Obra inventada")


@pytest.fixture(scope="module")
def _plantillas(tmp_path_factory) -> dict[str, Path]:
    carpeta = tmp_path_factory.mktemp("plantillas_obras_todas")
    plantillas = {"instalacion": plantilla_con_cuentas(carpeta)}
    for nombre, obras in {**OBRAS, **OBRAS_DE_LA_DEMO}.items():
        ruta = carpeta / nombre
        preparar_base(ruta)
        with closing(sqlite3.connect(ruta)) as conexion:
            for n, obra in enumerate(obras, 1):
                conexion.execute(
                    "INSERT INTO proyecto (id, nombre, descripcion, dominio) VALUES (?, ?, '', '')",
                    (n, obra),
                )
            conexion.commit()
            conexion.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        plantillas[nombre] = ruta
    return plantillas


@pytest.fixture(autouse=True)
def _entorno(_plantillas: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.delenv(dependencias.VARIABLE_BASE, raising=False)
    copiar_instalacion(_plantillas["instalacion"])
    carpeta = config.carpeta_casos()
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre in OBRAS:
        (carpeta / nombre).write_bytes(_plantillas[nombre].read_bytes())
    caso_web.olvidar_todo()
    yield carpeta
    caso_web.olvidar_todo()
    dependencias.cerrar_motores()


def _abrir(ficha: str, nombre: str) -> None:
    """Deja la carpeta abierta en la ficha sin pasar por la ruta (que exige `ABRIR_CARPETA`)."""
    caso_web.fijar(sesiones.huella_de(ficha), config.carpeta_casos() / nombre)


def _filas(cuerpo: dict) -> list[dict]:
    return [{k: fila[k] for k in ("carpeta", "carpeta_titulo", "obra")} for fila in cuerpo["obras"]]


def test_lista_obras_de_todas_las_carpetas() -> None:
    navegador, _ = con_cuenta(app, "ana")  # arma: tiene ABRIR_CARPETA
    respuesta = navegador.get("/v1/obras/todas")
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert _filas(cuerpo) == [EMPRESA_1, CLINICA, GALPON, VIALIDAD]
    assert cuerpo["carpeta_actual"] is None  # la sesión trabaja en la carpeta de la empresa
    assert cuerpo["carpeta_actual_titulo"] == TITULO_EMPRESA
    assert set(cuerpo["obras"][0]) == {
        "carpeta",
        "carpeta_titulo",
        "obra_id",
        "obra",
        "version_codigo",
    }
    assert [f["obra_id"] for f in cuerpo["obras"]] == [1, 2, 1, 1]  # Clínica es la 2.ª de Norte
    assert all(f["version_codigo"] is None for f in cuerpo["obras"])  # ninguna tiene versión
    assert respuesta.headers["cache-control"] == "no-store"


def test_la_carpeta_actual_es_la_abierta_en_la_sesion() -> None:
    navegador, ficha = con_cuenta(app, "ana")
    _abrir(ficha, SUR)
    cuerpo = navegador.get("/v1/obras/todas").json()
    assert cuerpo["carpeta_actual"] == SUR
    # el título de la carpeta abierta lo da el servidor, aunque no tuviera obras que lo lleven
    assert cuerpo["carpeta_actual_titulo"] == "Carpeta Sur"


def test_quien_revisa_ve_las_obras_de_todas_las_carpetas() -> None:
    """Enmienda 2026-11-05: revisa tiene `ABRIR_CARPETA`; con Sur abierta ve también las demás."""
    navegador, ficha = con_cuenta(app, "rita")  # revisa: LEER y ABRIR_CARPETA
    _abrir(ficha, SUR)
    cuerpo = navegador.get("/v1/obras/todas").json()
    assert _filas(cuerpo) == [EMPRESA_1, CLINICA, GALPON, VIALIDAD]
    assert cuerpo["carpeta_actual"] == SUR


def test_quien_revisa_sin_carpeta_abierta_tambien_ve_todas() -> None:
    navegador, _ = con_cuenta(app, "rita")
    cuerpo = navegador.get("/v1/obras/todas").json()
    assert _filas(cuerpo) == [EMPRESA_1, CLINICA, GALPON, VIALIDAD]
    assert cuerpo["carpeta_actual"] is None


def _sin_abrir_carpeta_para_revisa(monkeypatch: pytest.MonkeyPatch) -> None:
    """Un rol sin `ABRIR_CARPETA` (hoy ninguno lo pierde): la regla sigue escrita y probada."""
    monkeypatch.setitem(PERMISOS, "abrir_carpeta", frozenset({Rol.ARMA, Rol.ADMINISTRADOR}))


def test_sin_abrir_carpeta_solo_la_carpeta_abierta(monkeypatch: pytest.MonkeyPatch) -> None:
    _sin_abrir_carpeta_para_revisa(monkeypatch)
    navegador, ficha = con_cuenta(app, "rita")
    _abrir(ficha, SUR)
    cuerpo = navegador.get("/v1/obras/todas").json()
    assert _filas(cuerpo) == [VIALIDAD]
    assert cuerpo["carpeta_actual"] == SUR


def test_sin_abrir_carpeta_y_sin_carpeta_abierta_solo_la_de_la_empresa(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _sin_abrir_carpeta_para_revisa(monkeypatch)
    navegador, _ = con_cuenta(app, "rita")
    assert _filas(navegador.get("/v1/obras/todas").json()) == [EMPRESA_1]


def _sesion_de(*roles: Rol) -> SesionActiva:
    return SesionActiva(
        huella_ficha="huella-de-prueba",
        usuario_id=1,
        login="rita",
        nombre="Rita",
        roles=frozenset(roles),
        debe_cambiar_clave=False,
        restablecida_por_admin=False,
    )


def test_carpetas_visibles_de_quien_revisa_son_todas() -> None:
    """`_carpetas_visibles` directa: sin cookie ni clave, la petición está en la de la empresa."""
    peticion = Request({"type": "http", "method": "GET", "path": "/", "headers": []})
    actual, carpetas = rutas_obras._carpetas_visibles(peticion, _sesion_de(Rol.REVISA))
    assert actual is None
    assert [nombre for nombre, _ in carpetas] == [None, NORTE, SUR]
    assert [ruta.name for _, ruta in carpetas] == [EMPRESA, NORTE, SUR]


def test_con_la_clave_solo_la_carpeta_del_proceso() -> None:
    respuesta = cliente(app).get("/v1/obras/todas", headers={CABECERA: crear_clave_de_prueba()})
    assert respuesta.status_code == 200, respuesta.text
    assert _filas(respuesta.json()) == [EMPRESA_1]


def test_el_administrador_no_tiene_leer() -> None:
    navegador, _ = con_cuenta(app, "admin")
    assert navegador.get("/v1/obras/todas").status_code == 403


@pytest.mark.parametrize(
    "contenido",
    [b"esto no es SQLite, es texto " * 40, b""],
    ids=["texto", "vacio"],
)
def test_carpeta_ilegible_se_omite(_entorno: Path, contenido: bytes) -> None:
    (_entorno / "Carpeta Rota.db").write_bytes(contenido)
    navegador, _ = con_cuenta(app, "ana")
    respuesta = navegador.get("/v1/obras/todas")
    assert respuesta.status_code == 200, respuesta.text
    assert _filas(respuesta.json()) == [EMPRESA_1, CLINICA, GALPON, VIALIDAD]


def test_no_escribe(_entorno: Path) -> None:
    antes = arbol(_entorno)
    fechas = {p.name: p.stat().st_mtime_ns for p in _entorno.glob("*.db")}
    navegador, _ = con_cuenta(app, "ana")
    assert navegador.get("/v1/obras/todas").status_code == 200
    assert arbol(_entorno) == antes  # ni -wal ni -shm nuevos, ni cambio de tamaño
    assert {p.name: p.stat().st_mtime_ns for p in _entorno.glob("*.db")} == fechas


def test_sin_sesion_401() -> None:
    respuesta = cliente(app).get("/v1/obras/todas")
    assert respuesta.status_code == 401
    assert "detalle" in respuesta.json()


def test_carpeta_mas_nueva_con_columna_extra_se_lista(_entorno: Path) -> None:
    """Una carpeta con una columna añadida abre sin error: se lista (abrirla dará el error de
    `preparar_base`, no esta ruta)."""
    with closing(sqlite3.connect(_entorno / SUR)) as conexion:
        conexion.execute("ALTER TABLE proyecto ADD COLUMN columna_futura TEXT")
        conexion.commit()
        conexion.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    navegador, _ = con_cuenta(app, "ana")
    assert _filas(navegador.get("/v1/obras/todas").json()) == [
        EMPRESA_1,
        CLINICA,
        GALPON,
        VIALIDAD,
    ]


def _con_la_demostracion(carpeta: Path, plantillas: dict[str, Path]) -> None:
    (carpeta / DEMO).write_bytes(plantillas[DEMO].read_bytes())


@pytest.mark.parametrize("login", ["ana", "rita"])
def test_fuera_de_la_demostracion_no_se_listan_sus_obras(
    _entorno: Path, _plantillas: dict[str, Path], login: str
) -> None:
    """Datos de demostración nunca mezclados con los reales: ni sin carpeta abierta ni con otra."""
    _con_la_demostracion(_entorno, _plantillas)
    navegador, ficha = con_cuenta(app, login)  # arma y revisa: ambos con ABRIR_CARPETA
    assert _filas(navegador.get("/v1/obras/todas").json()) == [EMPRESA_1, CLINICA, GALPON, VIALIDAD]
    _abrir(ficha, NORTE)
    assert _filas(navegador.get("/v1/obras/todas").json()) == [EMPRESA_1, CLINICA, GALPON, VIALIDAD]


@pytest.mark.parametrize("login", ["ana", "rita"])
def test_dentro_de_la_demostracion_solo_sus_obras(
    _entorno: Path, _plantillas: dict[str, Path], login: str
) -> None:
    _con_la_demostracion(_entorno, _plantillas)
    navegador, ficha = con_cuenta(app, login)
    _abrir(ficha, DEMO)
    cuerpo = navegador.get("/v1/obras/todas").json()
    assert _filas(cuerpo) == [INVENTADA]
    assert cuerpo["carpeta_actual"] == DEMO


def test_la_marca_de_la_demostracion_sigue_en_los_casos(
    _entorno: Path, _plantillas: dict[str, Path]
) -> None:
    """La interfaz dice «Está viendo datos inventados» por `es_demostracion` de `GET /v1/casos`."""
    _con_la_demostracion(_entorno, _plantillas)
    navegador, ficha = con_cuenta(app, "ana")
    assert navegador.get("/v1/casos").json()["es_demostracion"] is False
    _abrir(ficha, DEMO)
    assert navegador.get("/v1/casos").json()["es_demostracion"] is True


def test_la_carpeta_de_la_empresa_escrita_de_otra_forma_sigue_siendo_la_de_la_empresa(
    tmp_path, monkeypatch
) -> None:
    """La carpeta abierta se compara con la de la empresa resolviendo las dos rutas, como ya se
    compara al listar las demás: `datos/x/../empresa.db` es `datos/empresa.db` y no una carpeta
    ajena llamada «empresa»."""
    (tmp_path / "x").mkdir()
    empresa = tmp_path / "empresa.db"
    empresa.touch()
    rodeo = tmp_path / "x" / ".." / "empresa.db"
    monkeypatch.setattr(rutas_obras, "url_del_proceso", lambda: f"sqlite:///{empresa.as_posix()}")
    monkeypatch.setattr(
        rutas_obras, "url_sin_comprobar_membresia", lambda _r: f"sqlite:///{rodeo.as_posix()}"
    )

    actual, carpetas = rutas_obras._carpetas_visibles(None, None)  # la clave de API: sin cuenta

    assert actual is None
    assert carpetas == [(None, empresa)]
