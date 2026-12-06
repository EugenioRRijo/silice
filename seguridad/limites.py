"""Límites de solicitudes por equipo y por ruta (R6, H10): la única regla de límites de Sílice.

Un `Limite` cuenta, por cada par (equipo, ruta), los sucesos de su ventana. Mientras van menos que
el tope no pide nada; con el tope alcanzado pide esperar lo que falta para que quepa el siguiente,
es decir, para que salga de la ventana el suceso que sobra (como mucho, la ventana entera). Es lo
que anuncia `Retry-After`: tras esperarlo, el reintento cabe, y antes no. Lo rechazado no suma
(`tomar`, y el freno de los fallos, que mira antes de verificar), así que reintentar antes de
tiempo no alarga la espera. Lo usan tres cosas, cada una con su tope:

- `FALLOS`: los fallos de contraseña o de código (acceso, primer administrador, canje del código,
  contraseña de la clave de firma). Protege al servidor de una ráfaga; el bloqueo de 15 minutos por
  cuenta (`cuentas.FALLOS_PARA_BLOQUEAR`) protege la contraseña y se queda donde está.
- `ESCRITURAS`: toda solicitud a una ruta que escribe (POST, PUT, PATCH, DELETE).
- `SOLICITUDES_DE_CUENTA`: pedir una cuenta (`seguridad.solicitudes.solicitar`).

El equipo sale de `clave_de_equipo` con la IP del par TCP (`request.client.host`); no se mira
`X-Forwarded-For`, porque Sílice no tiene proxy delante y esa cabecera la escribe quien llama. La
ruta es la plantilla de la ruta (`/presupuestos/{codigo}/descartar`), no la dirección pedida. El
estado vive en el proceso (ADR 9; excepción declarada de S3 §4.4): un reinicio lo vacía.

La memoria tiene tope: cada `Limite` guarda a lo sumo `MAXIMO_CLAVES_EN_MEMORIA` pares. Al llegar
uno nuevo con el tope lleno se barren los que ya no tienen sucesos en su ventana y, si aun así no
cabe, se olvida el de actividad más antigua (su cuenta vuelve a cero: se pierde un límite, nunca
se frena a nadie de más).
"""

from __future__ import annotations

import ipaddress
import threading
from collections import OrderedDict, deque
from datetime import datetime, timedelta

#: Fallos de acceso de un equipo en una ruta antes de empezar a esperar, y su ventana.
TOPE_FALLOS = 20
VENTANA_FALLOS = timedelta(minutes=10)
#: Solicitudes de un equipo a una ruta que escribe, por minuto (unas 5 por segundo sostenidas).
TOPE_ESCRITURAS = 300
VENTANA_ESCRITURAS = timedelta(minutes=1)
#: Solicitudes de cuenta de un equipo por hora (C9a, spec del registro con código).
TOPE_SOLICITUDES_DE_CUENTA = 5
VENTANA_SOLICITUDES_DE_CUENTA = timedelta(hours=1)
#: Pares (equipo, ruta) que guarda cada límite: unas 150 rutas que escriben por unos pocos
#: equipos activos en la misma ventana caben de sobra; con el tope lleno se olvida el más antiguo.
MAXIMO_CLAVES_EN_MEMORIA = 1024


def clave_de_equipo(ip: str) -> str:
    """La IPv4 tal cual (también si viene mapeada en IPv6 como `::ffff:...`), el prefijo `/64` en
    IPv6 (un mismo equipo puede rotar su sufijo dentro del `/64`), o el texto recortado si no es
    una dirección IP válida."""
    texto = ip.strip()
    if not texto:
        return ""
    sin_zona = texto.split("%", 1)[0]
    try:
        direccion = ipaddress.ip_address(sin_zona)
    except ValueError:
        return texto
    if isinstance(direccion, ipaddress.IPv6Address):
        if direccion.ipv4_mapped is not None:
            return str(direccion.ipv4_mapped)
        return str(ipaddress.IPv6Network((direccion, 64), strict=False))
    return str(direccion)


class Limite:
    """Sucesos por (equipo, ruta) en una ventana deslizante; los de hace `ventana` exacta ya no
    cuentan."""

    def __init__(self, tope: int, ventana: timedelta) -> None:
        self._tope = tope
        self._ventana = ventana
        #: Del par de actividad más antigua al más reciente.
        self._sucesos: OrderedDict[tuple[str, str], deque[datetime]] = OrderedDict()
        self._candado = threading.Lock()

    def espera(self, ip: str, ruta: str, ahora: datetime) -> float:
        """Segundos que debe esperar el equipo en esa ruta (0.0 si todavía cabe)."""
        with self._candado:
            return self._espera(self._cola(ip, ruta, ahora), ahora)

    def registrar(self, ip: str, ruta: str, ahora: datetime) -> None:
        with self._candado:
            self._cola(ip, ruta, ahora).append(ahora)

    def tomar(self, ip: str, ruta: str, ahora: datetime) -> float:
        """Si cabe, suma el suceso y devuelve 0.0; si no, devuelve la espera sin sumar nada."""
        with self._candado:
            cola = self._cola(ip, ruta, ahora)
            espera = self._espera(cola, ahora)
            if espera == 0.0:
                cola.append(ahora)
            return espera

    def reiniciar(self) -> None:
        with self._candado:
            self._sucesos.clear()

    def __len__(self) -> int:
        """Cuántos pares (equipo, ruta) guarda en memoria."""
        with self._candado:
            return len(self._sucesos)

    def _espera(self, cola: deque[datetime], ahora: datetime) -> float:
        """Segundos hasta que salga de la ventana el suceso que sobra (la cola ya está podada):
        con el tope lleno, el primero; con más (`registrar` suma siempre), el que deja sitio."""
        sobran = len(cola) - self._tope
        if sobran < 0:
            return 0.0
        return (cola[sobran] + self._ventana - ahora).total_seconds()

    def _cola(self, ip: str, ruta: str, ahora: datetime) -> deque[datetime]:
        clave = (clave_de_equipo(ip), ruta)
        if clave in self._sucesos:
            self._sucesos.move_to_end(clave)
        else:
            self._hacer_lugar(ahora)
            self._sucesos[clave] = deque()
        cola = self._sucesos[clave]
        self._podar(cola, ahora)
        return cola

    def _hacer_lugar(self, ahora: datetime) -> None:
        """Con el tope lleno: fuera los pares sin sucesos vigentes y, si no basta, el más viejo."""
        if len(self._sucesos) < MAXIMO_CLAVES_EN_MEMORIA:
            return
        self._barrer(ahora)
        while len(self._sucesos) >= MAXIMO_CLAVES_EN_MEMORIA:
            self._sucesos.popitem(last=False)

    def _podar(self, cola: deque[datetime], ahora: datetime) -> None:
        while cola and ahora - cola[0] >= self._ventana:
            cola.popleft()

    def _barrer(self, ahora: datetime) -> None:
        for clave, cola in list(self._sucesos.items()):
            self._podar(cola, ahora)
            if not cola:
                del self._sucesos[clave]


FALLOS = Limite(TOPE_FALLOS, VENTANA_FALLOS)
ESCRITURAS = Limite(TOPE_ESCRITURAS, VENTANA_ESCRITURAS)
SOLICITUDES_DE_CUENTA = Limite(TOPE_SOLICITUDES_DE_CUENTA, VENTANA_SOLICITUDES_DE_CUENTA)


def reiniciar() -> None:
    """Vacía los límites del proceso (las pruebas, entre una y otra)."""
    for limite in (FALLOS, ESCRITURAS, SOLICITUDES_DE_CUENTA):
        limite.reiniciar()
