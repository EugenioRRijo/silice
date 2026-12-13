"""El producto no puede tomar la ruta de la medición (capacidad A, §3.13, nota del 2026-12-13; T11).

`asistente/cotizaciones/casos_construidos.py` salta la tabla de D2 para los casos construidos de la
medición. Si la API, la capa de aplicación o el servicio de lectura lo importaran, una cotización de
la empresa podría salir a la nube aunque D2 sea «No». La guardia lee las importaciones de cada
archivo con el mismo analizador de las demás reglas (`tests/fixtures/arquitectura.py`).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.fixtures.arquitectura import RAIZ, archivos, importaciones, ruta

MODULO = "asistente.cotizaciones.casos_construidos"


def _importa_el_modulo(archivo: Path) -> bool:
    """Cualquier forma de importarlo: `import a.b.c`, `from a.b import c`, `from a.b.c import x`."""
    return any(n == MODULO or n.startswith(f"{MODULO}.") for n in importaciones(archivo))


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
