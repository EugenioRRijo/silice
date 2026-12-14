"""T7 de la capacidad B: las rutas de «Revisar el sentido» (especificación §3.8; RF-236 a RF-241).

Contrato (todas con `ACCESO_LIBROS`, la misma puerta de `/v1/libros`; `Cache-Control: no-store`):

- `GET /v1/libros/sentido/disponible` → `{disponible, motivo, envia_fuera_del_equipo,
  permiso_empresa}`. Sin inyección la instalación no tiene revisora (T10 la une a la fábrica).
- `POST /v1/libros/sentido/vista-previa` (multipart `libro`) → `{destino, texto, partidas,
  costo_estimado}`: exactamente lo que se enviaría; el proveedor no recibe nada.
- `POST /v1/libros/sentido` (multipart `libro`) → 201 la revisión; 409 sin disponibilidad; 422 por
  el tope de partidas, una clave en el libro o la cota de costo; 503 `tope_mensual`.
- `POST /v1/libros/sentido/{sesion}/avisos/{id}/decision` `{estado}` → `{id, estado}`; 404, 409 (ya
  decidido, con el `decidir_con_conteo` de A), 422 (`editada` no se ofrece en B).

El proveedor es SIEMPRE el guionado, inyectado en `revisora_de_la_instalacion`: no se llama a
ninguna API. Los libros son los construidos de `tests/fixtures/libros_empresa.py` (ficticios).
"""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from adapters.hoja_empresa.lector import leer_libro
from api.main import app
from api.rutas import libros_sentido as rutas
from asistente.configuracion import ConfiguracionIA
from asistente.cotizaciones.envio import NombresConocidos
from asistente.fabrica import APAGADO
from asistente.proveedores.base import (
    ErrorDeProveedor,
    FinTurno,
    LlamadaHerramienta,
    Mensaje,
    Tarifa,
    Turno,
    Uso,
    fichas_de_entrada_cota,
)
from asistente.proveedores.guionado import ElementoDeGuion, ProveedorGuionado
from asistente.registro import ia_propuestas, ia_sesiones
from asistente.sentido.revisor import (
    HERRAMIENTAS,
    INSTRUCCIONES,
    TopesDeRevision,
    mensaje_de_la_vista,
)
from asistente.sentido.servicio import NO_CONECTADA, Revisora
from asistente.sentido.vista import vista_saneada
from operacion import config
from operacion.base_datos import Destino, preparar_base
from operacion.instalacion import sesion_de_instalacion
from tests.fixtures.claves_api import ANFITRION, CABECERA, IP_LOCAL, crear_clave_de_prueba
from tests.fixtures.libros_empresa import Siembra, construir_libro

RUTA = "/v1/libros/sentido"
TARIFA = Tarifa(Decimal(1), Decimal(5))
LOCAL = ConfiguracionIA(activo=True)
CON_PERMISO = ConfiguracionIA(
    activo=True,
    sentido_en_la_nube=True,
    sentido_permiso_fecha="2026-12-14",
    sentido_permiso_carta="Carta ficticia 001",
)


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    plantilla = tmp_path_factory.mktemp("plantilla_sentido") / "instalacion.db"
    preparar_base(plantilla, Destino.INSTALACION)
    return plantilla


@pytest.fixture(autouse=True)
def _instalacion(_plantilla: Path) -> Iterator[None]:
    destino = config.ruta_instalacion()
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(_plantilla, destino)
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def http() -> TestClient:
    return TestClient(
        app,
        base_url=ANFITRION,
        client=IP_LOCAL,
        raise_server_exceptions=False,
        headers={CABECERA: crear_clave_de_prueba()},
    )


@pytest.fixture(scope="module")
def libro() -> bytes:
    return construir_libro().datos


def _con(
    guion: list[ElementoDeGuion],
    *,
    configuracion: ConfiguracionIA = LOCAL,
    nube: bool = False,
    tarifa: Tarifa = TARIFA,
    topes: TopesDeRevision | None = None,
) -> ProveedorGuionado:
    proveedor = ProveedorGuionado(guion, envia_fuera_del_equipo=nube)
    revisora = Revisora(proveedor, tarifa, configuracion, topes or TopesDeRevision())
    app.dependency_overrides[rutas.revisora_de_la_instalacion] = lambda: revisora
    return proveedor


def _turno(*llamadas: tuple[str, dict]) -> Turno:
    return Turno(
        "",
        tuple(LlamadaHerramienta(f"c{i}", n, a) for i, (n, a) in enumerate(llamadas, start=1)),
        FinTurno.HERRAMIENTAS,
        Uso(entrada=1_000, salida=200),
        "guion-1",
    )


def _vista(datos: bytes):
    return vista_saneada(leer_libro(datos, "libro.xlsx"), NombresConocidos())


def _aviso_s1(datos: bytes) -> dict:
    primera = _vista(datos)[0]
    return {
        "fila": primera.fila,
        "tipo": "componente_faltante",
        "evidencia": "le falta un insumo",
        "celdas": [primera.celdas["descripcion"]],
    }


TERMINAR = ("terminar_revision", {})


def _subir(http: TestClient, ruta: str, datos: bytes):
    return http.post(ruta, files={"libro": ("libro.xlsx", datos)})


# --- disponible ---------------------------------------------------------------------------------


def test_sin_revisora_no_esta_disponible_y_lo_dice_en_lenguaje_llano(http) -> None:
    r = http.get(f"{RUTA}/disponible")
    assert r.status_code == 200, r.text
    assert r.json() == {
        "disponible": False,
        "motivo": NO_CONECTADA,
        "envia_fuera_del_equipo": None,
        "permiso_empresa": False,
    }
    assert r.headers["cache-control"] == "no-store"
    for palabra in ("IA", "modelo"):
        assert palabra not in NO_CONECTADA.split()


@pytest.mark.parametrize(
    ("configuracion", "nube", "esperado"),
    [
        (LOCAL, False, {"disponible": True, "motivo": ""}),
        (ConfiguracionIA(), False, {"disponible": False, "motivo": APAGADO}),
        (CON_PERMISO, True, {"disponible": False}),
    ],
    ids=["local", "apagado", "nube-con-d2-no"],
)
def test_disponible_dice_quien_revisa_o_por_que_no(http, configuracion, nube, esperado) -> None:
    _con([], configuracion=configuracion, nube=nube)
    datos = http.get(f"{RUTA}/disponible").json()
    assert {k: datos[k] for k in esperado} == esperado
    assert datos["permiso_empresa"] is configuracion.sentido_en_la_nube
    if not datos["disponible"]:
        assert "modelo" not in datos["motivo"] and "IA" not in datos["motivo"].split()


def test_con_el_tope_mensual_alcanzado_no_esta_disponible(http, monkeypatch) -> None:
    _con([])
    monkeypatch.setattr(rutas, "_gastado", lambda: Decimal(5))
    datos = http.get(f"{RUTA}/disponible").json()
    assert datos["disponible"] is False and datos["motivo"]


# --- la vista previa ------------------------------------------------------------------------------


def test_la_vista_previa_es_exactamente_lo_que_se_enviaria_y_no_envia_nada(http, libro) -> None:
    proveedor = _con([])
    r = _subir(http, f"{RUTA}/vista-previa", libro)
    assert r.status_code == 200, r.text
    datos = r.json()
    vista = _vista(libro)
    texto = mensaje_de_la_vista(vista)
    assert datos["texto"] == texto
    assert datos["partidas"] == len(vista)
    assert datos["destino"] == "este equipo"
    cota = TARIFA.cota(
        fichas_de_entrada_cota(INSTRUCCIONES, [Mensaje("usuario", texto=texto)], HERRAMIENTAS),
        TopesDeRevision().salida,
    )
    assert Decimal(datos["costo_estimado"]) == cota
    siembra = Siembra()
    for dato in (siembra.cliente, siembra.obra, siembra.contratista):
        assert dato not in datos["texto"]
    assert proveedor.recibidos == []


# --- la revisión ----------------------------------------------------------------------------------


def test_una_revision_devuelve_sus_avisos_con_la_celda_citada_y_deja_la_marca(http, libro) -> None:
    aviso = _aviso_s1(libro)
    _con([_turno(("avisar_sentido", aviso), TERMINAR)])
    r = _subir(http, RUTA, libro)
    assert r.status_code == 201, r.text
    datos = r.json()
    primera = _vista(libro)[0]
    assert datos["motivo_fin"] == "terminar"
    assert datos["revisor"] == "guionado/guion-1"
    assert (datos["rechazados"], datos["repetidos"], datos["descartados"]) == (0, 0, 0)
    assert datos["avisos"] == [
        {
            "id": "P1",
            "codigo": "S1",
            "tipo": "componente_faltante",
            "tipo_texto": "Componente faltante",
            "fila": primera.fila,
            "evidencia": "le falta un insumo",
            "celdas": [{"ref": primera.celdas["descripcion"], "contenido": primera.descripcion}],
            "estado": "pendiente",
        }
    ]
    with sesion_de_instalacion() as s:
        sesion = s.execute(select(ia_sesiones)).one()
    assert (sesion.id, sesion.capacidad) == (datos["sesion"], "sentido")


def test_un_error_del_proveedor_devuelve_lo_que_alcanzo_a_llegar(http, libro) -> None:
    _con([ErrorDeProveedor("sin_conexion", "sin red")])
    r = _subir(http, RUTA, libro)
    assert r.status_code == 201, r.text
    assert (r.json()["motivo_fin"], r.json()["avisos"]) == ("error_de_proveedor", [])


def test_sin_disponibilidad_es_409_y_no_envia_nada(http, libro) -> None:
    proveedor = _con([_turno(TERMINAR)], configuracion=CON_PERMISO, nube=True)
    r = _subir(http, RUTA, libro)
    assert r.status_code == 409, r.text
    assert proveedor.recibidos == []
    app.dependency_overrides.clear()  # sin inyección: la de fábrica, sin revisora
    assert _subir(http, RUTA, libro).status_code == 409


def test_con_mas_partidas_que_el_tope_es_422_con_el_numero(http, libro) -> None:
    proveedor = _con([], topes=TopesDeRevision(partidas=2))
    r = _subir(http, RUTA, libro)
    assert r.status_code == 422, r.text
    assert str(len(_vista(libro))) in r.json()["detalle"]
    assert proveedor.recibidos == []


def test_si_la_cota_pasa_el_tope_es_422_y_no_se_envia(http, libro) -> None:
    proveedor = _con([], tarifa=Tarifa(Decimal(10_000), Decimal(10_000)))
    r = _subir(http, RUTA, libro)
    assert r.status_code == 422, r.text
    assert "costo" in r.json()["detalle"]
    assert proveedor.recibidos == []


def test_con_el_tope_mensual_es_503_tope_mensual(http, libro, monkeypatch) -> None:
    proveedor = _con([])
    monkeypatch.setattr(rutas, "_gastado", lambda: Decimal(5))
    r = _subir(http, RUTA, libro)
    assert r.status_code == 503, r.text
    assert r.json()["categoria"] == "tope_mensual"
    assert proveedor.recibidos == []


def test_lo_que_no_es_xlsx_es_415(http) -> None:
    _con([])
    r = http.post(RUTA, files={"libro": ("libro.txt", b"hola")})
    assert r.status_code == 415, r.text


# --- la decisión ----------------------------------------------------------------------------------


def _revisado(http, libro) -> dict:
    _con([_turno(("avisar_sentido", _aviso_s1(libro)), TERMINAR)])
    r = _subir(http, RUTA, libro)
    assert r.status_code == 201, r.text
    return r.json()


def test_decidir_un_aviso_deja_quien_y_cuando_y_la_segunda_vez_es_409(http, libro) -> None:
    datos = _revisado(http, libro)
    decision = f"{RUTA}/{datos['sesion']}/avisos/P1/decision"
    r = http.post(decision, json={"estado": "aceptada"})
    assert r.status_code == 200, r.text
    assert r.json() == {"id": "P1", "estado": "aceptada"}
    segunda = http.post(decision, json={"estado": "rechazada"})
    assert segunda.status_code == 409, segunda.text
    with sesion_de_instalacion() as s:
        fila = s.execute(select(ia_propuestas)).one()
    assert fila.estado == "aceptada"
    assert fila.decidida_por and fila.decidida_en is not None


def test_editada_no_se_ofrece_y_un_aviso_que_no_existe_es_404(http, libro) -> None:
    datos = _revisado(http, libro)
    base = f"{RUTA}/{datos['sesion']}/avisos"
    assert http.post(f"{base}/P1/decision", json={"estado": "editada"}).status_code == 422
    assert http.post(f"{base}/P9/decision", json={"estado": "aceptada"}).status_code == 404
    otra = f"{RUTA}/{datos['sesion'] + 1}/avisos/P1/decision"
    assert http.post(otra, json={"estado": "aceptada"}).status_code == 404


# --- la revisión no toca el dictamen (RF-238) -----------------------------------------------------


def _auditoria(http: TestClient, datos: bytes) -> dict:
    r = http.post(
        "/v1/libros/auditoria",
        files={"libro": ("libro.xlsx", datos)},
        data={"fecha_devolucion": "2026-10-13"},
    )
    assert r.status_code == 200, r.text
    auditoria = r.json()
    return {k: auditoria[k] for k in ("cumple", "por_severidad", "hallazgos", "causas",
                                       "no_aplicables")}  # fmt: skip


def test_la_auditoria_es_la_misma_antes_y_despues_de_revisar_el_sentido(http, libro) -> None:
    antes = _auditoria(http, libro)
    _revisado(http, libro)
    assert _auditoria(http, libro) == antes
