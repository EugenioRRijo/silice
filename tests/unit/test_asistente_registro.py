"""El registro `ia_*` y el anexo `anexos/ia.json` (S4 §5.5, RF-93, RV-19; plan 0.9.0, tarea 10).

Escribe directo en las tablas, sin orquestador: el orden de las filas, las decisiones, lo que el
anexo lleva y lo que NUNCA lleva (uso de fichas, costo, topes, la clave de IA de la empresa).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, inspect, select

from asistente.registro import (
    ESTADOS_FINALES,
    METADATA_IA,
    PENDIENTE,
    TABLAS,
    CapacidadIA,
    RegistroIA,
    anexo_ia,
    crear_esquema_ia,
    ia_propuestas,
    ia_sesiones,
    volcado,
)
from core import reloj

AHORA = datetime(2026, 10, 11, 9, 0, 0)
CLAVE_DE_PRUEBA = "sk-ant-api03-NO-DEBE-APARECER"
USO = {"entrada": 100, "salida": 40, "cache_lectura": 60, "cache_escritura": 0}


@pytest.fixture
def conexion():
    motor = create_engine("sqlite://")
    crear_esquema_ia(motor)
    with motor.begin() as con:
        yield con
    motor.dispose()


def sesion_completa(con, *, proyecto="OF", aceptar=True, guardar_en="002") -> int:
    registro = RegistroIA(con, ahora=lambda: AHORA)
    sesion = registro.iniciar(
        capacidad=CapacidadIA.ARMAR,
        proyecto=proyecto,
        version_partida="001",
        proveedor="claude",
        modelo="claude-opus-5-5",
        pedido="Bano de 2,4 x 1,5 m",
        topes={"turnos": 12, "llamadas": 60, "costo": "2"},
    )
    registro.turno(
        sesion,
        1,
        modelo="claude-opus-5-5",
        fin="herramientas",
        uso=USO,
        costo=Decimal("0.1012"),
        texto="voy a proponer",
    )
    registro.llamada(sesion, 1, "proponer_ambiente", {"id": "A", "largo": "2.4"}, "valida", "")
    registro.llamada(
        sesion, 1, "preguntar_al_usuario", {"pregunta": "alto?"}, "valida", "", "2,5 m"
    )
    registro.propuesta(sesion, "P1", "ambiente", "pendiente", [["largo", "2,4"]], [], [{"id": "A"}])
    registro.cerrar(sesion, "terminar")
    if aceptar:
        registro.decidir(sesion, "P1", "aceptada", "ana")
    if guardar_en:
        registro.marcar_guardada(sesion, guardar_en)
    return sesion


def test_las_cuatro_tablas_estan_en_su_propia_metadata_y_sin_clave_foranea_al_nucleo():
    assert tuple(METADATA_IA.tables) == TABLAS
    for tabla in METADATA_IA.tables.values():
        destinos = {fk.column.table.name for fk in tabla.foreign_keys}
        assert destinos <= set(TABLAS)  # nunca a `core/models`


def test_una_sesion_deja_exactamente_las_filas_esperadas_en_orden(conexion):
    sesion_completa(conexion)
    v = volcado(conexion)
    assert [
        (s["proyecto"], s["proveedor"], s["motivo_fin"], s["version_guardada"])
        for s in v["ia_sesiones"]
    ] == [("OF", "claude", "terminar", "002")]
    assert [(t["orden"], t["fin"], t["costo"]) for t in v["ia_turnos"]] == [
        (1, "herramientas", "0.1012")
    ]
    assert [(c["herramienta"], c["resultado"], c["respuesta"]) for c in v["ia_llamadas"]] == [
        ("proponer_ambiente", "valida", None),
        ("preguntar_al_usuario", "valida", "2,5 m"),
    ]
    assert json.loads(v["ia_llamadas"][0]["argumentos"]) == {"id": "A", "largo": "2.4"}
    assert [(p["propuesta"], p["estado"], p["decidida_por"]) for p in v["ia_propuestas"]] == [
        ("P1", "aceptada", "ana")
    ]


def test_el_anexo_trae_pedido_turnos_llamadas_y_decisiones_pero_nunca_uso_ni_costo(conexion):
    sesion_completa(conexion)
    texto = anexo_ia(conexion, "OF", "002").decode()
    documento = json.loads(texto)
    assert documento["formato"] == "silice-ia" and documento["version_formato"] == 1
    (s,) = documento["sesiones"]
    assert s["pedido"] == "Bano de 2,4 x 1,5 m" and s["turnos"][0]["texto"] == "voy a proponer"
    assert [c["herramienta"] for c in s["llamadas"]] == [
        "proponer_ambiente",
        "preguntar_al_usuario",
    ]
    assert s["propuestas"][0]["decidida_por"] == "ana"

    def claves(nodo):
        if isinstance(nodo, dict):
            for k, v in nodo.items():
                yield k
                yield from claves(v)
        elif isinstance(nodo, list):
            for v in nodo:
                yield from claves(v)

    prohibidas = {"uso", "costo", "entrada", "salida", "cache_lectura", "cache_escritura", "topes"}
    assert not prohibidas & set(claves(documento))
    assert CLAVE_DE_PRUEBA not in texto


def test_el_anexo_solo_incluye_sesiones_guardadas_aceptadas_del_proyecto_y_hasta_esa_version(
    conexion,
):
    sesion_completa(conexion, aceptar=False)  # nada aceptado: no viaja
    sesion_completa(conexion, guardar_en="")  # nunca guardada: no viaja
    sesion_completa(conexion, proyecto="OTRO")  # de otro proyecto: no viaja
    assert anexo_ia(conexion, "OF", "009") is None
    sesion_completa(conexion, guardar_en="003")
    assert anexo_ia(conexion, "OF", "002") is None  # se guardo en la 003: aun no
    assert len(json.loads(anexo_ia(conexion, "OF", "003"))["sesiones"]) == 1


def test_las_sesiones_de_cotizaciones_y_de_sentido_no_entran_en_el_anexo_del_paquete(conexion):
    """RF-231: las lecturas de A (`proyecto=""`) y las revisiones de B (`proyecto="libro:<sha>"`)
    se deciden pero no se guardan en ninguna versión, y `anexos/ia.json` no las trae aunque se
    pida su propio proyecto y una versión muy posterior; la de «armar» del mismo registro sí."""
    registro = RegistroIA(conexion, ahora=lambda: AHORA)
    for capacidad, proyecto, propuesta, tipo in (
        (CapacidadIA.COTIZACIONES, "", "P1", "observacion_de_precio"),
        (CapacidadIA.SENTIDO, "libro:0123456789abcdef", "S:5:componente_faltante", "sentido"),
    ):
        sesion = registro.iniciar(
            capacidad=capacidad,
            proyecto=proyecto,
            version_partida="",
            proveedor="guionado",
            modelo="guion-1",
            pedido="ficticio",
            topes={"turnos": 1},
        )
        registro.propuesta(sesion, propuesta, tipo, "pendiente", [["precio", "10,00"]], [], [])
        registro.cerrar(sesion, "terminar")
        registro.decidir(sesion, propuesta, "aceptada", "ana")
    assert anexo_ia(conexion, "", "999") is None
    assert anexo_ia(conexion, "libro:0123456789abcdef", "999") is None
    sesion_completa(conexion)  # `OF`, de «armar», aceptada y guardada en la 002
    sesiones = json.loads(anexo_ia(conexion, "OF", "999"))["sesiones"]
    assert [(s["proveedor"], s["version_guardada"]) for s in sesiones] == [("claude", "002")]


def test_el_volcado_de_la_base_no_contiene_la_clave_de_ia(conexion):
    sesion_completa(conexion)
    volcado_completo = json.dumps(volcado(conexion), default=str)
    assert CLAVE_DE_PRUEBA not in volcado_completo
    nombres = set(inspect(conexion).get_table_names())
    assert set(TABLAS) <= nombres


def test_sin_reloj_inyectado_la_sesion_lleva_la_hora_de_caracas_del_reloj_unico(
    conexion, monkeypatch
):
    """AUD-E2: por omisión, `RegistroIA` fecha con `core.reloj` y no con el reloj del equipo.

    Las 02:00 UTC del 7 son las 22:00 del 6 en Caracas (UTC−4), la hora que se guarda sin zona."""
    monkeypatch.setattr(reloj, "ahora", lambda: datetime(2026, 12, 7, 2, 0, tzinfo=UTC))
    sesion = RegistroIA(conexion).iniciar(
        capacidad=CapacidadIA.ARMAR,
        proyecto="OF",
        version_partida="001",
        proveedor="claude",
        modelo="claude-opus-5-5",
        pedido="Bano de 2,4 x 1,5 m",
        topes={"turnos": 12},
    )
    inicio = conexion.execute(
        select(ia_sesiones.c.inicio).where(ia_sesiones.c.id == sesion)
    ).scalar_one()
    assert inicio == datetime(2026, 12, 6, 22, 0)


# --- RF-231: la capacidad de cada sesión (T3 de la capacidad A) --------------------------------

DATOS_DE_SESION = {
    "proyecto": "",
    "version_partida": "",
    "proveedor": "claude",
    "modelo": "claude-opus-5-5",
    "pedido": "{}",
    "topes": {"turnos": 1},
}


def _capacidad_guardada(conexion, sesion: int) -> str:
    return conexion.execute(
        select(ia_sesiones.c.capacidad).where(ia_sesiones.c.id == sesion)
    ).scalar_one()


def test_la_capacidad_es_una_enumeracion_cerrada_de_tres_valores():
    assert [c.value for c in CapacidadIA] == ["armar", "cotizaciones", "sentido"]


def test_la_columna_capacidad_es_texto_obligatorio_con_armar_por_omision():
    columna = ia_sesiones.c.capacidad
    assert columna.type.length == 20
    assert columna.nullable is False
    assert columna.server_default.arg == "armar"


def test_iniciar_sin_capacidad_falla(conexion):
    with pytest.raises(TypeError, match="capacidad"):
        RegistroIA(conexion).iniciar(**DATOS_DE_SESION)  # type: ignore[call-arg]
    assert conexion.execute(select(ia_sesiones)).all() == []


def test_una_capacidad_fuera_de_la_enumeracion_falla(conexion):
    with pytest.raises(ValueError, match="cobranza"):
        RegistroIA(conexion).iniciar(capacidad="cobranza", **DATOS_DE_SESION)  # type: ignore[arg-type]
    assert conexion.execute(select(ia_sesiones)).all() == []


@pytest.mark.parametrize("capacidad", list(CapacidadIA))
def test_la_sesion_guarda_la_capacidad_con_la_que_se_inicio(conexion, capacidad):
    sesion = RegistroIA(conexion).iniciar(capacidad=capacidad, **DATOS_DE_SESION)
    assert _capacidad_guardada(conexion, sesion) == capacidad.value


def test_una_fila_escrita_sin_capacidad_lee_armar(conexion):
    """Las sesiones de antes de la columna eran de «armar con IA»: la base pone `armar`."""
    conexion.exec_driver_sql(
        "INSERT INTO ia_sesiones (proyecto, version_partida, proveedor, modelo_pedido, pedido, "
        "topes, inicio) VALUES ('OF', '001', 'claude', 'claude-opus-5-5', 'x', '{}', "
        "'2026-10-11 09:00:00')"
    )
    assert conexion.execute(select(ia_sesiones.c.capacidad)).scalars().all() == ["armar"]


# --- decidir una sola vez (capacidad A, §3.8; RF-229 y RF-239; tarea T8) -----------------------


def _pendiente(conexion) -> int:
    registro = RegistroIA(conexion, ahora=lambda: AHORA)
    sesion = registro.iniciar(capacidad=CapacidadIA.COTIZACIONES, **DATOS_DE_SESION)
    registro.propuesta(sesion, "P1", "observacion_precio", "pendiente", {}, [], [{}])
    registro.propuesta(sesion, "P2", "observacion_precio", "pendiente", {}, [], [{}])
    return sesion


def _estados(conexion) -> list[tuple[str, str, str | None]]:
    filas = conexion.execute(
        select(
            ia_propuestas.c.propuesta, ia_propuestas.c.estado, ia_propuestas.c.decidida_por
        ).order_by(ia_propuestas.c.id)
    ).all()
    return [tuple(f) for f in filas]


@pytest.mark.parametrize("estado", ["aceptada", "editada", "rechazada"])
def test_decidir_con_conteo_cambia_una_pendiente_y_lo_dice(conexion, estado):
    sesion = _pendiente(conexion)
    assert (
        RegistroIA(conexion, ahora=lambda: AHORA).decidir_con_conteo(sesion, "P1", estado, "ana")
        == 1
    )
    assert _estados(conexion) == [("P1", estado, "ana"), ("P2", "pendiente", None)]


def test_decidir_con_conteo_por_segunda_vez_no_cambia_nada_y_da_cero(conexion):
    sesion = _pendiente(conexion)
    registro = RegistroIA(conexion, ahora=lambda: AHORA)
    assert registro.decidir_con_conteo(sesion, "P1", "aceptada", "ana") == 1
    assert registro.decidir_con_conteo(sesion, "P1", "rechazada", "luis") == 0
    assert _estados(conexion)[0] == ("P1", "aceptada", "ana")


def test_decidir_con_conteo_de_una_propuesta_que_no_existe_da_cero(conexion):
    sesion = _pendiente(conexion)
    registro = RegistroIA(conexion)
    assert registro.decidir_con_conteo(sesion, "P9", "aceptada", "ana") == 0
    assert registro.decidir_con_conteo(sesion + 1, "P1", "aceptada", "ana") == 0


@pytest.mark.parametrize("estado", ["pendiente", "aplicada", ""])
def test_decidir_con_conteo_solo_admite_un_estado_final(conexion, estado):
    sesion = _pendiente(conexion)
    with pytest.raises(ValueError, match="estado final"):
        RegistroIA(conexion).decidir_con_conteo(sesion, "P1", estado, "ana")
    assert _estados(conexion)[0] == ("P1", "pendiente", None)


def test_los_estados_de_la_guarda_son_los_de_la_propuesta():
    """La guarda vive en `registro.py` para que `aplicacion/` la use sin importar `propuestas.py`
    (que importa la Hoja); tiene que nombrar los mismos estados que `EstadoPropuesta` (RF-92)."""
    from asistente.propuestas import EstadoPropuesta

    assert PENDIENTE == EstadoPropuesta.PENDIENTE.value
    assert {PENDIENTE, *ESTADOS_FINALES} == {e.value for e in EstadoPropuesta}
