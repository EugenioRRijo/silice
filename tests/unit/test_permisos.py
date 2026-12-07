"""La matriz de roles de S3 §5.1, escrita a mano fila por fila (RF-80; P2 ratificada)."""

from __future__ import annotations

import pytest

from seguridad.permisos import (
    PERMISOS,
    Accion,
    PermisoDenegado,
    Rol,
    aviso_de_roles,
    exigir,
    permitido,
    roles_de,
    texto_de_roles,
)

#: (acción, arma, revisa, administrador): la tabla de §5.1, no derivada de PERMISOS.
MATRIZ = (
    (Accion.EDITAR_HOJA, True, False, False),
    (Accion.CONVERTIR_Y_REAJUSTAR, True, False, False),
    (Accion.CONTROL_DE_OBRA, True, False, False),
    (Accion.DECIDIR_RECUPERACION, True, False, False),
    (Accion.ENTREGAR_PAQUETE, True, False, False),
    (Accion.LEER_PROYECTO, True, True, False),
    (Accion.REVISAR_PAQUETE, False, True, False),
    (Accion.APROBAR_VERSION, True, True, False),
    # Enmienda 2026-11-05 (decisión de Eugenio): quien revisa abre y lista todas las carpetas;
    # crear y subir carpetas sigue en `CAMBIAR_CASO`, con sus roles de antes.
    (Accion.ABRIR_CARPETA, True, True, True),
    (Accion.CAMBIAR_CASO, True, False, True),
    (Accion.ADMINISTRAR_CUENTAS, False, False, True),
    (Accion.ADMINISTRAR_EMPRESA, False, False, True),
    (Accion.ADMINISTRAR_PRECIOS, False, False, True),
    (Accion.ADMINISTRAR_RED_Y_API, False, False, True),
    (Accion.ACTIVAR_MODULOS, False, False, True),  # plan vial, Tarea 19
    (Accion.CAMBIAR_CARPETA_DE_DATOS, False, False, True),
    (Accion.OPERAR_ARENERA, True, False, True),
    (Accion.REGISTRAR_COSTOS_PRODUCCION, True, False, True),
    (Accion.PUBLICAR_COSTO_PROPIO, False, False, True),
    (Accion.VER_RIESGO, True, True, True),  # plan vial, Tarea 15
)


def test_la_matriz_cubre_todas_las_acciones() -> None:
    assert {fila[0] for fila in MATRIZ} == set(Accion) == set(PERMISOS)


@pytest.mark.parametrize("accion,arma,revisa,admin", MATRIZ)
def test_cada_fila_de_la_matriz(accion: Accion, arma: bool, revisa: bool, admin: bool) -> None:
    assert permitido({Rol.ARMA}, accion) is arma
    assert permitido({Rol.REVISA}, accion) is revisa
    assert permitido({Rol.ADMINISTRADOR}, accion) is admin
    # varios roles suman
    assert permitido({Rol.ARMA, Rol.REVISA, Rol.ADMINISTRADOR}, accion) is (arma or revisa or admin)


def test_exigir_rechaza_con_un_mensaje_llano() -> None:
    with pytest.raises(PermisoDenegado, match="no tiene permiso"):
        exigir({Rol.REVISA}, Accion.EDITAR_HOJA)
    exigir({Rol.ARMA}, Accion.EDITAR_HOJA)


def test_los_roles_se_guardan_ordenados_y_sin_repetir() -> None:
    assert texto_de_roles(["revisa", Rol.ARMA, "arma"]) == "arma,revisa"
    assert roles_de("arma,revisa,inventado") == {Rol.ARMA, Rol.REVISA}
    with pytest.raises(ValueError):
        texto_de_roles([])


def test_armar_y_revisar_a_la_vez_se_informa_sin_impedirlo() -> None:
    assert "ella misma armó" in aviso_de_roles({Rol.ARMA, Rol.REVISA})
    assert aviso_de_roles({Rol.ARMA}) is None


# --- la entrada a un caso (R7, H11; spec de membresía §6) ----------------------------------------

YO, OTRA = 7, 8
#: (roles, sin miembros, con miembros y es miembro, con miembros y no es miembro): la tabla de
#: verdad de §6, escrita a mano, no derivada de `EXENTOS_DE_MEMBRESIA`.
ENTRADA = (
    (frozenset({Rol.ARMA}), True, True, False),
    (frozenset({Rol.REVISA}), True, True, True),
    (frozenset({Rol.ADMINISTRADOR}), True, True, True),
    (frozenset({Rol.ARMA, Rol.REVISA}), True, True, True),  # exenta por revisar (§12, 5)
    (frozenset({Rol.ARMA, Rol.ADMINISTRADOR}), True, True, True),  # exenta por administrar
    (frozenset(), True, True, False),  # entra, pero `permitido` no le deja ninguna acción
)


@pytest.mark.parametrize("roles,abierta,miembro,ajena", ENTRADA)
def test_cada_fila_de_la_entrada_al_caso(
    roles: frozenset[Rol], abierta: bool, miembro: bool, ajena: bool
) -> None:
    from seguridad.permisos import puede_entrar_al_caso

    assert puede_entrar_al_caso(roles, YO, frozenset()) is abierta
    assert puede_entrar_al_caso(roles, YO, frozenset({YO, OTRA})) is miembro
    assert puede_entrar_al_caso(roles, YO, frozenset({OTRA})) is ajena


def test_la_membresia_no_restringe_a_quien_revisa_ni_a_quien_administra() -> None:
    """Decisión 2 de Eugenio (2026-12-05): basta un rol exento; la exención se escribe una vez."""
    from seguridad.permisos import EXENTOS_DE_MEMBRESIA, exento_de_membresia

    assert frozenset({Rol.REVISA, Rol.ADMINISTRADOR}) == EXENTOS_DE_MEMBRESIA
    assert exento_de_membresia([Rol.ARMA, Rol.REVISA]) is True
    assert exento_de_membresia(iter([Rol.ADMINISTRADOR])) is True
    assert exento_de_membresia([Rol.ARMA]) is False
    assert exento_de_membresia([]) is False
