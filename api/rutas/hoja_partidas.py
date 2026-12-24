"""`/v1/hoja`: las partidas a mano del borrador vivo (Tarea 9 de montar un presupuesto).

- `POST /v1/hoja/borradores/{id}/partidas` agrega una partida del catálogo con su cantidad, su
  cálculo y su nota, y responde la clave del renglón nuevo.
- `POST /v1/hoja/borradores/{id}/partidas/quitar` quita un renglón de la versión.

Salieron de `api/rutas/hoja.py` sin cambiar su conducta (lote 12 de validación, 2026-12-09:
`hoja.py` estaba en el tope de 1000 líneas), con su misma clase de ruta (`_RutaHoja`), sus
mismos textos de forma y sus mismos ayudantes, que se leen de allí como en los otros módulos
hermanos (`hoja_frentes`, `hoja_plano`). `api/main.py` registra este router justo después del de
la hoja. Ninguna prueba parcha un nombre de aquí: el `_mas_nueva` que parchan en `hoja.py` lo usa
`_editar`, que se busca allí en cada llamada.
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from api.dependencias import SesionDep
from api.esquemas_hoja import (
    AgregarPartida,
    PartidaQuitadaRespuesta,
    QuitarPartida,
    resumen_a_respuesta,
)
from api.esquemas_hoja_partidas import PartidaAgregadaRespuesta
from api.rutas.hoja import (
    FORMA_PARTIDA,
    FORMA_QUITAR,
    CuentaDeLaHoja,
    IdDeBorrador,
    _editar,
    _RutaHoja,
    _vivo,
)
from api.sin_eco import sin_eco
from aplicacion import elaboracion, hoja_edicion
from aplicacion.hoja_borradores import BorradorVivo

router = APIRouter(prefix="/v1/hoja", tags=["hoja"], route_class=_RutaHoja)


@router.post("/borradores/{id}/partidas", response_model=PartidaAgregadaRespuesta)
@sin_eco(FORMA_PARTIDA)
def agregar_partida(
    id: IdDeBorrador,
    datos: AgregarPartida,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> PartidaAgregadaRespuesta:
    """Tarea 9: agrega al borrador una partida del catálogo (`codigo`) con su cantidad, su cálculo
    («cómo se midió», con coma decimal) y su nota; responde la clave del renglón nuevo.

    Solo cambia el borrador en memoria. La partida que no está en el catálogo, 404; la cifra o el
    cálculo, 422 con el texto de su regla; `rev` viejo, 409; sin lista para valorar la obra (en
    blanco: sin lista para armar o, en la otra moneda, sin tasa del BCV de los últimos 7 días),
    409 con ese texto. Si queda pendiente con la lista de la versión, entra y `aviso` dice qué
    falta y qué hacer (`elaboracion.agregar`). Nada de esto deja el borrador a medias."""
    vivo = _vivo(request, activa, id)
    clave: str  # la del renglón nuevo; las dos las fija `editar`, que `_editar` siempre corre
    aviso: str | None

    def editar() -> BorradorVivo:
        nonlocal clave, aviso
        editado, clave, aviso = elaboracion.agregar(
            sesion,
            activa.huella_ficha,
            id,
            datos.rev,
            codigo=datos.codigo.strip(),
            cantidad=datos.cantidad,
            calculo=datos.calculo,
            nota=datos.nota,
        )
        return editado

    resumen, _ = _editar(sesion, vivo, editar, lambda _editado: None)
    return PartidaAgregadaRespuesta(
        rev=resumen.rev, resumen=resumen_a_respuesta(resumen), clave=clave, aviso=aviso
    )


@router.post("/borradores/{id}/partidas/quitar", response_model=PartidaQuitadaRespuesta)
@sin_eco(FORMA_QUITAR)
def quitar_partida(
    id: IdDeBorrador,
    datos: QuitarPartida,
    request: Request,
    activa: CuentaDeLaHoja,
    sesion: SesionDep,
) -> PartidaQuitadaRespuesta:
    """Tarea 9: quita del borrador el renglón `clave` (con su cantidad escrita y su nota). Solo los
    renglones de la versión: uno del espacio, 422 («cámbiela en Espacio y metrajes»)."""
    vivo = _vivo(request, activa, id)
    resumen, _ = _editar(
        sesion,
        vivo,
        lambda: hoja_edicion.quitar(sesion, activa.huella_ficha, id, datos.rev, datos.clave),
        lambda _editado: None,
    )
    return PartidaQuitadaRespuesta(rev=resumen.rev, resumen=resumen_a_respuesta(resumen))
