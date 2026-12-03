"""Rutas de cómputo por dominio (UC-01): un adaptador extrae `ItemComputo` de un archivo de
muestra.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from api.acceso import EDITAR
from api.archivos import guardar_subida
from api.esquemas import ItemComputoRespuesta
from aplicacion.computo_csv import a_la_forma_de_siempre
from core.contracts import AdaptadorDominio, Dominio, ItemComputo

router = APIRouter(tags=["computos"])

_EXTENSION_IFC = ".ifc"
#: El 422 de unos `codigos` que no son el mapeo: fijo, no repite lo enviado ni el error de `json`.
MENSAJE_CODIGOS = (
    "'codigos' debe ser un objeto JSON que asocie cada tipo de elemento a su codigo de partida, "
    "los dos como texto."
)


def _mapeo_de_codigos(texto: str | None) -> dict[str, str] | None:
    """El mapeo `codigos` del formulario, o `None` si no vino. Un numero, un booleano, una lista,
    `null` o un objeto con valores que no son texto no son el mapeo: antes llegaban al adaptador,
    cuyo `dict(...)` lanzaba `TypeError` (500)."""
    if texto is None:
        return None
    try:
        mapeo = json.loads(texto)
    except json.JSONDecodeError:
        mapeo = None
    if not isinstance(mapeo, dict) or not all(
        isinstance(clave, str) and isinstance(valor, str) for clave, valor in mapeo.items()
    ):
        raise HTTPException(status_code=422, detail=MENSAJE_CODIGOS)
    return mapeo


def _adaptador(
    dominio: str, codigos: dict[str, str] | None, nombre_archivo: str | None = None
) -> AdaptadorDominio:
    """El adaptador del dominio pedido.

    El civil acepta dos entradas, decididas por la extension del archivo subido (seccion 7 de la
    spec de F.1): `.ifc` (compuerta G1, `Pset_APU` ya trae el codigo de partida, no hace falta
    `codigos`) o tabular (CSV, exige el mapeo `codigos` de tipo de elemento a codigo_partida).
    """
    if dominio == Dominio.CIVIL:
        if (nombre_archivo or "").lower().endswith(_EXTENSION_IFC):
            try:
                from adapters.civil.ifc import AdaptadorCivilIFC
            except ImportError as exc:
                raise HTTPException(
                    status_code=400,
                    detail="no se pudo leer el archivo .ifc: instala el extra civil (ifcopenshell)",
                ) from exc

            return AdaptadorCivilIFC()
        if codigos is None:
            raise ValueError(
                "el dominio civil exige 'codigos' (mapeo de tipo de elemento a codigo_partida) "
                "cuando el archivo no es .ifc"
            )
        from adapters.civil.tabular import AdaptadorCivilTabular

        return AdaptadorCivilTabular(codigos)
    if dominio == Dominio.TELECOM:
        from adapters.telecom.adaptador import AdaptadorTelecom

        return AdaptadorTelecom()
    if dominio == Dominio.INDUSTRIAL:
        from adapters.industrial.adaptador import AdaptadorIndustrial

        return AdaptadorIndustrial()
    if dominio == Dominio.SISTEMAS:
        from adapters.sistemas.adaptador import AdaptadorSistemas

        return AdaptadorSistemas()
    raise ValueError(f"dominio no reconocido: {dominio!r}")


@router.post("/computos/{dominio}", response_model=list[ItemComputoRespuesta], dependencies=EDITAR)
def computar(
    dominio: str,
    archivo: Annotated[UploadFile, File()],
    codigos: Annotated[str | None, Form()] = None,
) -> list[ItemComputoRespuesta]:
    """Extrae las cantidades de obra de la fuente subida con el adaptador del dominio pedido.

    `codigos` es un JSON de texto (form field) con el mapeo que exige el adaptador civil; el resto
    de los dominios no lo necesita. El archivo se guarda en un directorio temporal con su nombre
    original, porque los adaptadores leen por extensión. Un CSV separado por punto y coma (Excel en
    español) lleva coma decimal y punto de miles: antes de leerlo, las columnas con cifras del
    adaptador (`columnas_numericas`) pasan a punto decimal (`aplicacion/computo_csv.py`); uno
    separado por coma se lee como siempre.
    """
    mapeo_codigos = _mapeo_de_codigos(codigos)
    adaptador = _adaptador(dominio, mapeo_codigos, archivo.filename)
    numericas: tuple[str, ...] | None = getattr(adaptador, "columnas_numericas", None)
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = guardar_subida(carpeta, archivo)
        if numericas is not None:
            ruta = a_la_forma_de_siempre(ruta, numericas, Path(tempfile.mkdtemp(dir=carpeta)))
        items = adaptador.extraer(ruta)
    return [_a_respuesta(item) for item in items]


def _a_respuesta(item: ItemComputo) -> ItemComputoRespuesta:
    return ItemComputoRespuesta(
        codigo_partida=item.codigo_partida,
        descripcion=item.descripcion,
        unidad=item.unidad,
        cantidad=format(item.cantidad, "f"),  # notacion fija: `str` daba «1E-7»
        origen_id=item.origen_id,
        origen_tipo=item.origen_tipo.value,
        dominio=item.dominio.value,
        regla=item.regla,
        parametros={clave: format(valor, "f") for clave, valor in item.parametros.items()},
        especificaciones=dict(item.especificaciones),
    )
