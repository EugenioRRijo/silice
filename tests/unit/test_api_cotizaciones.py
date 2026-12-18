"""`/v1/cotizaciones`: leer una cotización con IA y decidir cada propuesta (capacidad A, §3.12,
ADR 18; RF-226 a RF-229, RNF-31 y RNF-32; tarea T9).

Contrato (todas con `EDITAR_HOJA`: arma o la clave de API; revisa recibe 403; `Cache-Control:
no-store` en toda respuesta; ninguna lleva costo):

- `GET /v1/cotizaciones/lectura/disponible` → 200 `{disponible, categoria, motivo, proveedor,
  modelo, envia_fuera_del_equipo, destino, formatos, topes}`.
- `POST /v1/cotizaciones/lecturas` (multipart: `texto` o `archivo`, uno solo) → 201 la lectura; 422
  sin entrada o con las dos, por el formato real del archivo, el tamaño, las páginas, un secreto o
  el costo estimado; 503 `{detalle, categoria}` sin IA, con el tope mensual alcanzado o si el
  proveedor falla.
- `GET /v1/cotizaciones/lecturas/{sesion_id}` → 200 la lectura con los estados al día; 404.
- `POST …/propuestas/{propuesta_id}/aceptar` → 201 `{observacion_id, estado, aviso_de_tasa}`; 404;
  409 si ya está decidida; 422 por `ReglaDeMercado` o `CifraInvalida`.
- `POST …/propuestas/{propuesta_id}/rechazar` → 200 `{estado}`; 404; 409.

El proveedor es SIEMPRE el guionado, inyectado en la dependencia `lectora_de_la_instalacion`: no se
llama a ninguna API. Sin inyección, la instalación de prueba tiene el asistente apagado (de
fábrica). Caso FICTICIO: carpeta en Bs con Cemento gris (MAT-001) y Arena lavada (MAT-002); hoy es
25/10/2026. La cotización es `tests/fixtures/cotizaciones/COT-001.txt` (ficticia) con su guion
`cot_001_bueno` (T5): cinco líneas válidas, todas en USD.
"""

from __future__ import annotations

import io
import json
import threading
from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from api import caso_web, dependencias
from api.errores import instalar_manejadores
from api.proteccion import proteger
from api.rutas import cotizaciones as rutas
from api.rutas import sesion
from aplicacion.cifras import MENSAJE_CIFRA
from aplicacion.listas_para_armar import declarar_moneda_de_la_carpeta
from asistente.cotizaciones.disponibilidad import Lectora
from asistente.proveedores.base import (
    ErrorDeProveedor,
    FinTurno,
    LlamadaHerramienta,
    Tarifa,
    Turno,
    Uso,
)
from asistente.proveedores.guionado import ElementoDeGuion, ProveedorGuionado, guion_desde_archivo
from asistente.registro import CapacidadIA, RegistroIA
from core import models
from core.catalog import abrir_sesion, crear_motor
from operacion import config
from operacion.base_datos import preparar_base
from tests.fixtures.esperas import Solapamiento
from tests.fixtures.hoja_versiones_api import registrar_tasa_en
from tests.fixtures.sesion_web import (
    MENSAJE_PERMISO,
    con_cuenta,
    copiar_instalacion,
    plantilla_con_cuentas,
    protegida,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
GRABACIONES = FIXTURES / "asistente" / "grabaciones" / "cotizaciones"
COT_001 = (FIXTURES / "cotizaciones" / "COT-001.txt").read_text(encoding="utf-8")
AHORA = datetime(2026, 10, 25, 9, 30)
RUTA = "/v1/cotizaciones"
#: 1 USD por millón de fichas de entrada y 2 de salida (como en las pruebas del servicio, T7).
TARIFA = Tarifa(Decimal(1), Decimal(2))
APAGADO = "El asistente esta apagado: lo activa el administrador de la instalacion."
MENSAJE_ENTRADA = (
    "Pegue el texto de la cotización o suba un archivo (PDF, PNG o JPEG): uno de los dos."
)
MENSAJE_FORMATO = (
    "El archivo no es un PDF, PNG ni JPEG; pegue el texto de la cotización o tecléela."
)
MENSAJE_FORMA = (
    "Los datos de la lectura de cotizaciones no son válidos: el código del insumo va con hasta "
    "40 caracteres, el precio como texto, la moneda es Bs o USD y la fecha va como aaaa-mm-dd."
)
MENSAJE_INESPERADO = "No se pudo leer la cotización; teclee la observación."
TOPES = {"bytes": 10 * 1024 * 1024, "paginas": 5, "caracteres": 20_000, "lineas": 60}

#: Lo que se espera de cada línea de `cot_001_bueno`: los precios como decimal con punto.
CITAS_COT_001 = [
    ("P1", 'Cabilla de 1/2"', "kg", "1.15", '• Cabilla de 1/2" $ 1,15 x kg'),
    (
        "P2",
        "Cemento asfáltico AC-20",
        "kg",
        "1.00",
        "2) Cemento asfáltico AC-20 (kilo) ..... $1,00",
    ),
]


def _aplicacion() -> FastAPI:
    aplicacion = FastAPI()
    instalar_manejadores(aplicacion)
    aplicacion.include_router(sesion.router)
    aplicacion.include_router(rutas.router)
    proteger(aplicacion)
    return aplicacion


APLICACION = _aplicacion()


def _sembrar(s) -> None:
    for codigo, descripcion, unidad in (
        ("MAT-001", "Cemento gris", "saco"),
        ("MAT-002", "Arena lavada", "m3"),
    ):
        s.add(models.Insumo(codigo=codigo, tipo="material", descripcion=descripcion, unidad=unidad))
    s.add(models.Proyecto(nombre="OBRA-01", descripcion="Vivienda ficticia"))
    s.flush()
    declarar_moneda_de_la_carpeta(s, "Bs", responsable="Ana <ana>", ahora=AHORA)
    registrar_tasa_en(s, date(2026, 10, 20), "36.50")


def _caso(ruta: Path) -> Path:
    preparar_base(ruta)
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with abrir_sesion(motor) as s:
            _sembrar(s)
            s.commit()
    finally:
        motor.dispose()
    return ruta


@pytest.fixture(scope="module")
def _plantillas(tmp_path_factory) -> dict[str, Path]:
    carpeta = tmp_path_factory.mktemp("api_cotizaciones")
    return {"instalacion": plantilla_con_cuentas(carpeta), "caso": _caso(carpeta / "caso.db")}


@pytest.fixture(autouse=True)
def caso(_plantillas: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """El caso en la carpeta de casos de la instalación: `gasto_del_mes` lo suma (RNF-32)."""
    copiar_instalacion(_plantillas["instalacion"])
    dependencias.cerrar_motores()
    caso_web.olvidar_todo()
    copia = config.carpeta_casos() / "caso.db"
    copia.parent.mkdir(parents=True, exist_ok=True)
    copia.write_bytes(_plantillas["caso"].read_bytes())
    monkeypatch.setenv(dependencias.VARIABLE_BASE, f"sqlite:///{copia.as_posix()}")
    monkeypatch.setattr(rutas, "ahora", lambda: AHORA)
    yield copia
    APLICACION.dependency_overrides.clear()
    caso_web.olvidar_todo()
    dependencias.cerrar_motores()  # en Windows un motor abierto retiene el archivo del caso


@pytest.fixture
def ana() -> tuple[TestClient, dict[str, str]]:
    navegador, ficha = con_cuenta(APLICACION, "ana")
    return navegador, protegida(ficha)


def _guion(nombre: str) -> list[ElementoDeGuion]:
    return list(guion_desde_archivo(GRABACIONES / f"{nombre}.json"))


def _con(
    guion: list[ElementoDeGuion], *, tarifa: Tarifa = TARIFA, adjuntos: bool = False
) -> ProveedorGuionado:
    """Inyecta el guionado como la lectora de la instalación y lo devuelve."""
    proveedor = ProveedorGuionado(guion, admite_adjuntos=adjuntos)
    APLICACION.dependency_overrides[rutas.lectora_de_la_instalacion] = lambda: Lectora(
        proveedor, tarifa
    )
    return proveedor


def _turno(lineas: list[dict[str, Any]], ilegibles: list[dict[str, str]] | None = None) -> Turno:
    argumentos = {"transcripcion": None, "lineas": lineas, "ilegibles": ilegibles or []}
    llamada = LlamadaHerramienta("c1", "leer_cotizacion", argumentos)
    return Turno("", (llamada,), FinTurno.HERRAMIENTAS, Uso(entrada=900, salida=700), "guion-1")


def _linea(**cambios: Any) -> dict[str, Any]:
    linea: dict[str, Any] = {
        "insumo": "Cemento gris",
        "unidad": "saco",
        "precio": "10,00",
        "moneda": "USD",
        "tasa_declarada": None,
        "fecha": "2026-10-20",
        "validez_dias": None,
        "proveedor": None,
        "iva_incluido": None,
        "flete_aparte": None,
        "condiciones": None,
        "cita": {
            "fragmento": "Cemento gris: USD 10,00 el saco",
            "fragmento_moneda": None,
            "fragmento_tasa": None,
        },
    }
    linea.update(cambios)
    return linea


def _leer(ana, *, texto: str | None = None, archivo: bytes | None = None, nombre: str = "c.pdf"):
    navegador, cabeceras = ana
    datos = {} if texto is None else {"texto": texto}
    archivos = (
        None if archivo is None else {"archivo": (nombre, archivo, "application/octet-stream")}
    )
    return navegador.post(f"{RUTA}/lecturas", data=datos, files=archivos, headers=cabeceras)


def _sin_cache(respuesta) -> None:
    assert respuesta.headers.get("cache-control") == "no-store", respuesta.headers


def _pdf(*lineas: str, paginas: int = 1) -> bytes:
    """Un PDF ficticio con capa de texto: `lineas` en la primera página."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for numero in range(paginas):
        for i, linea in enumerate(lineas if numero == 0 else ()):
            c.drawString(40, 750 - 20 * i, linea)
        c.showPage()
    c.save()
    return buf.getvalue()


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


# --- disponibilidad -----------------------------------------------------------------------------


def test_sin_ia_la_disponibilidad_dice_por_que_y_no_ofrece_formatos(ana) -> None:
    """De fábrica el asistente está apagado (RNF-31): la lectura no está disponible."""
    respuesta = ana[0].get(f"{RUTA}/lectura/disponible")
    assert respuesta.status_code == 200, respuesta.text
    _sin_cache(respuesta)
    assert respuesta.json() == {
        "disponible": False,
        "categoria": "apagado",
        "motivo": APAGADO,
        "proveedor": None,
        "modelo": None,
        "envia_fuera_del_equipo": None,
        "destino": None,
        "formatos": [],
        "topes": TOPES,
    }


def test_con_la_lectora_la_disponibilidad_dice_a_donde_va_y_que_formatos_lee(ana) -> None:
    _con([])
    respuesta = ana[0].get(f"{RUTA}/lectura/disponible")
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {
        "disponible": True,
        "categoria": None,
        "motivo": "",
        "proveedor": "guionado",
        "modelo": "guion-1",
        "envia_fuera_del_equipo": False,
        "destino": "este equipo",
        "formatos": ["texto", "pdf"],
        "topes": TOPES,
    }


def test_un_proveedor_que_lee_adjuntos_ofrece_tambien_las_imagenes(ana) -> None:
    _con([], adjuntos=True)
    cuerpo = ana[0].get(f"{RUTA}/lectura/disponible").json()
    assert cuerpo["formatos"] == ["texto", "pdf", "png", "jpeg"]


def _gastar(ruta: Path, costo: str) -> None:
    """Una sesión de «armar» de este mes con un turno de `costo` USD en el caso."""
    motor = crear_motor(f"sqlite:///{ruta.as_posix()}")
    try:
        with motor.begin() as conexion:
            registro = RegistroIA(conexion, ahora=lambda: AHORA)
            sesion_ia = registro.iniciar(
                capacidad=CapacidadIA.ARMAR,
                proyecto="OBRA-01",
                version_partida="",
                proveedor="guionado",
                modelo="guion-1",
                pedido="{}",
                topes={},
            )
            registro.turno(
                sesion_ia,
                1,
                modelo="guion-1",
                fin="fin",
                uso={"entrada": 0, "salida": 0, "cache_lectura": 0, "cache_escritura": 0},
                costo=Decimal(costo),
                texto="",
            )
    finally:
        motor.dispose()


def test_con_el_tope_mensual_alcanzado_la_lectura_no_esta_disponible_y_responde_503(
    ana, caso: Path
) -> None:
    """RNF-32: 5 USD gastados este mes en la carpeta de casos (el caso abierto está en ella)."""
    _gastar(caso, "5")
    proveedor = _con([])
    disponible = ana[0].get(f"{RUTA}/lectura/disponible").json()
    mensaje = (
        "Se alcanzó el tope mensual de gasto en lectura automática de la instalación; "
        "teclee la observación."
    )
    assert (disponible["disponible"], disponible["categoria"], disponible["motivo"]) == (
        False,
        "tope_mensual",
        mensaje,
    )
    respuesta = _leer(ana, texto=COT_001)
    assert respuesta.status_code == 503, respuesta.text
    _sin_cache(respuesta)
    assert respuesta.json() == {"detalle": mensaje, "categoria": "tope_mensual"}
    assert proveedor.recibidos == []


def test_por_debajo_del_tope_mensual_se_lee(ana, caso: Path) -> None:
    _gastar(caso, "4.99")
    _con(_guion("cot_001_bueno"))
    assert _leer(ana, texto=COT_001).status_code == 201


def test_sin_ia_la_lectura_responde_503_con_la_categoria(ana) -> None:
    respuesta = _leer(ana, texto=COT_001)
    assert respuesta.status_code == 503, respuesta.text
    assert respuesta.json() == {"detalle": APAGADO, "categoria": "apagado"}


# --- leer ---------------------------------------------------------------------------------------


def _propuesta(id_: str, insumo: str, unidad: str, precio: str, fragmento: str) -> dict[str, Any]:
    return {
        "id": id_,
        "estado": "pendiente",
        "insumo": insumo,
        "unidad": unidad,
        "precio": precio,
        "moneda": "USD",
        "tasa_declarada": None,
        "fecha": "2026-10-25",
        "validez_dias": 3,
        "proveedor": "Agregados Turbián C.A.",
        "iva_incluido": True,
        "flete_aparte": True,
        "condiciones": "a tasa BCV",
        "cita": {"fragmento": fragmento, "fragmento_moneda": None, "fragmento_tasa": None},
        "aviso_de_tasa": None,
    }


def test_leer_un_texto_deja_las_propuestas_pendientes_con_su_cita(ana) -> None:
    proveedor = _con(_guion("cot_001_bueno"))
    respuesta = _leer(ana, texto=COT_001)
    assert respuesta.status_code == 201, respuesta.text
    _sin_cache(respuesta)
    cuerpo = respuesta.json()
    assert {k: v for k, v in cuerpo.items() if k not in {"propuestas", "segundos"}} == {
        "sesion_id": 1,
        "estado": "completa",
        "motivo": "fin_del_modelo",
        "mensaje": "Lectura terminada.",
        "rechazos": [],
        "ilegibles": [],
        "rechazo_de_la_lectura": None,
    }
    assert isinstance(cuerpo["segundos"], int)
    assert [p["id"] for p in cuerpo["propuestas"]] == ["P1", "P2", "P3", "P4", "P5"]
    assert [p["precio"] for p in cuerpo["propuestas"]] == [
        "1.15",
        "1.00",
        "91.90",
        "114.35",
        "10.22",
    ]
    for esperada, dada in zip(CITAS_COT_001, cuerpo["propuestas"], strict=False):
        assert dada == _propuesta(*esperada)
    assert len(proveedor.recibidos) == 1
    assert "costo" not in respuesta.text


def test_la_lectura_se_vuelve_a_leer_igual_desde_el_registro(ana) -> None:
    _con(_guion("cot_001_bueno"))
    creada = _leer(ana, texto=COT_001).json()
    respuesta = ana[0].get(f"{RUTA}/lecturas/{creada['sesion_id']}")
    assert respuesta.status_code == 200, respuesta.text
    _sin_cache(respuesta)
    assert respuesta.json() == creada


def test_una_lectura_que_no_existe_es_404(ana) -> None:
    respuesta = ana[0].get(f"{RUTA}/lecturas/99")
    assert respuesta.status_code == 404, respuesta.text
    _sin_cache(respuesta)
    assert respuesta.json() == {"detalle": "No hay ninguna lectura de cotización n.º 99."}


def test_una_sesion_de_armar_no_es_una_lectura(ana, caso: Path) -> None:
    _gastar(caso, "0.01")
    assert ana[0].get(f"{RUTA}/lecturas/1").status_code == 404


@pytest.mark.parametrize("cuerpo", [{}, {"texto": "x", "archivo": True}])
def test_sin_entrada_o_con_las_dos_es_422(ana, cuerpo: dict[str, Any]) -> None:
    proveedor = _con([])
    respuesta = _leer(
        ana,
        texto=cuerpo.get("texto"),
        archivo=_pdf("Cemento gris: USD 10,00 el saco") if cuerpo.get("archivo") else None,
    )
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json() == {"detalle": MENSAJE_ENTRADA}
    assert proveedor.recibidos == []


@pytest.mark.parametrize(
    "datos", [b"GIF89a" + b"\x00" * 32, b"", b"texto plano", b"PK\x03\x04", b" %PDF-1.4"]
)
def test_el_tipo_del_archivo_se_mira_en_sus_bytes_y_no_en_su_nombre(ana, datos: bytes) -> None:
    proveedor = _con([])
    respuesta = _leer(ana, archivo=datos, nombre="cotizacion.pdf")
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json() == {"detalle": MENSAJE_FORMATO}
    assert proveedor.recibidos == []


def test_un_pdf_con_capa_de_texto_se_lee_en_el_equipo(ana) -> None:
    """El texto fuente es el que extrae `pdfplumber`, no el del modelo (L-IMG, §3.6)."""
    pdf = _pdf("Cemento gris: USD 10,00 el saco", "Arena lavada: precio a convenir")
    proveedor = _con([_turno([_linea()])])
    respuesta = _leer(ana, archivo=pdf)
    assert respuesta.status_code == 201, respuesta.text
    assert [p["precio"] for p in respuesta.json()["propuestas"]] == ["10.00"]
    ((_, (mensaje,), _),) = proveedor.recibidos
    assert "Cemento gris: USD 10,00 el saco" in mensaje.texto and mensaje.adjuntos == ()


def test_el_modelo_no_ve_el_catalogo_ni_la_obra_de_la_carpeta(ana) -> None:
    """RF-226: la carpeta tiene a «Cemento gris» (MAT-001), «Arena lavada» (MAT-002) y la obra
    OBRA-01; lo único que viaja al proveedor es el documento entre sus marcas (el insumo lo elige
    la persona después, a mano)."""
    texto = "Piedra picada: USD 10,00 el m3"
    linea = _linea(
        insumo="Piedra picada", unidad="m3", cita={"fragmento": texto, "fragmento_moneda": None,
                                                    "fragmento_tasa": None}
    )  # fmt: skip
    proveedor = _con([_turno([linea])])
    respuesta = _leer(ana, texto=texto)
    assert respuesta.status_code == 201, respuesta.text
    ((sistema, mensajes, herramientas),) = proveedor.recibidos
    enviado = json.dumps([sistema, [m.texto for m in mensajes], [h.esquema for h in herramientas]])
    for dato in ("MAT-001", "MAT-002", "Cemento gris", "Arena lavada", "OBRA-01", "Vivienda"):
        assert dato not in enviado, dato
    assert [m.texto.count(texto) for m in mensajes] == [1]


def test_un_pdf_de_mas_de_cinco_paginas_es_422(ana) -> None:
    proveedor = _con([])
    respuesta = _leer(ana, archivo=_pdf("Cemento gris: USD 10,00 el saco", paginas=6))
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json() == {"detalle": "El PDF pasa de 5 páginas; teclee la observación."}
    assert proveedor.recibidos == []


def test_un_archivo_de_mas_de_10_mb_es_422_sin_abrirlo(ana) -> None:
    proveedor = _con([])
    respuesta = _leer(ana, archivo=b"%PDF-1.4\n" + b"0" * (10 * 1024 * 1024))
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json() == {"detalle": "El archivo pasa de 10 MB; teclee la observación."}
    assert proveedor.recibidos == []


def test_un_pdf_danado_es_422_con_un_mensaje_fijo(ana) -> None:
    _con([])
    respuesta = _leer(ana, archivo=b"%PDF-1.4\nesto no es un pdf")
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json() == {
        "detalle": "El PDF no se pudo leer: está dañado, protegido o es demasiado largo. Pegue "
        "el texto de la cotización o tecléela."
    }


@pytest.mark.parametrize(
    "archivo", [PNG, JPEG, _pdf("", paginas=1)], ids=["png", "jpeg", "pdf_sin_capa"]
)
def test_una_imagen_o_un_pdf_sin_capa_no_va_a_un_proveedor_que_solo_lee_texto(
    ana, archivo: bytes
) -> None:
    """`PROVEEDOR_SIN_ADJUNTOS` (T6) es 422: la persona pega el texto o teclea. Un PDF sin capa de
    texto viaja como adjunto, igual que una imagen."""
    proveedor = _con([])
    respuesta = _leer(ana, archivo=archivo)
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json() == {
        "detalle": "La lectura automática configurada solo lee texto; pegue el texto de la "
        "cotización o tecléela."
    }
    assert proveedor.recibidos == []


def test_una_imagen_va_como_adjunto_a_un_proveedor_que_los_lee(ana) -> None:
    turno = Turno(
        "",
        (
            LlamadaHerramienta(
                "c1",
                "leer_cotizacion",
                {
                    "transcripcion": "Cemento gris: USD 10,00 el saco",
                    "lineas": [_linea()],
                    "ilegibles": [],
                },
            ),
        ),
        FinTurno.HERRAMIENTAS,
        Uso(entrada=900, salida=700),
        "guion-1",
    )
    proveedor = _con([turno], adjuntos=True)
    respuesta = _leer(ana, archivo=PNG, nombre="foto.png")
    assert respuesta.status_code == 201, respuesta.text
    ((_, (mensaje,), _),) = proveedor.recibidos
    assert [(a.tipo, a.datos) for a in mensaje.adjuntos] == [("image/png", PNG)]


def test_una_cotizacion_con_una_clave_no_se_envia(ana) -> None:
    proveedor = _con([])
    respuesta = _leer(ana, texto=f"Cemento gris USD 10,00\nsk-ant-api03-{'A' * 40}")
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json() == {
        "detalle": "La cotización trae algo que parece una clave; no se envía. Tecléela."
    }
    assert proveedor.recibidos == []


def test_un_texto_en_blanco_no_se_envia(ana) -> None:
    proveedor = _con([])
    respuesta = _leer(ana, texto="   \n  ")
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json() == {"detalle": "La cotización está vacía."}
    assert proveedor.recibidos == []


def test_un_texto_de_mas_de_20000_caracteres_es_422(ana) -> None:
    proveedor = _con([])
    respuesta = _leer(ana, texto="a" * 20_001)
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json() == {
        "detalle": "La cotización pasa de 20.000 caracteres; teclee la observación."
    }
    assert proveedor.recibidos == []


def test_si_la_cota_de_costo_pasa_el_tope_de_la_lectura_no_se_envia(ana) -> None:
    """Con 100 USD por millón de salida, solo las 4.096 fichas de salida cuestan 0,4096 USD: más
    que el tope de 0,10 USD por lectura (§3.11)."""
    proveedor = _con([], tarifa=Tarifa(Decimal(1), Decimal(100)))
    respuesta = _leer(ana, texto=COT_001)
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json() == {
        "detalle": "La cotización es demasiado larga para la lectura automática; tecléela."
    }
    assert proveedor.recibidos == []


@pytest.mark.parametrize("categoria", ["sin_conexion", "clave_invalida", "otro"])
def test_si_el_proveedor_falla_responde_503_con_su_categoria_y_queda_fallida(
    ana, categoria: str
) -> None:
    _con([ErrorDeProveedor(categoria, "fallo ficticio")])  # type: ignore[arg-type]
    respuesta = _leer(ana, texto=COT_001)
    assert respuesta.status_code == 503, respuesta.text
    assert respuesta.json() == {
        "detalle": "La lectura automática no respondió; teclee la cotización.",
        "categoria": categoria,
    }
    registrada = ana[0].get(f"{RUTA}/lecturas/1").json()
    assert (registrada["estado"], registrada["motivo"]) == ("fallida", "error_de_proveedor")


def test_un_fallo_del_programa_es_500_sin_traza_y_la_lectura_queda_cerrada(ana, caplog) -> None:
    """Una excepción del proveedor que no es `ErrorDeProveedor` (H5 de T7) llega a la frontera de
    errores: 500 con un mensaje fijo y la traza en el registro, nunca en el cuerpo."""
    _con([RuntimeError("detalle interno del adaptador")])
    respuesta = _leer(ana, texto=COT_001)
    assert respuesta.status_code == 500, respuesta.text
    assert respuesta.json() == {"detalle": MENSAJE_INESPERADO}
    assert "detalle interno" not in respuesta.text
    assert "detalle interno del adaptador" in caplog.text
    registrada = ana[0].get(f"{RUTA}/lecturas/1").json()
    assert (registrada["estado"], registrada["motivo"]) == ("fallida", "error_de_proveedor")


def test_un_rechazo_del_proveedor_es_una_lectura_fallida_sin_propuestas(ana) -> None:
    _con([Turno("", (), FinTurno.RECHAZO, Uso(entrada=900), "guion-1")])
    respuesta = _leer(ana, texto=COT_001)
    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert (cuerpo["estado"], cuerpo["motivo"], cuerpo["propuestas"]) == ("fallida", "rehusado", [])
    assert cuerpo["mensaje"] == "La lectura automática rechazó el pedido; teclee la cotización."


def test_una_respuesta_fuera_del_esquema_dice_por_que_y_no_propone_nada(ana) -> None:
    _con(_guion("dos_llamadas"))
    cuerpo = _leer(ana, texto=COT_001).json()
    assert (cuerpo["estado"], cuerpo["motivo"]) == ("incompleta", "esquema_invalido")
    assert cuerpo["propuestas"] == [] and cuerpo["rechazos"] == []
    assert cuerpo["rechazo_de_la_lectura"]["causa"] == "tipo_invalido"
    assert cuerpo["rechazo_de_la_lectura"]["motivo"]


def test_las_lineas_rechazadas_y_las_ilegibles_llegan_con_su_motivo(ana) -> None:
    texto = "Cemento gris: USD 10,00 el saco\nArena lavada: precio a convenir"
    malas = [
        _linea(),
        _linea(precio="12,00"),  # no está en la cita
        {"insumo": "Arena"},  # le faltan los demás campos
    ]
    ilegible = {"fragmento": "Arena lavada: precio a convenir", "motivo": "sin precio"}
    _con([_turno(malas, [ilegible])])
    cuerpo = _leer(ana, texto=texto).json()
    assert [p["id"] for p in cuerpo["propuestas"]] == ["P1"]
    assert cuerpo["rechazos"] == [
        {
            "insumo": "Cemento gris",
            "precio": "12,00",
            "fragmento": "Cemento gris: USD 10,00 el saco",
            "causa": "numero_ausente_de_la_cita",
            "motivo": cuerpo["rechazos"][0]["motivo"],
        },
        {
            "insumo": "Arena",
            "precio": None,
            "fragmento": None,
            "causa": "campo_faltante",
            "motivo": cuerpo["rechazos"][1]["motivo"],
        },
    ]
    assert all(r["motivo"] for r in cuerpo["rechazos"])
    assert cuerpo["ilegibles"] == [ilegible]


def test_el_aviso_de_la_tasa_aparece_al_mostrar_la_lectura(ana) -> None:
    """RF-228: declara 40,00 Bs/USD; la del BCV del 20/10/2026 es 36,50 (|40 − 36,5| / 36,5 ≈
    9,6 % > 1 %)."""
    texto = "Cemento gris: USD 10,00 el saco\nTasa del día: 40,00 Bs por dólar"
    linea = _linea(
        tasa_declarada="40,00",
        cita={
            "fragmento": "Cemento gris: USD 10,00 el saco",
            "fragmento_moneda": None,
            "fragmento_tasa": "Tasa del día: 40,00 Bs por dólar",
        },
    )
    _con([_turno([linea])])
    (propuesta,) = _leer(ana, texto=texto).json()["propuestas"]
    assert propuesta["tasa_declarada"] == "40.00"
    assert propuesta["aviso_de_tasa"] == (
        "La cotización declara 40,00 Bs/USD; la del BCV del 20/10/2026 es 36,50. Sílice usa la "
        "del BCV."
    )


# --- aceptar y rechazar -------------------------------------------------------------------------


def _leida(ana) -> int:
    _con(_guion("cot_001_bueno"))
    respuesta = _leer(ana, texto=COT_001)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()["sesion_id"]


def _aceptar(ana, sesion_id: int, propuesta: str, **cambios: Any):
    navegador, cabeceras = ana
    cuerpo = {
        "codigo": "MAT-001",
        "precio": "10,22",
        "moneda": "USD",
        "fecha": "2026-10-25",
        "nota": None,
        **cambios,
    }
    return navegador.post(
        f"{RUTA}/lecturas/{sesion_id}/propuestas/{propuesta}/aceptar",
        json=cuerpo,
        headers=cabeceras,
    )


def _rechazar(ana, sesion_id: int, propuesta: str):
    navegador, cabeceras = ana
    return navegador.post(
        f"{RUTA}/lecturas/{sesion_id}/propuestas/{propuesta}/rechazar", headers=cabeceras
    )


def _estados(ana, sesion_id: int) -> dict[str, str]:
    cuerpo = ana[0].get(f"{RUTA}/lecturas/{sesion_id}").json()
    return {p["id"]: p["estado"] for p in cuerpo["propuestas"]}


def test_la_lectura_anota_quien_la_pidio_en_su_pedido(ana, caso: Path) -> None:
    sesion_id = _leida(ana)  # la pide Ana
    motor = crear_motor(f"sqlite:///{caso.as_posix()}")
    try:
        with motor.connect() as conexion:
            (pedido,) = conexion.exec_driver_sql(
                "SELECT pedido FROM ia_sesiones WHERE id = ?", (sesion_id,)
            ).one()
    finally:
        motor.dispose()
    # Dentro del `pedido` JSON de la sesión (sin columna nueva). El GET de la lectura no se filtra
    # por usuario: el estudio de mercado es compartido por el caso.
    assert json.loads(pedido)["pedida_por"] == "Ana <ana>"


def _observaciones_del_estudio(caso: Path) -> int:
    motor = crear_motor(f"sqlite:///{caso.as_posix()}")
    try:
        with motor.connect() as conexion:
            return conexion.exec_driver_sql("SELECT count(*) FROM mp_observacion").scalar_one()
    finally:
        motor.dispose()


def test_ni_leer_ni_rechazar_escriben_en_el_estudio_y_aceptar_escribe_una_sola_fila(
    ana, caso: Path
) -> None:
    """RF-226 y RF-229: las cinco propuestas de la lectura quedan pendientes y el estudio de
    mercado sigue vacío; rechazar tampoco escribe; aceptar una deja una fila y solo esa."""
    sesion_id = _leida(ana)
    assert set(_estados(ana, sesion_id).values()) == {"pendiente"}
    assert _observaciones_del_estudio(caso) == 0
    assert _rechazar(ana, sesion_id, "P1").status_code == 200
    assert _observaciones_del_estudio(caso) == 0
    assert _aceptar(ana, sesion_id, "P5").status_code == 201
    assert _observaciones_del_estudio(caso) == 1
    assert _estados(ana, sesion_id) == {
        "P1": "rechazada",
        "P2": "pendiente",
        "P3": "pendiente",
        "P4": "pendiente",
        "P5": "aceptada",
    }


def test_aceptar_tal_cual_registra_la_observacion_y_marca_aceptada(ana) -> None:
    sesion_id = _leida(ana)
    respuesta = _aceptar(ana, sesion_id, "P5")
    assert respuesta.status_code == 201, respuesta.text
    _sin_cache(respuesta)
    cuerpo = respuesta.json()
    assert set(cuerpo) == {"observacion_id", "estado", "aviso_de_tasa"}
    assert isinstance(cuerpo["observacion_id"], int)
    assert (cuerpo["estado"], cuerpo["aviso_de_tasa"]) == ("aceptada", None)
    assert _estados(ana, sesion_id)["P5"] == "aceptada"


def test_aceptar_con_otro_precio_marca_editada(ana) -> None:
    sesion_id = _leida(ana)
    respuesta = _aceptar(ana, sesion_id, "P5", precio="11,00")
    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["estado"] == "editada"


def test_aceptar_dos_veces_es_409_y_deja_una_sola_observacion(ana) -> None:
    sesion_id = _leida(ana)
    primera = _aceptar(ana, sesion_id, "P5")
    assert primera.status_code == 201, primera.text
    segunda = _aceptar(ana, sesion_id, "P5")
    assert segunda.status_code == 409, segunda.text
    _sin_cache(segunda)
    assert segunda.json() == {
        "detalle": f"La propuesta P5 de la lectura de cotización n.º {sesion_id} ya está aceptada."
    }


def test_aceptar_una_propuesta_que_no_existe_es_404(ana) -> None:
    sesion_id = _leida(ana)
    respuesta = _aceptar(ana, sesion_id, "P9")
    assert respuesta.status_code == 404, respuesta.text
    # H3 de la revisión de T9: el mensaje no repite el id que llegó de fuera.
    assert respuesta.json() == {
        "detalle": f"No hay esa propuesta en la lectura de cotización n.º {sesion_id}."
    }
    assert _rechazar(ana, 77, "P1").status_code == 404


@pytest.mark.parametrize("accion", [_aceptar, _rechazar], ids=["aceptar", "rechazar"])
def test_el_404_de_una_propuesta_no_repite_el_id_que_llego(ana, accion) -> None:
    sesion_id = _leida(ana)
    hostil = "<b>P9&x"  # 7 caracteres: cabe en el id, y no es una propuesta
    respuesta = accion(ana, sesion_id, hostil)
    assert respuesta.status_code == 404, respuesta.text
    assert respuesta.json()["detalle"].startswith("No hay esa propuesta")  # llegó a la regla
    assert "<b>" not in respuesta.text and "P9" not in respuesta.text


@pytest.mark.parametrize(
    ("cambios", "detalle"),
    [
        ({"precio": "1,250.00"}, MENSAJE_CIFRA),
        ({"fecha": "2026-10-26"}, None),
    ],
    ids=["cifra_invalida", "fecha_futura"],
)
def test_aceptar_con_una_regla_del_estudio_de_mercado_rota_es_422_y_no_decide(
    ana, cambios: dict[str, str], detalle: str | None
) -> None:
    sesion_id = _leida(ana)
    respuesta = _aceptar(ana, sesion_id, "P5", **cambios)
    assert respuesta.status_code == 422, respuesta.text
    if detalle is not None:
        assert respuesta.json() == {"detalle": detalle}
    assert _estados(ana, sesion_id)["P5"] == "pendiente"


def test_aceptar_con_un_insumo_que_no_esta_en_la_carpeta_es_404(ana) -> None:
    sesion_id = _leida(ana)
    respuesta = _aceptar(ana, sesion_id, "P5", codigo="NO-EXISTE")
    assert respuesta.status_code == 404, respuesta.text
    assert _estados(ana, sesion_id)["P5"] == "pendiente"


@pytest.mark.parametrize(
    "cambios",
    [{"moneda": "EUR"}, {"fecha": "25/10/2026"}, {"codigo": "X" * 41}, {"precio": 10.22}],
)
def test_un_cuerpo_mal_formado_es_422_sin_eco(ana, cambios: dict[str, Any]) -> None:
    sesion_id = _leida(ana)
    respuesta = _aceptar(ana, sesion_id, "P5", **cambios)
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json() == {"detalle": MENSAJE_FORMA}


def test_el_aviso_de_la_tasa_vuelve_al_aceptar(ana) -> None:
    texto = "Cemento gris: USD 10,00 el saco\nTasa del día: 40,00 Bs por dólar"
    linea = _linea(
        tasa_declarada="40,00",
        cita={
            "fragmento": "Cemento gris: USD 10,00 el saco",
            "fragmento_moneda": None,
            "fragmento_tasa": "Tasa del día: 40,00 Bs por dólar",
        },
    )
    _con([_turno([linea])])
    sesion_id = _leer(ana, texto=texto).json()["sesion_id"]
    respuesta = _aceptar(ana, sesion_id, "P1", precio="10,00", fecha="2026-10-20")
    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["aviso_de_tasa"] == (
        "La cotización declara 40,00 Bs/USD; la del BCV del 20/10/2026 es 36,50. Sílice usa la "
        "del BCV."
    )


def test_rechazar_marca_rechazada_y_dos_veces_es_409(ana) -> None:
    sesion_id = _leida(ana)
    respuesta = _rechazar(ana, sesion_id, "P1")
    assert respuesta.status_code == 200, respuesta.text
    _sin_cache(respuesta)
    assert respuesta.json() == {"estado": "rechazada"}
    assert _estados(ana, sesion_id)["P1"] == "rechazada"
    assert _rechazar(ana, sesion_id, "P1").status_code == 409
    assert _aceptar(ana, sesion_id, "P1").status_code == 409


def test_dos_aceptaciones_a_la_vez_dan_201_y_409_y_una_sola_observacion(
    ana, caso: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """H2 de la revisión de T8 (§3.8): aceptar usa la sesión de escritura (`BEGIN IMMEDIATE`)
    sobre el archivo del caso. Tras leer la propuesta, cada aceptación entra en un `Solapamiento`
    que espera a la otra. Con `BEGIN IMMEDIATE` la otra queda bloqueada antes de leer: la primera
    agota el plazo, anota y confirma; la segunda lee la propuesta ya aceptada y responde 409. Con
    la sesión diferida las dos leerían «pendiente», coincidirían en el acto y SQLite rechazaría la
    escritura de la segunda (`SQLITE_BUSY_SNAPSHOT`): un 503 y no el 409."""
    from aplicacion import cotizaciones as logica

    sesion_id = _leida(ana)
    original = logica._linea_pendiente
    tras_leer = Solapamiento(plazo_s=2.0)

    def leida_y_solapada(*args: Any, **kwargs: Any) -> dict[str, Any]:
        linea = original(*args, **kwargs)
        with tras_leer:
            return linea

    monkeypatch.setattr(logica, "_linea_pendiente", leida_y_solapada)
    codigos: list[int] = []

    def aceptar() -> None:
        codigos.append(_aceptar(ana, sesion_id, "P5").status_code)

    hilos = [threading.Thread(target=aceptar) for _ in range(2)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(30)
    assert sorted(codigos) == [201, 409]
    assert not tras_leer.coincidieron  # la segunda nunca leyó «pendiente» a la vez
    motor = crear_motor(f"sqlite:///{caso.as_posix()}")
    try:
        with motor.connect() as conexion:
            cuantas = conexion.exec_driver_sql("SELECT count(*) FROM mp_observacion").scalar()
    finally:
        motor.dispose()
    assert cuantas == 1


# --- acceso -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("metodo", "ruta"),
    [
        ("get", f"{RUTA}/lectura/disponible"),
        ("post", f"{RUTA}/lecturas"),
        ("get", f"{RUTA}/lecturas/1"),
        ("post", f"{RUTA}/lecturas/1/propuestas/P1/aceptar"),
        ("post", f"{RUTA}/lecturas/1/propuestas/P1/rechazar"),
    ],
)
def test_quien_revisa_no_lee_ni_decide_cotizaciones(metodo: str, ruta: str) -> None:
    navegador, ficha = con_cuenta(APLICACION, "rita")
    respuesta = getattr(navegador, metodo)(ruta, headers=protegida(ficha))
    assert respuesta.status_code == 403, respuesta.text
    assert respuesta.json() == {"detalle": MENSAJE_PERMISO}


def test_sin_la_comprobacion_anti_csrf_no_se_lee(ana) -> None:
    proveedor = _con(_guion("cot_001_bueno"))
    navegador, _ = ana
    respuesta = navegador.post(f"{RUTA}/lecturas", data={"texto": COT_001})
    assert respuesta.status_code == 403, respuesta.text
    assert proveedor.recibidos == []


def test_la_respuesta_no_lleva_costo_ni_el_texto_enviado(ana) -> None:
    _con(_guion("cot_001_bueno"))
    cuerpo = _leer(ana, texto=COT_001).json()
    plano = json.dumps(cuerpo, ensure_ascii=False)
    assert "costo" not in plano and "Quedo atento" not in plano
