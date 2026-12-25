"""La entrega de los bancos de evaluación, leída y revisada (carta del 2026-12-12 a quien los arma).

Llegan tres archivos: `catalogos.xlsx` (los tipos de error), `banco_A.zip` (las cotizaciones y su
clave) y `banco_B.zip` (los libros con errores sembrados y su clave). Este paquete los lee de sus
bytes, sin red y sin escribir nada, y anota en una `Revision` todo lo que no cuadra, de una vez.

Quien hace el sistema no puede ver el contenido antes del sello (protocolo §2). Por eso lo anotado
solo nombra el archivo, la hoja, la fila y la columna de la clave: **nunca un valor**, ni una fila
del PRESUPUESTO, ni un tipo agregado al catálogo, ni el mensaje de otro módulo (que los cita).
"""

from scripts.medicion_ia.entrega.archivos import BANCO_A, BANCO_B, CATALOGOS
from scripts.medicion_ia.entrega.banco_a import Cotizacion, leer_banco_a
from scripts.medicion_ia.entrega.banco_b import Libro, leer_banco_b, leer_catalogo
from scripts.medicion_ia.entrega.contraste import contrastar
from scripts.medicion_ia.entrega.revision import Revision

__all__ = [
    "BANCO_A",
    "BANCO_B",
    "CATALOGOS",
    "Cotizacion",
    "Libro",
    "Revision",
    "contrastar",
    "leer_banco_a",
    "leer_banco_b",
    "leer_catalogo",
]
