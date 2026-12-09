"""Rutas de listas de precios y su historial de cambios (UC-02)."""

from __future__ import annotations

import tempfile
from datetime import date
from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile, status
from sqlalchemy.exc import SQLAlchemyError

from api.acceso import EDITAR, LEER
from api.archivos import guardar_subida
from api.dependencias import SesionDeEscrituraDep, SesionDep
from api.esquemas import CambioRespuesta, CargaListaRespuesta, ListaRespuesta
from api.esquemas_ola2 import InsumoDesconocidoRespuesta, VistaPreviaRespuesta
from api.presentacion import exacto
from aplicacion.actualizacion import nombrar
from aplicacion.carga_de_listas import (
    cambios_de_precio,
    cargar_lista_de_precios,
    desconocidos_del_archivo,
)
from aplicacion.listas_para_armar import listas_de_precios

router = APIRouter(tags=["listas"])


@router.get("/listas-precios", response_model=list[ListaRespuesta], dependencies=LEER)
def listar_listas_precios(sesion: SesionDep) -> list[ListaRespuesta]:
    """Listas de precios registradas, de la mas antigua a la mas reciente."""
    return [ListaRespuesta.model_validate(lista) for lista in listas_de_precios(sesion)]


@router.post(
    "/listas-precios",
    response_model=CargaListaRespuesta,
    status_code=status.HTTP_201_CREATED,
    dependencies=EDITAR,
)
def cargar_lista_precios(
    sesion: SesionDeEscrituraDep,
    archivo: Annotated[UploadFile, File()],
    nombre: Annotated[str, Form()],
    moneda: Annotated[str, Form()],
    fecha_vigencia: Annotated[date, Form()],
    dar_de_alta: Annotated[
        list[str] | None,
        Form(
            description="Descripciones de los insumos desconocidos del archivo que se dan de "
            "alta (UC-02, flujo 2a), comparadas sin distinguir mayusculas, tildes ni espacios; "
            "por defecto, ninguno"
        ),
    ] = None,
) -> CargaListaRespuesta:
    """Crea una lista de precios desde un archivo CSV o XLSX y confirma la transaccion (UC-02).

    Flujo 2a (INV-090): los insumos desconocidos que nombra `dar_de_alta` se dan de alta con
    codigo nuevo y su precio entra solo en esta lista; los demas desconocidos se ignoran. Una
    descripcion que no sea un desconocido del archivo (un insumo ya catalogado, una fila rechazada
    por unidad del flujo 2b o una que no esta en el archivo) es 422 sin escribir nada, igual que
    dos filas elegidas del mismo insumo con precios distintos. La respuesta separa los ignorados
    (2a) de los rechazados (2b): `ResumenLista.desconocidos` los trae juntos, y los ignorados son
    los que ofrece la vista previa `insumos_desconocidos`.
    """
    with tempfile.TemporaryDirectory() as directorio:
        ruta = guardar_subida(directorio, archivo)
        carga = cargar_lista_de_precios(
            sesion, ruta, nombre, moneda, fecha_vigencia, dar_de_alta or ()
        )
    sesion.commit()
    return CargaListaRespuesta(
        lista=ListaRespuesta.model_validate(carga.lista),
        desconocidos=carga.desconocidos,
        dados_de_alta=carga.dados_de_alta,
        ignorados=carga.ignorados,
        rechazados=carga.rechazados,
    )


@router.post(
    "/listas-precios/vista-previa", response_model=VistaPreviaRespuesta, dependencies=EDITAR
)
def vista_previa_de_lista(
    sesion: SesionDep, archivo: Annotated[UploadFile, File()]
) -> VistaPreviaRespuesta:
    """UC-02, flujo 2a: los insumos del archivo que el catálogo no conoce y se pueden dar de alta
    (`insumos_desconocidos`), antes de revalorar. No escribe nada.

    Un archivo o una base que no se pueden leer no ofrecen nada y traen su `motivo`: el mismo fallo
    sale con su mensaje al revalorar, que es donde se informan los errores de UC-02.
    """
    with tempfile.TemporaryDirectory() as directorio:
        ruta = guardar_subida(directorio, archivo)
        try:
            ofrecidos = desconocidos_del_archivo(sesion, ruta)
        except SQLAlchemyError:
            # El texto de un error de base lleva el SQL y sus parametros: no sale por la API.
            return VistaPreviaRespuesta(
                desconocidos=[], motivo="No se pudo consultar el catalogo del caso."
            )
        # ValueError del núcleo: requiere expediente
        except (LookupError, ValueError, ArithmeticError) as error:
            return VistaPreviaRespuesta(desconocidos=[], motivo=str(error))
    return VistaPreviaRespuesta(
        desconocidos=[
            InsumoDesconocidoRespuesta(
                descripcion=leido.descripcion,
                tipo=leido.tipo.value,
                unidad=leido.unidad,
                precio=exacto(leido.precio),
                etiqueta=nombrar(leido),
            )
            for leido in ofrecidos
        ]
    )


@router.get("/cambios-precio", response_model=list[CambioRespuesta], dependencies=LEER)
def listar_cambios_precio(
    sesion: SesionDep,
    insumo: str | None = None,
    desde: date | None = None,
    hasta: date | None = None,
) -> list[CambioRespuesta]:
    """Historial de `CambioPrecio`, filtrable por descripcion de insumo y rango de fecha.

    La consulta vive una sola vez en `core.catalog.cambios_precio`
    (`aplicacion.carga_de_listas.cambios_de_precio`); esta ruta solo serializa.
    """
    return [
        CambioRespuesta(
            insumo=cambio.insumo.descripcion,
            precio_anterior=exacto(cambio.precio_anterior),
            precio_nuevo=exacto(cambio.precio_nuevo),
            variacion=exacto(cambio.variacion),
            fecha=cambio.fecha,
        )
        for cambio in cambios_de_precio(sesion, insumo=insumo, desde=desde, hasta=hasta)
    ]
