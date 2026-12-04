"""Rutas de consulta del catalogo: partidas e insumos con su precio vigente.

`GET /salud` vive en `api/main.py`: es la unica ruta sin clave de API (RF-98).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from api.acceso import LEER
from api.dependencias import SesionDep
from api.esquemas import InsumoRespuesta, PartidaRespuesta
from api.presentacion import exacto
from aplicacion.catalogo_paginado import insumos_paginados, partidas_paginadas
from core.catalog import Catalogo, CatalogoIncompleto
from core.contracts.dominio import Dominio

router = APIRouter(tags=["catalogo"])

Limite = Annotated[int | None, Query(ge=1, description="Cuantas filas devolver; sin dato, todas.")]
Desde = Annotated[int | None, Query(ge=0, description="Cuantas filas saltar; sin dato, ninguna.")]


@router.get("/partidas", response_model=list[PartidaRespuesta], dependencies=LEER)
def listar_partidas(
    sesion: SesionDep, dominio: Dominio | None = None, limite: Limite = None, desde: Desde = None
) -> list[PartidaRespuesta]:
    """Partidas del catalogo por codigo; filtradas por dominio y paginadas si se indica."""
    return [
        PartidaRespuesta.model_validate(partida)
        for partida in partidas_paginadas(sesion, dominio, limite, desde)
    ]


@router.get("/insumos", response_model=list[InsumoRespuesta], dependencies=LEER)
def listar_insumos(
    sesion: SesionDep, limite: Limite = None, desde: Desde = None
) -> list[InsumoRespuesta]:
    """Insumos del catalogo con su precio en la lista vigente; `None` si no hay lista vigente.

    Con `limite` y `desde` devuelve esa pagina, en el mismo orden (por codigo).
    """
    catalogo = Catalogo(sesion)
    precios: dict[int, str] = {}
    try:
        lista = catalogo.lista_vigente()
    except CatalogoIncompleto:
        lista = None
    if lista is not None:
        precios = {precio.insumo_id: exacto(precio.precio) for precio in lista.precios}
    return [
        InsumoRespuesta(
            codigo=insumo.codigo,
            descripcion=insumo.descripcion,
            tipo=insumo.tipo,
            unidad=insumo.unidad,
            precio_vigente=precios.get(insumo.id),
        )
        for insumo in insumos_paginados(sesion, limite, desde)
    ]
