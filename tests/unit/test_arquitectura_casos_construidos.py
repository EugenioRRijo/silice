"""El producto no puede tomar la ruta de la medición (capacidad A, §3.13, nota del 2026-12-13; T11).

`asistente/cotizaciones/casos_construidos.py` salta la tabla de D2 para los casos construidos de la
medición. Si la API, la capa de aplicación o el servicio de lectura lo importaran, una cotización de
la empresa podría salir a la nube aunque D2 sea «No». La guardia lee las importaciones de cada
archivo con el mismo analizador de las demás reglas (`tests/fixtures/arquitectura.py`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.fixtures.arquitectura import (
    RAIZ,
    archivos,
    importaciones,
    llamadas_con_argumento,
    ruta,
)

MODULO = "asistente.cotizaciones.casos_construidos"


def _importa_el_modulo(archivo: Path, paquete: str | None = None) -> bool:
    """Cualquier forma de importarlo: `import a.b.c`, `from a.b import c`, `from a.b.c import x` y
    las relativas (`from .c import x`, `from . import c`), cuyo `paquete` sale de la ruta."""
    return any(
        n == MODULO or n.startswith(f"{MODULO}.") for n in importaciones(archivo, paquete=paquete)
    )


def _servicios_del_asistente() -> list[Path]:
    return sorted(a for a in archivos("asistente") if a.name.startswith("servicio"))


def _vigilados() -> list[Path]:
    return [*archivos("api"), *archivos("aplicacion"), *_servicios_del_asistente()]


def test_la_guardia_ve_la_api_la_aplicacion_y_los_servicios_de_lectura():
    vistos = {ruta(a) for a in _vigilados()}
    assert "api/main.py" in vistos
    assert "aplicacion/cotizaciones.py" in vistos
    assert "asistente/cotizaciones/servicio.py" in vistos
    assert (RAIZ / "asistente" / "cotizaciones" / "casos_construidos.py").is_file()


@pytest.mark.parametrize("archivo", _vigilados(), ids=ruta)
def test_el_producto_no_importa_los_casos_construidos(archivo: Path):
    assert not _importa_el_modulo(archivo), ruta(archivo)


@pytest.mark.parametrize(
    "fuente",
    [
        "import asistente.cotizaciones.casos_construidos",
        "from asistente.cotizaciones import casos_construidos",
        "from asistente.cotizaciones.casos_construidos import preparar_envio_de_caso",
        "def f():\n    from asistente.cotizaciones.casos_construidos import CasoConstruido\n",
    ],
)
def test_la_guardia_muerde_cada_forma_de_importar_los_casos(tmp_path: Path, fuente: str):
    archivo = tmp_path / "servicio_malo.py"
    archivo.write_text(fuente, encoding="utf-8")
    assert _importa_el_modulo(archivo)


@pytest.mark.parametrize(
    "fuente",
    [
        "from asistente.cotizaciones.envio import preparar_envio",
        "from asistente.cotizaciones import servicio",
        "import asistente.cotizaciones.casos",  # otro módulo, de nombre parecido
    ],
)
def test_la_guardia_no_confunde_otros_modulos_con_los_casos(tmp_path: Path, fuente: str):
    archivo = tmp_path / "servicio_bueno.py"
    archivo.write_text(fuente, encoding="utf-8")
    assert not _importa_el_modulo(archivo)


@pytest.mark.parametrize(
    "fuente",
    [
        "from .casos_construidos import CasoConstruido",
        "from . import casos_construidos",
        "from .casos_construidos import (\n    preparar_envio_de_caso,\n)",
    ],
)
def test_la_guardia_muerde_las_importaciones_relativas_de_los_casos(tmp_path: Path, fuente: str):
    archivo = tmp_path / "servicio_malo.py"
    archivo.write_text(fuente, encoding="utf-8")
    # El archivo vive en `asistente/cotizaciones/`: sus puntos se resuelven contra ese paquete.
    assert _importa_el_modulo(archivo, paquete="asistente.cotizaciones")


def test_una_relativa_a_otro_modulo_no_se_confunde_con_los_casos(tmp_path: Path):
    archivo = tmp_path / "servicio_bueno.py"
    archivo.write_text("from .envio import preparar_envio\nfrom . import servicio\n", "utf-8")
    assert not _importa_el_modulo(archivo, paquete="asistente.cotizaciones")


def test_una_relativa_de_dos_puntos_se_resuelve_un_paquete_arriba(tmp_path: Path):
    archivo = tmp_path / "x.py"
    archivo.write_text("from ..cotizaciones.casos_construidos import CasoConstruido\n", "utf-8")
    assert _importa_el_modulo(archivo, paquete="asistente.otro")


# --- la preparación del envío no se puede reemplazar desde el producto ---------------------------

_LLAMADAS_CON_PREPARAR = ("leer_cotizacion", "armar_pedido")
_DONDE_SE_PUEDE = "asistente/cotizaciones/servicio.py"


def _con_preparar(archivo: Path) -> list[int]:
    return sorted(
        n
        for nombre in _LLAMADAS_CON_PREPARAR
        for n in llamadas_con_argumento(archivo, nombre, "preparar")
    )


def _del_producto() -> list[Path]:
    return [
        a
        for paquete in ("api", "aplicacion", "asistente")
        for a in archivos(paquete)
        if ruta(a) != _DONDE_SE_PUEDE
    ]


def test_la_guardia_de_preparar_ve_el_servicio_y_el_resto_del_producto():
    vistos = {ruta(a) for a in _del_producto()}
    assert "api/main.py" in vistos
    assert "aplicacion/cotizaciones.py" in vistos
    assert "asistente/cotizaciones/casos_construidos.py" in vistos
    assert _DONDE_SE_PUEDE not in vistos
    # El único lugar donde el servicio usa `preparar=` es el suyo: la guardia sí lo ve ahí.
    assert _con_preparar(RAIZ / _DONDE_SE_PUEDE) != []


@pytest.mark.parametrize("archivo", _del_producto(), ids=ruta)
def test_el_producto_no_reemplaza_la_preparacion_del_envio(archivo: Path):
    assert _con_preparar(archivo) == [], ruta(archivo)


@pytest.mark.parametrize(
    ("fuente", "lineas"),
    [
        ("leer_cotizacion(documento, proveedor, preparar=otra)\n", [1]),
        ("servicio.armar_pedido(documento, preparar=otra)\n", [1]),
        ("x = 1\nleer_cotizacion(a, b, nombres=n,\n    preparar=otra)\n", [2]),
        ("leer_cotizacion(documento, proveedor, **{'preparar': otra})\n", [1]),  # sin nombrarlo
    ],
)
def test_la_guardia_de_preparar_muerde_la_llamada_con_el_argumento(
    tmp_path: Path, fuente: str, lineas: list[int]
):
    archivo = tmp_path / "malo.py"
    archivo.write_text(fuente, encoding="utf-8")
    assert _con_preparar(archivo) == lineas


@pytest.mark.parametrize(
    "fuente",
    [
        "leer_cotizacion(documento, proveedor)\n",
        "otra_funcion(documento, preparar=algo)\n",  # otro nombre: no es la del servicio
        "def leer_cotizacion(documento, preparar=None): ...\n",  # una definición no es una llamada
    ],
)
def test_la_guardia_de_preparar_no_confunde_otras_llamadas(tmp_path: Path, fuente: str):
    archivo = tmp_path / "bueno.py"
    archivo.write_text(fuente, encoding="utf-8")
    assert _con_preparar(archivo) == []
