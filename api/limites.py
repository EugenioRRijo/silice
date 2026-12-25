"""La regla de `seguridad.limites` traducida a HTTP: de qué equipo y de qué ruta es una solicitud, y
el 429 con `Retry-After` cuando hay que esperar (R6, H10).

`limitar_escrituras` es la dependencia de toda la aplicación (`api/main.py`): corre antes que la
clave o la sesión de cada ruta, así que también frena a quien llama sin cuenta. Las rutas de
contraseña (acceso, primer administrador, canje del código y clave de firma) miran
`limites.FALLOS` antes de verificar y suman con `registrar_fallo` cada intento errado.

En el escritorio todo llega desde 127.0.0.1, así que el equipo no separa a la persona de quien
hace POST a ciegas en su máquina. Por eso cada ruta reparte sus escrituras en tres cupos
(`cupo_de`), mirados en este orden y sin validar nada (lo validan después la ruta y su acceso):

1. **Con credencial** presente (la cookie de sesión o la cabecera de la clave): quien ya entró. Una
   página de otro sitio no puede mandar la cookie `SameSite=Strict` de la persona ni, sin CORS, la
   cabecera de la clave.
2. **De origen ajeno**: sin credencial y con un `Origin` que no es el propio (`null` incluido;
   `api.origen`). Es la página de otro sitio abierta en el navegador, que hace POST a ciegas a las
   rutas de entrada (`/v1/sesion`, el canje del código, el primer arranque, pedir una cuenta)
   antes de que la ruta rechace ese `Origin`: se frena en su cupo y no deja en 429 a la persona.
3. **Compartido**: el resto, sin credencial y con el `Origin` propio o sin él. Aquí entra la
   persona que todavía no tiene sesión (el front manda el `Origin` propio).

No se separa por el valor de la credencial: cambiar una credencial falsa en cada solicitud abriría
un cupo nuevo cada vez y el límite dejaría de frenar a quien llama sin cuenta. Queda fuera del
modelo, por decisión ya tomada, un proceso local que escribe sus propias cabeceras: con una cookie
falsa, o con el `Origin` propio o sin él, gasta el cupo de la persona.
"""

from __future__ import annotations

import math
from datetime import datetime

from fastapi import HTTPException, Request

from api.origen import origen_ajeno
from core import reloj
from seguridad import claves_api, limites, sesiones

MENSAJE_ESCRITURAS = (
    "Demasiadas solicitudes desde este equipo. Espere unos segundos y vuelva a probar."
)
METODOS_QUE_ESCRIBEN = frozenset({"POST", "PUT", "PATCH", "DELETE"})
#: El 429 del freno de los fallos de acceso: la contraseña de la sesión y la clave de API.
MENSAJE_FALLOS = (
    "Demasiados intentos fallidos en este equipo. Espere unos segundos y vuelva a probar."
)
#: Los fallos de la clave de API cuentan juntos en todas las rutas (lote 16, A1): con la ruta de
#: cada solicitud, cambiar de ruta abriría otro cupo y el freno no frenaría.
RUTA_DE_LA_CLAVE = "(clave de api)"


def ip_de(request: Request) -> str:
    """La IP del par TCP; `X-Forwarded-For` no se mira (no hay proxy y la escribe quien llama)."""
    return request.client.host if request.client else ""


def ruta_de(request: Request) -> str:
    """La plantilla de la ruta (`/presupuestos/{codigo}/descartar`), o la dirección si no hay."""
    ruta = request.scope.get("route")
    return getattr(ruta, "path", None) or request.url.path


def cupo_de(request: Request) -> str:
    """El cupo de escrituras de la solicitud en su ruta, sin validar nada: con credencial, el suyo;
    sin ella y con un `Origin` ajeno, el de origen ajeno; si no, el compartido (la ruta sola)."""
    ruta = ruta_de(request)
    if sesiones.COOKIE in request.cookies or claves_api.CABECERA in request.headers:
        return f"{ruta} (con credencial)"
    if origen_ajeno(request):
        return f"{ruta} (origen ajeno)"
    return ruta


def demasiadas(espera: float, mensaje: str) -> HTTPException:
    """El 429 con `Retry-After` en segundos enteros, redondeado hacia arriba y nunca menos de 1."""
    return HTTPException(
        status_code=429, detail=mensaje, headers={"Retry-After": str(max(1, math.ceil(espera)))}
    )


def exigir_sin_espera(
    request: Request,
    limite: limites.Limite,
    ahora: datetime,
    mensaje: str,
    ruta: str | None = None,
) -> None:
    """429 si el equipo debe esperar en esta ruta (o en `ruta`, si se da); no suma nada."""
    espera = limite.espera(ip_de(request), ruta or ruta_de(request), ahora)
    if espera:
        raise demasiadas(espera, mensaje)


def registrar_fallo(request: Request, ahora: datetime, ruta: str | None = None) -> None:
    """Un fallo de contraseña, de código o de clave del equipo en esta ruta, o en `ruta` si se da
    (`limites.FALLOS`)."""
    limites.FALLOS.registrar(ip_de(request), ruta or ruta_de(request), ahora)


def limitar_escrituras(request: Request) -> None:
    """Dependencia de toda la aplicación: cada solicitud que escribe toma un lugar del tope de su
    equipo en su ruta (y en su cupo, con credencial o sin ella); sin lugar, 429."""
    if request.method not in METODOS_QUE_ESCRIBEN:
        return
    espera = limites.ESCRITURAS.tomar(ip_de(request), cupo_de(request), reloj.ahora_sin_zona())
    if espera:
        raise demasiadas(espera, MENSAJE_ESCRITURAS)
