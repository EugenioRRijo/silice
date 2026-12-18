"""T7 de la capacidad B: las rutas de «Revisar el sentido» (especificación §3.8; RF-236 a RF-241).

Contrato (todas con `ACCESO_LIBROS`, la misma puerta de `/v1/libros`; `Cache-Control: no-store`):

- `GET /v1/libros/sentido/disponible` → `{disponible, motivo, envia_fuera_del_equipo,
  permiso_empresa}`. Sin inyección, la revisora es la de la instalación (T10: la fábrica); con el
  asistente apagado de fábrica, no está disponible y lo dice.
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

import asyncio
import io
from collections.abc import Iterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import func, insert, select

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
from fusion.historial_modelo import AuditoriaLibro
from operacion.instalacion import sesion_de_instalacion
from seguridad.modelo import EmpresaPropia
from tests.fixtures.claves_api import ANFITRION, CABECERA, IP_LOCAL, crear_clave_de_prueba
from tests.fixtures.libros_empresa import APUS_LIMPIOS, Siembra, con, construir_libro
from tests.fixtures.sesion_web import (
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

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
    """`instalacion.db` con admin, ana (arma), rita (revisa) y tomas (arma)."""
    return plantilla_con_cuentas(tmp_path_factory.mktemp("plantilla_sentido"))


@pytest.fixture(autouse=True)
def _instalacion(_plantilla: Path) -> Iterator[None]:
    copiar_instalacion(_plantilla)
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


# --- disponible ----------------------------------------------------------------------------------


def test_sin_inyeccion_la_revisora_es_la_de_la_instalacion_y_apagada_no_esta_disponible(
    http,
) -> None:
    """T10: `revisora_de_la_instalacion` ya no dice «no conectada»: lee la instalación (aquí sin
    `ia_config.json`, el asistente apagado de fábrica) y no toca la clave."""
    r = http.get(f"{RUTA}/disponible")
    assert r.status_code == 200, r.text
    assert r.json() == {
        "disponible": False,
        "motivo": APAGADO,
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


# --- la vista previa -----------------------------------------------------------------------------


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
    # E1 (revisión de diseño de T10): el tope total de la revisión, el de la revisora
    assert Decimal(datos["tope_revision"]) == TopesDeRevision().costo
    siembra = Siembra()
    for dato in (siembra.cliente, siembra.obra, siembra.contratista):
        assert dato not in datos["texto"]
    assert proveedor.recibidos == []


# --- la revisión ---------------------------------------------------------------------------------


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
            "hoja": "PRESUPUESTO",
            "evidencia": "le falta un insumo",
            "celdas": [{"ref": primera.celdas["descripcion"], "contenido": primera.descripcion}],
            "estado": "pendiente",
        }
    ]
    with sesion_de_instalacion() as s:
        sesion = s.execute(select(ia_sesiones)).one()
    assert (sesion.id, sesion.capacidad) == (datos["sesion"], "sentido")


def test_la_vista_previa_dice_el_tope_por_revision_que_fijo_el_administrador(http, libro) -> None:
    _con([], topes=TopesDeRevision(costo=Decimal("1.25")))
    datos = _subir(http, f"{RUTA}/vista-previa", libro).json()
    assert datos["tope_revision"] == "1.25"


def test_la_hoja_del_aviso_es_la_de_su_fila_aunque_solo_cite_una_celda_de_su_apu(
    http, libro
) -> None:
    """D8 de la ficha: «Fila N» es la del presupuesto. La hoja sale de la partida, no de la celda
    citada (el rendimiento vive en la hoja del APU)."""
    primera = _vista(libro)[0]
    assert primera.hoja is not None and not primera.celdas["rendimiento"].startswith("PRESUPUESTO!")
    aviso = {
        "fila": primera.fila,
        "tipo": "rendimiento_fuera_de_rango",
        "evidencia": "rendimiento poco creible",
        "celdas": [primera.celdas["rendimiento"]],
    }
    _con([_turno(("avisar_sentido", aviso), TERMINAR)])
    (dado,) = _subir(http, RUTA, libro).json()["avisos"]
    assert (dado["fila"], dado["hoja"]) == (primera.fila, "PRESUPUESTO")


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


def test_sin_disponibilidad_el_409_dice_siempre_el_mismo_motivo_en_palabras_de_la_persona(
    http, libro
) -> None:
    """RF-241: sin revisora, con el asistente apagado o con la instalación de fábrica (T10:
    apagada), revisar y ver lo que se enviaría responden 409 con el texto fijo que ya dio
    «disponible», sin «IA» ni «modelo»."""
    sin_revisora = Revisora(None, Tarifa(Decimal(0), Decimal(0)), ConfiguracionIA())
    app.dependency_overrides[rutas.revisora_de_la_instalacion] = lambda: sin_revisora
    for ruta in (RUTA, f"{RUTA}/vista-previa"):
        r = _subir(http, ruta, libro)
        assert (r.status_code, r.json()) == (409, {"detalle": NO_CONECTADA}), ruta
    app.dependency_overrides.clear()  # sin inyección: la de la instalación, apagada de fábrica
    for ruta in (RUTA, f"{RUTA}/vista-previa"):
        r = _subir(http, ruta, libro)
        assert (r.status_code, r.json()) == (409, {"detalle": APAGADO}), ruta
    _con([_turno(TERMINAR)], configuracion=ConfiguracionIA())  # apagado
    for ruta in (RUTA, f"{RUTA}/vista-previa"):
        r = _subir(http, ruta, libro)
        assert (r.status_code, r.json()) == (409, {"detalle": APAGADO}), ruta
        assert http.get(f"{RUTA}/disponible").json()["motivo"] == APAGADO


def test_si_el_proveedor_cae_a_medias_llegan_los_avisos_validos_y_el_motivo_del_fin(
    http, libro
) -> None:
    """RF-241: un turno con un aviso válido y otro rechazado pide el turno de corrección; si ese
    falla (sin conexión), la respuesta es 201 con el aviso que sí llegó, la cuenta de rechazados y
    el motivo `error_de_proveedor`, y la auditoría queda intacta."""
    bueno = _aviso_s1(libro)
    malo = {**bueno, "fila": 99_999}  # una fila que no está en la vista
    antes = _auditoria(http, libro)
    _con(
        [
            _turno(("avisar_sentido", bueno), ("avisar_sentido", malo)),
            ErrorDeProveedor("sin_conexion", "sin red"),
        ]
    )
    r = _subir(http, RUTA, libro)
    assert r.status_code == 201, r.text
    datos = r.json()
    assert datos["motivo_fin"] == "error_de_proveedor"
    assert [a["fila"] for a in datos["avisos"]] == [bueno["fila"]]
    assert (datos["rechazados"], datos["repetidos"], datos["descartados"]) == (1, 0, 0)
    assert _auditoria(http, libro) == antes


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


# --- la decisión ---------------------------------------------------------------------------------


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


# --- la revisión no toca el dictamen (RF-238) ----------------------------------------------------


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


def _auditoria_entera(http: TestClient, datos: bytes) -> dict:
    """Toda la respuesta de la auditoría, no solo los cinco campos del dictamen."""
    r = http.post(
        "/v1/libros/auditoria",
        files={"libro": ("libro.xlsx", datos)},
        data={"fecha_devolucion": "2026-10-13"},
    )
    assert r.status_code == 200, r.text
    return r.json()


def _libro_devuelto(http: TestClient, datos: bytes) -> dict[str, list[list[object]]]:
    """El `.xlsx` de `/v1/libros/devolucion`, hoja por hoja y con el valor de cada celda."""
    r = http.post(
        "/v1/libros/devolucion",
        files={"libro": ("libro.xlsx", datos)},
        data={"fecha_devolucion": "2026-10-13"},
    )
    assert r.status_code == 200, r.text
    libro = load_workbook(io.BytesIO(r.content), data_only=False)
    return {h.title: [[c.value for c in fila] for fila in h.iter_rows()] for h in libro.worksheets}


def _filas_del_historial() -> int:
    with sesion_de_instalacion() as s:
        return s.execute(select(func.count()).select_from(AuditoriaLibro)).scalar_one()


def test_la_revision_no_toca_la_auditoria_entera_ni_el_historial_ni_el_libro_devuelto(
    http, libro
) -> None:
    """RF-238: ni la respuesta completa de la auditoría, ni la fila nueva del historial, ni el
    `.xlsx` que se devuelve cambian por haber revisado el sentido; los avisos «S» no entran en
    ninguna hoja. El historial crece una fila por auditoría y ninguna por revisión."""
    antes = _auditoria_entera(http, libro)
    hojas_antes = _libro_devuelto(http, libro)
    assert _filas_del_historial() == 1
    revision = _revisado(http, libro)
    assert revision["avisos"], "la revisión de prueba trae un aviso"
    assert _filas_del_historial() == 1  # revisar no escribe en el historial
    assert _auditoria_entera(http, libro) == antes
    assert _filas_del_historial() == 2  # y la auditoría sí: una fila, como siempre
    hojas_despues = _libro_devuelto(http, libro)
    assert hojas_despues == hojas_antes
    evidencia = revision["avisos"][0]["evidencia"]
    assert evidencia not in str(hojas_despues)
    assert not any("SENTIDO" in nombre.upper() for nombre in hojas_despues)


# --- tercera pasada de seguridad: H17, H18 y H19 -------------------------------------------------


def test_h17_el_nombre_de_la_empresa_propia_no_sale_aunque_no_este_en_la_portada(http) -> None:
    propia = "Inversiones Zafiro Fictizio"
    with sesion_de_instalacion() as s:
        s.execute(insert(EmpresaPropia).values(id=1, nombre=propia, rif="J-00000000-0",
                                               actualizada=datetime(2026, 12, 14)))  # fmt: skip
        s.commit()
    datos = construir_libro(
        (con(APUS_LIMPIOS[0], descripcion=f"Friso de {propia}"), *APUS_LIMPIOS[1:])
    ).datos
    _con([])
    r = _subir(http, f"{RUTA}/vista-previa", datos)
    assert r.status_code == 200, r.text
    assert propia not in r.json()["texto"] and "Zafiro" not in r.json()["texto"]
    assert "<empresa>" in r.json()["texto"]


def test_h18_la_revision_corre_fuera_del_hilo_del_bucle(http, libro, monkeypatch) -> None:
    en_el_bucle: list[bool] = []
    original = rutas.revisar_libro

    def espia(*args, **kwargs):
        try:
            asyncio.get_running_loop()
            en_el_bucle.append(True)
        except RuntimeError:
            en_el_bucle.append(False)
        return original(*args, **kwargs)

    monkeypatch.setattr(rutas, "revisar_libro", espia)
    _con([_turno(TERMINAR)])
    assert _subir(http, RUTA, libro).status_code == 201
    assert en_el_bucle == [False]


def test_h18_la_vista_previa_corre_fuera_del_hilo_del_bucle(http, libro, monkeypatch) -> None:
    en_el_bucle: list[bool] = []
    original = rutas.vista_previa

    def espia(*args, **kwargs):
        try:
            asyncio.get_running_loop()
            en_el_bucle.append(True)
        except RuntimeError:
            en_el_bucle.append(False)
        return original(*args, **kwargs)

    monkeypatch.setattr(rutas, "vista_previa", espia)
    _con([])
    assert _subir(http, f"{RUTA}/vista-previa", libro).status_code == 200
    assert en_el_bucle == [False]


def _revisado_por(login: str, libro: bytes) -> tuple[int, str]:
    navegador, ficha = con_cuenta(app, login)
    _con([_turno(("avisar_sentido", _aviso_s1(libro)), TERMINAR)])
    r = navegador.post(RUTA, files={"libro": ("libro.xlsx", libro)}, headers=protegida(ficha))
    assert r.status_code == 201, r.text
    return r.json()["sesion"], ficha


def test_h19_la_sesion_anota_quien_pidio_la_revision(libro) -> None:
    sesion, _ = _revisado_por("ana", libro)
    with sesion_de_instalacion() as s:
        pedido = s.execute(select(ia_sesiones.c.pedido).where(ia_sesiones.c.id == sesion)).one()
    # escapado por ciento (H19): «Ana <ana>» queda «...%3Cana%3E», sin «;» ni «=» que se inyecten
    assert "pedida_por=" in pedido.pedido and "%3Cana%3E" in pedido.pedido


def test_h19_decide_quien_pidio_o_quien_revisa_y_nadie_mas(http, libro) -> None:
    """La clave de API (otro responsable y sin el rol que revisa) no ve el aviso de ana: 404."""
    sesion, _ = _revisado_por("ana", libro)
    ruta = f"{RUTA}/{sesion}/avisos/P1/decision"
    assert http.post(ruta, json={"estado": "aceptada"}).status_code == 404
    rita, ficha_rita = con_cuenta(app, "rita")
    r = rita.post(ruta, json={"estado": "aceptada"}, headers=protegida(ficha_rita))
    assert r.status_code == 200, r.text
    otra, _ = _revisado_por("ana", libro)
    ana, ficha_ana = con_cuenta(app, "ana")
    r = ana.post(
        f"{RUTA}/{otra}/avisos/P1/decision",
        json={"estado": "rechazada"},
        headers=protegida(ficha_ana),
    )
    assert r.status_code == 200, r.text
