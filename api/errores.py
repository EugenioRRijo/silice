"""La frontera de errores a HTTP: un solo lugar decide qué error es del usuario y cuál del programa
(plan de la deuda D-1, tareas 6 y 7; hallazgos A2 y A4 de la auditoría de código limpio).

Un error del usuario es 422 con su mensaje tal cual. Cualquier otro es un defecto del programa:
500 con un mensaje fijo, sin traza en el cuerpo (RNF del ERS), y la traza va al registro
`silice.api`.
"""

from __future__ import annotations

import logging

from fastapi import HTTPException

LOG = logging.getLogger("silice.api")


def rechazo(
    error: Exception,
    *,
    del_usuario: tuple[type[Exception], ...],
    mensaje_fijo: str,
    que: str,
) -> HTTPException:
    """Traduce `error` a la respuesta: 422 con su mensaje si es de `del_usuario`; si no, registra
    el fallo con su traza (`que` dice la ruta) y responde 500 con `mensaje_fijo`.

    Revisión de calidad V5: responder 422 a un defecto propio lo hacía pasar por error del cliente.
    """
    if isinstance(error, del_usuario):
        return HTTPException(422, str(error))
    LOG.error("%s: fallo inesperado (%s)", que, type(error).__name__, exc_info=error)
    return HTTPException(500, mensaje_fijo)
