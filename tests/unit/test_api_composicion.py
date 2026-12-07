"""`/v1/composicion/*`: «Componer una partida» por HTTP (ola 3, S2-B; plan §2, RB-2 a RB-5).

Contrato del plan (`docs/planes/PLAN_MIGRACION_OLA_3_B_COMPONER.md` §2): seis rutas, todas con
`EDITAR_HOJA` (arma), montos y decimales como texto. `evaluar` nunca responde 4xx por una tabla a
medias (`estado: "incompleto"`); `guardar` responde 422 sin escribir si faltan las condiciones
(RF-33), la composicion es invalida o la cabecera de una partida existente no coincide, y 409 sin
lista de precios vigente.

El caso es una base temporal en `tmp_path` (nunca `data/`), preparada con `preparar_base` y
sembrada con la linea base (`scripts.seed.sembrar`), que la API abre por `APU_BASE`. Oraculos: el
precio unitario de la tuberia es el del PDF de la linea base (10,19); su subtotal de materiales se
suma a mano en `tests/unit/test_aplicacion_composicion.py` (7,19); los mensajes son los literales
de la pagina clasica, copiados a mano.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import caso_web, dependencias
from api.main import app
from core.catalog import abrir_sesion, crear_motor, registrar_rendimiento
from core.contracts import TipoRendimiento
from operacion.base_datos import preparar_base
from scripts.seed import sembrar
from tests.fixtures.apu_linea_base import APU_TUBERIA, FECHA_LINEA_BASE
from tests.fixtures.claves_api import cliente_de_prueba
from tests.fixtures.filas_composicion import filas_equipos, filas_mano_obra, filas_materiales
from tests.fixtures.sesion_web import (
    MENSAJE_PERMISO,
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

TUBERIA = APU_TUBERIA.codigo_partida
NUEVA = "PRUEBA-01-NUEVA"
CONDICIONES = "condiciones de prueba de la ola 3: no provienen de una ejecucion medida"
JUSTIFICACION = "cuadrilla reforzada en la prueba de la ola 3; texto de prueba, no de obra"
CLAVES_DESGLOSE = {
    "materiales",
    "equipos",
    "mano_obra",
    "costo_directo",
    "con_administracion",
    "precio_unitario",
}


def _tablas() -> dict[str, list[dict[str, str]]]:
    return {
        "materiales": filas_materiales(APU_TUBERIA),
        "equipos": filas_equipos(APU_TUBERIA),
        "mano_obra": filas_mano_obra(APU_TUBERIA),
    }


def _leido(texto: str) -> Decimal:
    """Una cifra escrita con la regla (coma decimal, punto de miles) leída a mano."""
    return Decimal(texto.replace(".", "").replace(",", "."))


def _cuerpo(codigo: str = NUEVA, descripcion: str = "Partida de prueba", **extra) -> dict:
    return {
        "codigo": codigo,
        "descripcion": descripcion,
        "unidad": APU_TUBERIA.unidad,
        "dominio": "civil",
        "rendimiento": "100",
        **_tablas(),
        **extra,
    }


def _guardar_cuerpo(**extra) -> dict:
    return _cuerpo(**{"fecha": "2026-05-01", "condiciones": CONDICIONES, **extra})


def _caso(ruta: Path, segundo_rendimiento: bool = False) -> Path:
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as sesion:
            sembrar(sesion)
            if segundo_rendimiento:
                registrar_rendimiento(
                    sesion,
                    TUBERIA,
                    Decimal("110"),
                    TipoRendimiento.ESTIMADO,
                    FECHA_LINEA_BASE,
                    condiciones="segundo estimado de prueba (ola 3)",
                )
            sesion.commit()
    finally:
        motor.dispose()
    return ruta


@pytest.fixture(scope="module")
def _plantilla(tmp_path_factory) -> Path:
    return plantilla_con_cuentas(tmp_path_factory.mktemp("api_composicion"))


@pytest.fixture(autouse=True)
def _instalacion(_plantilla: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    copiar_instalacion(_plantilla)
    dependencias.cerrar_motores()
    caso_web.olvidar_todo()
    yield
    caso_web.olvidar_todo()
    dependencias.cerrar_motores()  # en Windows un motor abierto retiene el archivo del caso


def _usar(ruta: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv(dependencias.VARIABLE_BASE, f"sqlite:///{ruta.as_posix()}")
    return ruta


@pytest.fixture
def caso(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    return _usar(_caso(tmp_path / "caso.db"), monkeypatch)


@pytest.fixture
def caso_con_rango(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    return _usar(_caso(tmp_path / "caso.db", segundo_rendimiento=True), monkeypatch)


@pytest.fixture
def api(caso: Path) -> Iterator[TestClient]:
    with cliente_de_prueba() as cliente:
        yield cliente


# --- opciones ----------------------------------------------------------------------------------


def test_las_opciones_son_los_dominios_y_las_modalidades_del_contrato(api: TestClient) -> None:
    respuesta = api.get("/v1/composicion/opciones")
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "dominios": ["civil", "telecom", "industrial", "sistemas"],
        "modalidades": ["jornal", "destajo"],
    }


# --- evaluar -----------------------------------------------------------------------------------


def test_evaluar_el_formulario_en_blanco_es_vacio_con_la_bienvenida(api: TestClient) -> None:
    respuesta = api.post(
        "/v1/composicion/evaluar",
        json={
            "codigo": "",
            "descripcion": "",
            "unidad": "",
            "dominio": "civil",
            "rendimiento": "",
            "materiales": [{}],
            "equipos": [],
            "mano_obra": [],
        },
    )
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "estado": "vacio",
        "aviso": (
            "Comience por la cabecera (código y descripción) y declare al menos un insumo en "
            "alguna de las tres tablas de abajo, o búsquelo en la referencia MaPreX: el desglose "
            "se calcula aquí automáticamente, sin necesidad de guardar."
        ),
        "desglose": None,
        "advertencias": [],
        "requiere_justificacion": False,
        "contraste": None,
        "desperdicios": [],  # F5 vial, tarea 3: campo aditivo
    }


def test_evaluar_una_tabla_a_medias_es_200_incompleto_nunca_4xx(api: TestClient) -> None:
    respuesta = api.post("/v1/composicion/evaluar", json=_cuerpo(rendimiento="abc"))
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["estado"] == "incompleto"
    assert cuerpo["aviso"] == (
        "El rendimiento «abc» no se entiende como número. Use la coma para los decimales: por "
        "ejemplo 2,5. El punto separa los miles: 1.234,56."
    )
    assert cuerpo["desglose"] is None


def test_evaluar_con_punto_de_miles_lee_mil_y_no_uno(api: TestClient) -> None:
    """Regla de Eugenio (2026-10-25): coma decimal, punto de miles. Antes «1.000» se leía como
    uno (un rendimiento mil veces menor). Oráculo: el mismo cuerpo escrito sin separador."""
    sin_separador = api.post("/v1/composicion/evaluar", json=_cuerpo(rendimiento="1000")).json()
    con_miles = api.post("/v1/composicion/evaluar", json=_cuerpo(rendimiento="1.000")).json()
    uno = api.post("/v1/composicion/evaluar", json=_cuerpo(rendimiento="1")).json()

    assert sin_separador["estado"] == con_miles["estado"] == "valido"
    assert con_miles["desglose"] == sin_separador["desglose"]
    assert con_miles["desglose"] != uno["desglose"]


def test_evaluar_con_decimal_de_punto_es_incompleto_con_la_regla(api: TestClient) -> None:
    """«100.5» es ambiguo (¿cien coma cinco o mil cinco?): no se adivina."""
    cuerpo = api.post("/v1/composicion/evaluar", json=_cuerpo(rendimiento="100.5")).json()

    assert cuerpo["estado"] == "incompleto" and cuerpo["desglose"] is None
    assert cuerpo["aviso"] == (
        "El rendimiento «100.5» no se entiende como número. Use la coma para los decimales: por "
        "ejemplo 2,5. El punto separa los miles: 1.234,56."
    )


def test_evaluar_una_composicion_valida_da_el_desglose_como_texto(api: TestClient) -> None:
    respuesta = api.post("/v1/composicion/evaluar", json=_cuerpo())
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["estado"] == "valido" and cuerpo["aviso"] is None
    desglose = cuerpo["desglose"]
    assert set(desglose) == CLAVES_DESGLOSE
    assert all(isinstance(valor, str) for valor in desglose.values())
    assert desglose["materiales"] == "7.19"
    assert desglose["precio_unitario"] == "10.19"
    assert cuerpo["advertencias"] == [
        {
            "tipo": "partida_nueva",
            "texto": (
                "Partida nueva: todavía no tiene un precio unitario anterior, así que no se "
                "puede contrastar con la estimación por reglas."
            ),
        }
    ]
    assert cuerpo["requiere_justificacion"] is False
    assert cuerpo["contraste"] is None


def test_evaluar_fuera_del_rango_pide_justificacion(caso_con_rango: Path) -> None:
    with cliente_de_prueba() as cliente:
        respuesta = cliente.post(
            "/v1/composicion/evaluar",
            json=_cuerpo(TUBERIA, APU_TUBERIA.descripcion, rendimiento="150"),
        )
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["requiere_justificacion"] is True
    rendimiento = [a for a in cuerpo["advertencias"] if a["tipo"] == "rendimiento"]
    assert len(rendimiento) == 1
    assert rendimiento[0]["texto"].startswith("el rendimiento 150 se aparta")


def test_evaluar_con_la_sesion_de_quien_arma_responde_y_quien_revisa_no(caso: Path) -> None:
    navegador, ficha = con_cuenta(app, "ana")
    respuesta = navegador.post("/v1/composicion/evaluar", json=_cuerpo(), headers=protegida(ficha))
    assert respuesta.status_code == 200
    assert respuesta.json()["desglose"]["precio_unitario"] == "10.19"

    revisor, ficha_revisor = con_cuenta(app, "rita")
    rechazo = revisor.post(
        "/v1/composicion/evaluar", json=_cuerpo(), headers=protegida(ficha_revisor)
    )
    assert (rechazo.status_code, rechazo.json()) == (403, {"detalle": MENSAJE_PERMISO})


# --- partidas/{codigo} -------------------------------------------------------------------------


def test_la_precarga_de_una_partida_existente_trae_sus_tablas_como_texto(api: TestClient) -> None:
    respuesta = api.get(f"/v1/composicion/partidas/{TUBERIA}")
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["existe"] is True and cuerpo["hay_historial"] is True
    assert _leido(cuerpo["rendimiento_propuesto"]) == APU_TUBERIA.rendimiento
    materiales = cuerpo["tablas"]["materiales"]
    assert [fila["descripcion"] for fila in materiales] == [
        linea.descripcion for linea in APU_TUBERIA.materiales
    ]
    assert all(isinstance(valor, str) for fila in materiales for valor in fila.values())
    # La precarga va a campos que la persona edita: coma decimal y punto de miles, y se vuelve a
    # leer igual (oráculo escrito a mano con la regla, no con `aplicacion.cifras`).
    assert all("." not in fila["cantidad"].split(",")[-1] for fila in materiales)
    assert [_leido(fila["cantidad"]) for fila in materiales] == [
        linea.cantidad for linea in APU_TUBERIA.materiales
    ]
    assert [_leido(fila["precio"]) for fila in materiales] == [
        linea.precio for linea in APU_TUBERIA.materiales
    ]
    assert len(cuerpo["tablas"]["equipos"]) == len(APU_TUBERIA.equipos)
    assert [f["modalidad"] for f in cuerpo["tablas"]["mano_obra"]] == ["jornal"] * len(
        APU_TUBERIA.mano_obra
    )


def test_la_precarga_de_un_codigo_nuevo_es_200_con_las_tablas_vacias(api: TestClient) -> None:
    respuesta = api.get(f"/v1/composicion/partidas/{NUEVA}")
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "existe": False,
        "tablas": {"materiales": [], "equipos": [], "mano_obra": []},
        "rendimiento_propuesto": None,
        "hay_historial": False,
    }


# --- referencia --------------------------------------------------------------------------------


def test_la_referencia_sugiere_filas_completadas_desde_los_csv(
    api: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # `buscar_referencia` busca `_RAIZ_REPOSITORIO` en su modulo (DS-39).
    import aplicacion.composicion.referencia as referencia

    carpeta = tmp_path / "raiz" / "data" / "precios" / "maprex_2026-07"
    carpeta.mkdir(parents=True)
    cabecera = (
        "tipo,insumo,unidad,precio_bs,bono_bs,factor_depreciacion,precio_usd,fecha_vigencia,"
        "archivo,ref_maprex,notas\n"
    )
    for nombre in ("civil", "telecom", "industrial", "sistemas"):
        filas = "material,TUBO FICTICIO DE PRUEBA,m,,,,2.50,2026-07-01,prueba.pdf,FIC01,\n"
        contenido = cabecera + (filas if nombre == "civil" else "")
        (carpeta / f"referencia_{nombre}.csv").write_text(contenido, encoding="utf-8")
    monkeypatch.setattr(referencia, "_RAIZ_REPOSITORIO", tmp_path / "raiz")

    respuesta = api.get("/v1/composicion/referencia", params={"tipo": "material", "q": "tubo"})
    assert respuesta.status_code == 200
    assert respuesta.json() == [
        {
            "etiqueta": "TUBO FICTICIO DE PRUEBA — 2.50 USD/m · ref. FIC01",
            "ref_maprex": "FIC01",
            "fila": {
                "descripcion": "TUBO FICTICIO DE PRUEBA",
                "unidad": "m",
                "cantidad": "",
                "precio": "2,50",
            },
        }
    ]
    vacia = api.get("/v1/composicion/referencia", params={"tipo": "material", "q": ""})
    assert (vacia.status_code, vacia.json()) == (200, [])


def test_la_referencia_rechaza_un_tipo_desconocido_con_422(api: TestClient) -> None:
    respuesta = api.get("/v1/composicion/referencia", params={"tipo": "herramienta", "q": "x"})
    assert respuesta.status_code == 422


# --- similares ---------------------------------------------------------------------------------


def test_las_similares_traen_la_composicion_como_texto(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    # `similares_con_composicion` busca `_importar_normalizacion` en su modulo (DS-39).
    import aplicacion.composicion.precarga as precarga
    from ml.normalization import PartidaSimilar, Propuesta

    normalizacion = SimpleNamespace(
        Propuesta=Propuesta,
        proponedor=lambda _partidas: (
            lambda _d: Propuesta((PartidaSimilar(TUBERIA, APU_TUBERIA.descripcion, 0.875),))
        ),
    )
    monkeypatch.setattr(precarga, "_importar_normalizacion", lambda: normalizacion)
    respuesta = api.get(
        "/v1/composicion/similares", params={"dominio": "civil", "descripcion": "tuberia"}
    )
    assert respuesta.status_code == 200
    [similar] = respuesta.json()
    assert similar["codigo"] == TUBERIA
    assert similar["descripcion"] == APU_TUBERIA.descripcion
    assert similar["puntaje"] == "0.88"  # dos decimales, como la pagina clasica (0.875 -> 0.88)
    assert Decimal(similar["rendimiento"]) == APU_TUBERIA.rendimiento
    assert similar["unidad"] == APU_TUBERIA.unidad
    assert similar["aviso"] is None
    assert len(similar["tablas"]["materiales"]) == len(APU_TUBERIA.materiales)


def test_las_similares_sin_descripcion_son_una_lista_vacia(api: TestClient) -> None:
    respuesta = api.get("/v1/composicion/similares", params={"dominio": "civil", "descripcion": ""})
    assert (respuesta.status_code, respuesta.json()) == (200, [])


# --- guardar -----------------------------------------------------------------------------------


def test_guardar_una_partida_nueva_confirma_y_responde_el_precio(api: TestClient) -> None:
    respuesta = api.post("/v1/composicion/guardar", json=_guardar_cuerpo())
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "precio_unitario": "10.19",
        "mensaje": (f"Composición guardada para la partida {NUEVA}: precio unitario 10,19."),
        "justificada": False,
        "avisos": [],
    }
    precarga = api.get(f"/v1/composicion/partidas/{NUEVA}").json()
    assert precarga["existe"] is True  # confirmado: otra peticion (otra sesion) lo lee


def test_guardar_sin_condiciones_es_422_y_no_escribe(api: TestClient) -> None:
    respuesta = api.post("/v1/composicion/guardar", json=_guardar_cuerpo(condiciones="  "))
    assert respuesta.status_code == 422
    assert respuesta.json()["detalle"] == (
        "Las condiciones del rendimiento son obligatorias para guardar: Sílice no guarda una "
        "composición sin decir en qué condiciones se obtuvo su rendimiento."
    )
    assert api.get(f"/v1/composicion/partidas/{NUEVA}").json()["existe"] is False


def test_guardar_una_composicion_invalida_es_422_con_el_mensaje(api: TestClient) -> None:
    respuesta = api.post("/v1/composicion/guardar", json=_guardar_cuerpo(rendimiento=""))
    assert respuesta.status_code == 422
    assert respuesta.json() == {
        "detalle": (
            "Falta el rendimiento: escriba cuántas unidades de la partida se hacen por día; por "
            "ejemplo, 25."
        )
    }
    assert api.get(f"/v1/composicion/partidas/{NUEVA}").json()["existe"] is False


def test_guardar_con_otra_cabecera_sobre_una_existente_es_422_con_el_motivo(
    api: TestClient,
) -> None:
    respuesta = api.post(
        "/v1/composicion/guardar",
        json=_guardar_cuerpo(codigo=TUBERIA, descripcion="Otra descripcion"),
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["detalle"].startswith(
        f"la partida {TUBERIA} ya existe con la descripción"
    )


def test_guardar_sin_lista_de_precios_vigente_es_409_y_no_escribe(api: TestClient) -> None:
    respuesta = api.post("/v1/composicion/guardar", json=_guardar_cuerpo(fecha="2020-01-01"))
    assert respuesta.status_code == 409
    # MP-1, Tarea 3: el 409 lo da `SinListaParaArmar` (Componer guarda en la lista de hoy).
    assert respuesta.json() == {
        "detalle": (
            "Esta carpeta de trabajo no tiene lista de precios para armar. Créela a partir de "
            "MaPreX o convirtiendo la que tiene."
        )
    }
    assert api.get(f"/v1/composicion/partidas/{NUEVA}").json()["existe"] is False


def test_guardar_con_advertencia_y_justificacion_la_registra(caso_con_rango: Path) -> None:
    navegador, ficha = con_cuenta(app, "ana")
    respuesta = navegador.post(
        "/v1/composicion/guardar",
        json=_guardar_cuerpo(
            codigo=TUBERIA,
            descripcion=APU_TUBERIA.descripcion,
            rendimiento="150",
            justificacion=JUSTIFICACION,
        ),
        headers=protegida(ficha),
    )
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["justificada"] is True
    assert cuerpo["avisos"] == []
    assert cuerpo["mensaje"].endswith(
        " Justificación de la advertencia registrada junto al rendimiento 150."
    )


def test_guardar_sin_csrf_con_la_cookie_es_403(caso: Path) -> None:
    navegador, _ = con_cuenta(app, "ana")
    respuesta = navegador.post(
        "/v1/composicion/guardar",
        json=_guardar_cuerpo(),
        headers={"Origin": "http://127.0.0.1:8000"},
    )
    assert respuesta.status_code == 403


# --- F5 vial, tarea 3: el desperdicio de un material --------------------------------------------
#
# El navegador manda la cantidad neta y el porcentaje (`desperdicio`); el servidor calcula la
# cantidad con desperdicio, la evalúa, la guarda dentro de la cantidad (sin tocar el núcleo) y deja
# la traza; la precarga devuelve la neta y el porcentaje. Una fila sin desperdicio viaja igual que
# antes, sin la clave. Oráculos a mano: 0,50 l de ligante con 4 % son 0,52 l; a 2,00 son 1,04 de
# materiales (sin dividir entre el rendimiento); costo directo 1,04; × 1,15 = 1,196; × 1,10 =
# 1,3156: precio unitario 1,32.

DESP = "VIA-DESP-01"
LIGANTE = {
    "descripcion": "Ligante ficticio",
    "unidad": "l",
    "cantidad": "0,50",
    "precio": "2,00",
    "desperdicio": "4",
}


def _cuerpo_desp(*materiales: dict[str, str], **extra) -> dict:
    return {
        "codigo": DESP,
        "descripcion": "Riego ficticio con desperdicio",
        "unidad": "m2",
        "dominio": "civil",
        "rendimiento": "100",
        "materiales": list(materiales),
        "equipos": [],
        "mano_obra": [],
        **extra,
    }


def _guardar_desp(api: TestClient, *materiales: dict[str, str]):
    return api.post(
        "/v1/composicion/guardar",
        json=_cuerpo_desp(
            *materiales,
            fecha="2026-05-01",
            condiciones="condiciones ficticias de la prueba del desperdicio",
        ),
    )


def test_evaluar_usa_la_cantidad_con_desperdicio_y_dice_la_leyenda(api: TestClient) -> None:
    cuerpo = api.post("/v1/composicion/evaluar", json=_cuerpo_desp(LIGANTE)).json()
    assert cuerpo["estado"] == "valido"
    assert cuerpo["desglose"]["materiales"] == "1.04"
    assert cuerpo["desglose"]["precio_unitario"] == "1.32"
    assert cuerpo["desperdicios"] == [
        {"fila": 1, "descripcion": "Ligante ficticio", "leyenda": "0,52 (0,50 + 4 %)"}
    ]


def test_evaluar_sin_desperdicio_no_trae_leyendas(api: TestClient) -> None:
    sin = {k: v for k, v in LIGANTE.items() if k != "desperdicio"}
    cuerpo = api.post("/v1/composicion/evaluar", json=_cuerpo_desp(sin)).json()
    assert cuerpo["desglose"]["materiales"] == "1.00"
    assert cuerpo["desperdicios"] == []


def test_evaluar_un_desperdicio_mal_escrito_es_incompleto(api: TestClient) -> None:
    cuerpo = api.post(
        "/v1/composicion/evaluar", json=_cuerpo_desp({**LIGANTE, "desperdicio": "-1"})
    ).json()
    assert cuerpo["estado"] == "incompleto"
    assert "el desperdicio «-1» debe ser de 0 a menos de 100" in cuerpo["aviso"]


def test_guardar_y_precargar_devuelven_la_neta_y_el_porcentaje(api: TestClient) -> None:
    respuesta = _guardar_desp(api, LIGANTE)
    assert respuesta.status_code == 200
    assert respuesta.json()["precio_unitario"] == "1.32"
    precarga = api.get(f"/v1/composicion/partidas/{DESP}").json()
    assert precarga["tablas"]["materiales"] == [LIGANTE]


def test_guardar_otra_vez_sin_desperdicio_borra_la_traza(api: TestClient) -> None:
    assert _guardar_desp(api, LIGANTE).status_code == 200
    sin = {**{k: v for k, v in LIGANTE.items() if k != "desperdicio"}, "cantidad": "0,52"}
    assert _guardar_desp(api, sin).status_code == 200
    precarga = api.get(f"/v1/composicion/partidas/{DESP}").json()
    assert precarga["tablas"]["materiales"] == [{**sin, "cantidad": "0,52"}]


def test_guardar_un_desperdicio_mal_escrito_es_422(api: TestClient) -> None:
    respuesta = _guardar_desp(api, {**LIGANTE, "desperdicio": "cuatro"})
    assert respuesta.status_code == 422
    assert "el desperdicio «cuatro» no se entiende como número" in respuesta.json()["detalle"]


def _responsables(ruta: Path) -> list[str | None]:
    with closing(sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)) as bd:
        return [
            f[0] for f in bd.execute("SELECT responsable FROM apu_desperdicio_guardado ORDER BY id")
        ]


def test_guardar_desde_la_sesion_anota_quien_guardo_la_traza(caso: Path) -> None:
    """Mejora de A.6 (acta DS-48g, opción A): la traza que deja Componer lleva la cuenta de la
    sesión (`Nombre <login>`, RF-82), como la de la Hoja."""
    navegador, ficha = con_cuenta(app, "ana")
    respuesta = navegador.post(
        "/v1/composicion/guardar",
        json=_cuerpo_desp(
            LIGANTE,
            fecha="2026-05-01",
            condiciones="condiciones ficticias de la prueba del desperdicio",
        ),
        headers=protegida(ficha),
    )
    assert respuesta.status_code == 200, respuesta.text
    assert _responsables(caso) == ["Ana <ana>"]


def test_guardar_con_la_clave_de_api_no_tiene_cuenta_que_anotar(
    caso: Path, api: TestClient
) -> None:
    assert _guardar_desp(api, LIGANTE).status_code == 200
    assert _responsables(caso) == [None]


# --- parámetros del precio unitario (RF-200, ola 2 del 2026-11-13) -----------------------------
#
# Componer calculaba siempre con los parámetros de omisión (FCAS 6, bono 1, adm. 0,15, util. 0,10)
# y su precio unitario no era el de la obra. Ahora `evaluar`, `guardar` y `prever` reciben, si se
# mandan, los cuatro parámetros como texto (coma decimal) y el servidor calcula con ellos; no se
# guardan con la partida. Oráculo a mano con la tubería de la línea base (rendimiento 100):
# materiales 7,19; equipos 3,30 / 100 = 0,033; mano de obra (11,50 × (1 + 5,5) + 3 × 2) / 100 =
# 0,8075; costo directo 8,0305; con administración 8,0305 × 1,12 = 8,99416; precio unitario
# 8,99416 × 1,15 = 10,343284.

PARAMETROS_DE_OBRA = {
    "fcas": "5,5",
    "bono_alimentacion": "2",
    "administracion": "0,12",
    "utilidad": "0,15",
}


def test_las_opciones_de_parametros_son_las_de_omision_con_su_rotulo(api: TestClient) -> None:
    respuesta = api.get("/v1/composicion/parametros")
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "campos": [
            {
                "clave": "fcas",
                "rotulo": "FCAS (fracción: 6,00 = prestaciones del 600 %)",
                "valor": "6,00",
            },
            {
                "clave": "bono_alimentacion",
                "rotulo": "Bono de alimentación (por obrero y día)",
                "valor": "1,00",
            },
            {
                "clave": "administracion",
                "rotulo": "Administración (fracción del costo directo)",
                "valor": "0,15",
            },
            {
                "clave": "utilidad",
                "rotulo": "Utilidad (fracción, en cascada sobre la administración)",
                "valor": "0,10",
            },
        ]
    }


def test_evaluar_con_los_parametros_de_la_obra_calcula_con_ellos(api: TestClient) -> None:
    cuerpo = api.post("/v1/composicion/evaluar", json=_cuerpo(parametros=PARAMETROS_DE_OBRA)).json()
    assert cuerpo["estado"] == "valido"
    assert cuerpo["desglose"] == {
        "materiales": "7.19",
        "equipos": "0.03",
        "mano_obra": "0.81",
        "costo_directo": "8.03",
        "con_administracion": "8.99",
        "precio_unitario": "10.34",
    }


def test_evaluar_sin_parametros_sigue_con_los_de_omision(api: TestClient) -> None:
    cuerpo = api.post("/v1/composicion/evaluar", json=_cuerpo()).json()
    assert cuerpo["desglose"]["precio_unitario"] == "10.19"


@pytest.mark.parametrize(
    ("campo", "texto", "dice"),
    [
        ("utilidad", "0.15", "Utilidad: Use la coma para los decimales"),
        ("fcas", "", "FCAS: Escriba un número"),
        ("bono_alimentacion", "-1", "Bono de alimentación: no puede ser negativo"),
    ],
)
def test_evaluar_con_un_parametro_mal_escrito_es_incompleto_y_dice_cual(
    api: TestClient, campo: str, texto: str, dice: str
) -> None:
    cuerpo = api.post(
        "/v1/composicion/evaluar",
        json=_cuerpo(parametros={**PARAMETROS_DE_OBRA, campo: texto}),
    ).json()
    assert cuerpo["estado"] == "incompleto"
    assert cuerpo["desglose"] is None
    assert cuerpo["aviso"].startswith(f"Parámetros del precio unitario. {dice}")


def test_guardar_con_los_parametros_de_la_obra_dice_su_precio(api: TestClient) -> None:
    respuesta = api.post(
        "/v1/composicion/guardar", json=_guardar_cuerpo(parametros=PARAMETROS_DE_OBRA)
    )
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "precio_unitario": "10.34",
        "mensaje": f"Composición guardada para la partida {NUEVA}: precio unitario 10,34.",
        "justificada": False,
        "avisos": [],
    }


def test_guardar_con_un_parametro_mal_escrito_es_422_y_no_escribe(api: TestClient) -> None:
    respuesta = api.post(
        "/v1/composicion/guardar",
        json=_guardar_cuerpo(parametros={**PARAMETROS_DE_OBRA, "fcas": "seis"}),
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["detalle"].startswith("Parámetros del precio unitario. FCAS:")
    assert api.get(f"/v1/composicion/partidas/{NUEVA}").json()["existe"] is False


def test_prever_con_un_parametro_mal_escrito_es_422(api: TestClient) -> None:
    respuesta = api.post(
        "/v1/composicion/prever",
        json=_guardar_cuerpo(parametros={**PARAMETROS_DE_OBRA, "administracion": "x"}),
    )
    assert respuesta.status_code == 422
    assert respuesta.json()["detalle"].startswith("Parámetros del precio unitario. Administración:")


def test_los_parametros_no_cambian_el_contraste_ni_las_advertencias(api: TestClient) -> None:
    """Segunda opinión de Argon (ola 2): el contraste con las reglas (Ayuda 4) compara el precio
    anterior de la partida con el construido; si solo el construido usara los parámetros de la
    obra, avisaría por un cambio de indirectos. Los dos siguen sobre la base de omisión."""
    sin = api.post("/v1/composicion/evaluar", json=_cuerpo(codigo=TUBERIA)).json()
    con = api.post(
        "/v1/composicion/evaluar", json=_cuerpo(codigo=TUBERIA, parametros=PARAMETROS_DE_OBRA)
    ).json()
    assert con["desglose"]["precio_unitario"] == "10.34"
    assert sin["desglose"]["precio_unitario"] == "10.19"
    assert con["advertencias"] == sin["advertencias"]
    assert con["contraste"] == sin["contraste"]


# --- un código con «/» (pasada en navegador de la ola 2, D6) -----------------------------------

CON_BARRA = "VIA-CODO-1/2"


def test_la_precarga_de_un_codigo_con_barra_no_es_404(api: TestClient) -> None:
    """La interfaz codifica la «/» (`encodeURIComponent`: «%2F») y el servidor la recibe
    decodificada; sin `:path` la ruta no casa y respondía 404, aunque su contrato es «nunca 404».
    Guardado por la API, el código vuelve con su composición y su desperdicio."""
    nuevo = api.get(f"/v1/composicion/partidas/{CON_BARRA.replace('/', '%2F')}")
    assert nuevo.status_code == 200, nuevo.text
    assert nuevo.json()["existe"] is False
    respuesta = api.post(
        "/v1/composicion/guardar",
        json={
            **_cuerpo_desp(LIGANTE, codigo=CON_BARRA),
            "fecha": "2026-05-01",
            "condiciones": "condiciones ficticias de la prueba del código con barra",
        },
    )
    assert respuesta.status_code == 200, respuesta.text
    precarga = api.get(f"/v1/composicion/partidas/{CON_BARRA.replace('/', '%2F')}")
    assert precarga.status_code == 200, precarga.text
    assert precarga.json()["existe"] is True
    assert precarga.json()["tablas"]["materiales"] == [LIGANTE]
