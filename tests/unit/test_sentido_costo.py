"""RF-242: el informe de costo por libro (especificación de B, §3.10; plan maestro §6, punto 5; T9).

`costo_por_libro` lee el registro `ia_*` de la instalación, agrupa las sesiones de sentido por
libro (`proyecto`, «libro:» y el principio del SHA-256) y suma los `ia_turnos` de esas sesiones.

Oráculo a mano, con una `Tarifa` de prueba de 2 USD por millón de fichas de entrada y 10 de salida:

- libro «uno», revisión 1: un turno con un aviso rechazado (1.200 de entrada y 300 de salida:
  (2.400 + 3.000) / 10⁶ = 0,0054) y el de corrección (1.500 y 100: (3.000 + 1.000) / 10⁶ = 0,004);
- libro «uno», revisión 2: un turno que termina (1.000 y 200: (2.000 + 2.000) / 10⁶ = 0,004);
- libro «dos»: un turno que termina (0,004).

El libro «uno» suma 0,0134 en 2 revisiones y 3 turnos; el «dos», 0,004. Una sesión de otra
capacidad con el mismo `proyecto` no cuenta.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import create_engine, select

from asistente.proveedores.base import FinTurno, LlamadaHerramienta, Tarifa, Turno, Uso
from asistente.proveedores.guionado import ProveedorGuionado
from asistente.registro import CapacidadIA, RegistroIA, crear_esquema_ia, ia_turnos
from asistente.sentido.revisor import RevisorIA
from asistente.sentido.servicio import CostoDelLibro, costo_por_libro, proyecto_del_libro
from tests.fixtures.asistente_sentido import VISTA

TARIFA = Tarifa(entrada=Decimal(2), salida=Decimal(10))
TERMINAR = LlamadaHerramienta("fin", "terminar_revision", {})
MALO = LlamadaHerramienta(
    "c1",
    "avisar_sentido",
    {
        "fila": 6,
        "tipo": "unidad_incorrecta",
        "evidencia": "la pintura no se mide en volumen",
        "celdas": ["PRESUPUESTO!Z999"],  # una celda inventada: se rechaza y pide la corrección
    },
)


def _turno(llamada: LlamadaHerramienta, entrada: int, salida: int) -> Turno:
    return Turno("", (llamada,), FinTurno.HERRAMIENTAS, Uso(entrada=entrada, salida=salida))


def _revisar(registro: RegistroIA, libro: bytes, guion: list[Turno]) -> None:
    proveedor = ProveedorGuionado(guion)
    revisor = RevisorIA(proveedor, TARIFA, registro=registro, proyecto=proyecto_del_libro(libro))
    revisor.revisar_con_detalle(VISTA)
    assert len(proveedor.recibidos) == len(guion)  # se pidió cada turno del guion


def test_el_costo_por_libro_suma_los_turnos_de_sus_revisiones_y_no_los_de_otro() -> None:
    motor = create_engine("sqlite://")
    crear_esquema_ia(motor)
    with motor.connect() as conexion:
        registro = RegistroIA(conexion, confirmar=True)
        _revisar(registro, b"uno", [_turno(MALO, 1200, 300), _turno(TERMINAR, 1500, 100)])
        _revisar(registro, b"uno", [_turno(TERMINAR, 1000, 200)])
        _revisar(registro, b"dos", [_turno(TERMINAR, 1000, 200)])
        otra = registro.iniciar(
            capacidad=CapacidadIA.COTIZACIONES,
            proyecto=proyecto_del_libro(b"uno"),
            version_partida="",
            proveedor="guionado",
            modelo="guion-1",
            pedido="leer_cotizacion",
            topes={},
        )
        registro.turno(
            otra,
            1,
            modelo="guion-1",
            fin="herramientas",
            uso={"entrada": 1, "salida": 1, "cache_lectura": 0, "cache_escritura": 0},
            costo=Decimal(1),
            texto="",
        )

        costos = [Decimal(c) for c in conexion.execute(select(ia_turnos.c.costo)).scalars()]
        informe = costo_por_libro(conexion)
    motor.dispose()

    assert costos == [Decimal("0.0054"), Decimal("0.004"), Decimal("0.004"), Decimal("0.004"), 1]
    assert informe == {
        proyecto_del_libro(b"uno"): CostoDelLibro(
            revisiones=2, turnos=3, entrada=3700, salida=600, costo=Decimal("0.0134")
        ),
        proyecto_del_libro(b"dos"): CostoDelLibro(
            revisiones=1, turnos=1, entrada=1000, salida=200, costo=Decimal("0.004")
        ),
    }


def test_sin_revisiones_el_informe_esta_vacio() -> None:
    motor = create_engine("sqlite://")
    crear_esquema_ia(motor)
    with motor.connect() as conexion:
        assert costo_por_libro(conexion) == {}
    motor.dispose()
