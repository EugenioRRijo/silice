"""El manifiesto de la medición de las capacidades A y B: la lista única del diseño de la corrida
(§4; protocolo §3.6 y §4.6; RF-232 y RF-233; T11 de A y T10 de B).

Lleva, cada uno con su SHA-256 (el mismo en Windows y Linux: `huella_lf` en los archivos de texto
del repositorio y `huella_de_caso` en las cotizaciones del banco, la misma huella que comprueba
`CasoConstruido.cargar`: los bytes tal cual para PDF e imágenes y LF solo para `.txt`):

- el banco (las cotizaciones del índice) y la clave (su verdad), cada uno como la huella de la lista
  `nombre:huella` de sus archivos, ordenada; más el índice y, por cotización, su huella (`casos`),
  que es la que exige `CasoConstruido.cargar` para un banco fuera de las fixtures;
- la línea base;
- las instrucciones al modelo (`asistente/cotizaciones/instrucciones.txt`);
- el validador: `asistente/cotizaciones/validacion.py` y `aplicacion/cifras.py`;
- las grabaciones (`grabaciones.jsonl` de la carpeta de la corrida; nulo si todavía no hay);
- `asistente/precios_ia.json`;
- el nombre exacto del modelo, el nivel de razonamiento y la temperatura;
- desde el peldaño 3 (F2), como en B: el esquema de la herramienta de lectura (lo que el modelo
  recibe) y lo que arma el cuerpo que sale: el adaptador `asistente/proveedores/gemini.py`, la
  guarda `asistente/cotizaciones/guarda_de_casos.py`, el servicio de lectura
  `asistente/cotizaciones/servicio.py` y, desde `963cdbae` (R1 de la revisión de #252 y #253),
  `asistente/esquema_gemini.py`, que quita los topes del esquema y los escribe en la `description`;
  y, desde que la medición trata un PDF como el producto (2026-12-25), la entrada
  `asistente/cotizaciones/entrada.py`, que decide si sale el texto o el archivo, y el lector
  `adapters/hoja_empresa/pdf.py`, que saca ese texto.

El `sha256` global es el de todo lo anterior en forma canónica (`huella_del_manifiesto`): si cambia
cualquier cosa, cambia. Es el sello que `BancoSellado.abrir` recibe de fuera del banco (T12).
No consulta el reloj: mismas entradas, mismo diccionario. Un archivo del índice que no está en el
disco (el banco de desarrollo no versiona los PDF ni las PNG) se nombra en `archivos_que_faltan`.

**El de B** (`manifiesto_de_b`) lleva lo mismo con lo propio de B: los libros `LIB-nn.xlsx` del
banco de sentido (`banco_sentido.generar_banco`; el índice nombra sus vistas y el libro va al lado,
con su huella en `casos`), la clave (`clave.json`), la línea base `linea_base_sentido.py`, las
instrucciones (el texto de `asistente.sentido.revisor.INSTRUCCIONES`, que no vive en un archivo
propio) y el validador `asistente/sentido/validacion.py` con `aplicacion/cifras.py`, que lo lee;
y, desde la revisión de seguridad de T10 (G6), los esquemas de sus dos herramientas (lo que el
modelo recibe como funciones) y lo que arma el cuerpo que sale: el adaptador
`asistente/proveedores/gemini.py`, la guarda `asistente/cotizaciones/guarda_de_casos.py`, el
revisor `asistente/sentido/revisor.py` (G9) y `asistente/esquema_gemini.py` (R1, como en A).
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Final

from asistente.cotizaciones.huella import huella_de_caso, huella_del_manifiesto
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA
from asistente.proveedores.base import EsquemaHerramienta, a_json
from asistente.sentido.revisor import HERRAMIENTAS as HERRAMIENTAS_DE_SENTIDO
from asistente.sentido.revisor import INSTRUCCIONES as INSTRUCCIONES_DE_SENTIDO
from scripts.medicion_ia import huella_lf, leer_json

__all__ = ["ARCHIVOS_DE_A", "manifiesto_de_a", "manifiesto_de_b"]

RAIZ: Final = Path(__file__).resolve().parents[2]
_VALIDADOR: Final = ("asistente/cotizaciones/validacion.py", "aplicacion/cifras.py")
_VALIDADOR_DE_B: Final = ("asistente/sentido/validacion.py", "aplicacion/cifras.py")
#: El módulo que arma el esquema que sale (los topes, a la `description`; R1): lo comparten A y B.
_ESQUEMA_QUE_SALE: Final = "asistente/esquema_gemini.py"
#: Lo que arma y guarda el cuerpo que sale en A (F2 del peldaño 3): el adaptador, la guarda de D2,
#: el servicio de lectura, que arma el pedido, el esquema que sale y, de un PDF, la entrada, que
#: elige entre su texto y el archivo, y el lector que saca ese texto.
_ADAPTADOR_DE_A: Final = (
    "asistente/proveedores/gemini.py",
    "asistente/cotizaciones/guarda_de_casos.py",
    "asistente/cotizaciones/servicio.py",
    _ESQUEMA_QUE_SALE,
    "asistente/cotizaciones/entrada.py",
    "adapters/hoja_empresa/pdf.py",
)
_LINEA_BASE_DE_A: Final = "scripts/medicion_ia/linea_base_cotizaciones.py"
_INSTRUCCIONES_DE_A: Final = "asistente/cotizaciones/instrucciones.txt"
_PRECIOS: Final = "asistente/precios_ia.json"
#: Cada archivo del repositorio que sella el manifiesto de A (una sola lista: la usan también las
#: pruebas que arman un repositorio de mentira).
ARCHIVOS_DE_A: Final = (
    _LINEA_BASE_DE_A, _INSTRUCCIONES_DE_A, *_VALIDADOR, _PRECIOS, *_ADAPTADOR_DE_A,
)  # fmt: skip
#: Lo que arma y guarda el cuerpo que sale (G9): el adaptador, la guarda de D2, el revisor y el
#: esquema que sale (R1).
_ADAPTADOR_DE_B: Final = (
    "asistente/proveedores/gemini.py",
    "asistente/cotizaciones/guarda_de_casos.py",
    "asistente/sentido/revisor.py",
    _ESQUEMA_QUE_SALE,
)


def _de_la_lista(huellas: Mapping[str, str]) -> str:
    """La huella de una lista de archivos: sus líneas `nombre:huella`, ordenadas por nombre."""
    lista = "\n".join(f"{nombre}:{huella}" for nombre, huella in sorted(huellas.items()))
    return hashlib.sha256(lista.encode("utf-8")).hexdigest()


def _de_las_herramientas(herramientas: Iterable[EsquemaHerramienta]) -> str:
    """La huella de los esquemas que recibe el modelo como herramientas (G6)."""
    esquemas = [
        {"nombre": h.nombre, "descripcion": h.descripcion, "esquema": dict(h.esquema)}
        for h in herramientas
    ]
    return hashlib.sha256(a_json(esquemas).encode("utf-8")).hexdigest()


def manifiesto_de_a(
    banco: Path,
    grabaciones: Path | None,
    *,
    modelo: str,
    razonamiento: str,
    temperatura: float | int | str,
    raiz: Path = RAIZ,
) -> dict[str, object]:
    """El manifiesto de la medición de A sobre `banco`, con las `grabaciones` de la corrida."""
    indice = Path(banco) / "indice.json"
    cotizaciones = leer_json(indice).get("cotizaciones", [])
    del_banco: dict[str, str] = {}
    de_la_clave: dict[str, str] = {}
    faltan: list[str] = []
    for entrada in cotizaciones:
        archivo = Path(banco) / entrada["archivo"]
        if archivo.is_file():
            del_banco[entrada["archivo"]] = huella_de_caso(archivo.read_bytes(), archivo.suffix)
        else:
            faltan.append(entrada["archivo"])
        verdad = Path(banco) / entrada["verdad"]
        de_la_clave[entrada["verdad"]] = huella_lf(verdad)
    contenido: dict[str, object] = {
        "capacidad": "A",
        "modelo": modelo,
        "razonamiento": razonamiento,
        "temperatura": temperatura,
        "sha256_indice": huella_lf(indice),
        "sha256_banco": _de_la_lista(del_banco),
        "sha256_clave": _de_la_lista(de_la_clave),
        "casos": dict(sorted(del_banco.items())),
        "archivos_que_faltan": sorted(faltan),
        "sha256_linea_base": huella_lf(raiz / _LINEA_BASE_DE_A),
        "sha256_instrucciones": huella_lf(raiz / _INSTRUCCIONES_DE_A),
        "sha256_validador": {ruta: huella_lf(raiz / ruta) for ruta in _VALIDADOR},
        "sha256_grabaciones": (
            huella_lf(grabaciones) if grabaciones is not None and grabaciones.is_file() else None
        ),
        "sha256_precios": huella_lf(raiz / _PRECIOS),
        "sha256_herramientas": _de_las_herramientas((HERRAMIENTA_DE_LECTURA,)),
        "sha256_adaptador": {ruta: huella_lf(raiz / ruta) for ruta in _ADAPTADOR_DE_A},
    }
    return _sellado(contenido)


def _sellado(contenido: dict[str, object]) -> dict[str, object]:
    """El manifiesto con su sello: el que exige `BancoSellado.abrir` (una sola regla,
    `huella_del_manifiesto`)."""
    return {**contenido, "sha256": huella_del_manifiesto(contenido)}


def manifiesto_de_b(
    banco: Path,
    grabaciones: Path | None,
    *,
    modelo: str,
    razonamiento: str,
    temperatura: float | int | str,
    raiz: Path = RAIZ,
) -> dict[str, object]:
    """El manifiesto de la medición de B sobre `banco` (el de sentido, con sus `.xlsx`), con las
    `grabaciones` de la corrida."""
    indice = Path(banco) / "indice.json"
    datos = leer_json(indice)
    del_banco: dict[str, str] = {}
    faltan: list[str] = []
    for entrada in datos.get("libros", []):
        nombre = f"{entrada['id']}.xlsx"
        archivo = Path(banco) / nombre
        if archivo.is_file():
            del_banco[nombre] = huella_de_caso(archivo.read_bytes(), archivo.suffix)
        else:
            faltan.append(nombre)
    contenido: dict[str, object] = {
        "capacidad": "B",
        "modelo": modelo,
        "razonamiento": razonamiento,
        "temperatura": temperatura,
        "sha256_indice": huella_lf(indice),
        "sha256_banco": _de_la_lista(del_banco),
        "sha256_clave": huella_lf(Path(banco) / str(datos.get("clave", "clave.json"))),
        "casos": dict(sorted(del_banco.items())),
        "archivos_que_faltan": sorted(faltan),
        "sha256_linea_base": huella_lf(raiz / "scripts/medicion_ia/linea_base_sentido.py"),
        "sha256_instrucciones": hashlib.sha256(
            INSTRUCCIONES_DE_SENTIDO.encode("utf-8")
        ).hexdigest(),
        "sha256_validador": {ruta: huella_lf(raiz / ruta) for ruta in _VALIDADOR_DE_B},
        "sha256_grabaciones": (
            huella_lf(grabaciones) if grabaciones is not None and grabaciones.is_file() else None
        ),
        "sha256_precios": huella_lf(raiz / _PRECIOS),
        "sha256_herramientas": _de_las_herramientas(HERRAMIENTAS_DE_SENTIDO),
        "sha256_adaptador": {ruta: huella_lf(raiz / ruta) for ruta in _ADAPTADOR_DE_B},
    }
    return _sellado(contenido)
