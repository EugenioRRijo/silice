"""Los tipos que nombran las firmas de `api/rutas/hoja.py` (mypy estricto, lote 12 de validación).

Viven aparte porque `hoja.py` está en el tope de líneas (`test_ningun_modulo_pasa_del_tope`) y
anotar sus ayudantes con un bloque `if TYPE_CHECKING:` propio lo pasaba. Todo aquí es de tipado:
los alias `type` se evalúan solo si alguien los pide, así que en ejecución este módulo no carga
el núcleo ni los esquemas de la Hoja.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from api.esquemas_hoja import BaseAbiertaRespuesta, ResumenHojaRespuesta
    from core.models import ListaPrecios, Proyecto

#: La obra que resuelve `_proyecto` (la fila del núcleo, solo como tipo).
type Obra = Proyecto
#: Lo que devuelve `_version_guardada`: el nombre de la obra y la lista de precios de la versión.
type NombreYLista = tuple[str, ListaPrecios]


class CuerpoDeBorrador(TypedDict):
    """Lo común de `BorradorHojaRespuesta` y `BorradorAbierto` (R2 y R3), que arma `_respuesta`."""

    id: str
    base: BaseAbiertaRespuesta
    resumen: ResumenHojaRespuesta
