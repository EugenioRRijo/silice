"""Pruebas para matar los mutantes sobrevivientes de `core/verification/reglas.py` (pasada 2).

Cada prueba compara el hallazgo COMPLETO (regla, severidad, descripción, impacto, orígenes,
observado y esperado) o el conjunto exacto de hallazgos, con los valores escritos a mano en la
prueba y la cuenta en un comentario. Cada docstring nombra el mutante de la pasada 1 que mata.
Presupuestos construidos y ficticios (`tests/fixtures/mutantes_nucleo.py`).
"""

from __future__ import annotations

from decimal import Decimal

from core.contracts import Hallazgo, OrigenTipo, Severidad
from core.verification import (
    BalanceVolumetrico,
    CierreCurvaInversion,
    CoherenciaDimensional,
    ConciliacionPresupuestoPlan,
    CorrespondenciaEspecificaciones,
    CriterioDepreciacion,
    TrazabilidadGeometrica,
)
from tests.fixtures.mutantes_nucleo import equipo, partida, presupuesto, punto

D = Decimal


# --- R1: la tolerancia relativa es inclusiva ---------------------------------------------------


def _r1(cantidad: str):
    p = partida(
        "P1",
        cantidad,
        origen_tipo=OrigenTipo.REGLA,
        regla="largo",
        parametros={"largo": D("1000")},
    )
    return TrazabilidadGeometrica().evaluar(presupuesto(p))


def test_r1_la_diferencia_igual_a_la_tolerancia_pasa():
    """Mata 123 (`<= -> <`). Tolerancia 0,001 sobre 1000 = 1,000; la cantidad 1001 difiere en
    exactamente 1 y pasa; la 999 también (|999 - 1000| = 1)."""
    assert _r1("1001") == []
    assert _r1("999") == []


def test_r1_un_centesimo_mas_alla_de_la_tolerancia_es_error_con_su_impacto():
    """Mata 123 (`<= -> <`) por el lado contrario y fija el impacto: 1001,01 - 1000 = 1,01 > 1,000;
    impacto = 1,01 x PU 10 = 10,10."""
    assert _r1("1001.01") == [
        Hallazgo(
            regla="R1",
            severidad=Severidad.ERROR,
            descripcion=(
                "la cantidad de P1 es 1001.01 m, pero su regla 'largo' evaluada con los "
                "parametros declarados da 1000 m"
            ),
            impacto=D("10.10"),
            origen_ids=("fila-P1",),
            valor_observado=D("1001.01"),
            valor_esperado=D("1000"),
        )
    ]


# --- R2: el impacto es el valor absoluto de acumulado - corrido --------------------------------


def test_r2_el_impacto_es_acumulado_menos_suma_corrida():
    """Mata 283 (`- -> +`). Periodo P1: monto 100 y acumulado 150 -> corrido 100; impacto
    |150 - 100| = 50 (con `+` sería 250). El total 15 x 10 = 150 cierra con la curva."""
    p = partida("P1", "15", pu="10")
    hallazgos = CierreCurvaInversion().evaluar(presupuesto(p, curva=(punto("P1", "100", "150"),)))
    assert hallazgos == [
        Hallazgo(
            regla="R2",
            severidad=Severidad.ERROR,
            descripcion=(
                "el acumulado del periodo 'P1' es 150 y la suma corrida de los montos da 100"
            ),
            impacto=D("50"),
            valor_observado=D("150"),
            valor_esperado=D("100"),
        )
    ]


# --- R3: cómo se cita la unidad del cómputo ----------------------------------------------------


def test_r3_cita_la_unidad_original_solo_si_difiere_de_la_normalizada():
    """Mata 346 (`and -> or`). Sin directiva `_unidad_original` se cita `'m'`; con la directiva
    igual a la unidad, también `'m'`; con `ml` (normalizada a `m`) se cita `'ml' (normalizada 'm')`.
    Con `or` los dos primeros dirían `None (normalizada 'm')` y `'m' (normalizada 'm')`."""
    sin = partida("P1", "1", unidad="m", unidad_apu="m2")
    igual = partida(
        "P2", "1", unidad="m", unidad_apu="m2", especificaciones={"_unidad_original": "m"}
    )
    otra = partida(
        "P3", "1", unidad="ml", unidad_apu="m2", especificaciones={"_unidad_original": "ml"}
    )
    resto = (
        "y su APU esta definido en 'm2': no son la misma unidad, "
        "el precio unitario no aplica a esa cantidad"
    )
    esperado = [
        ("P1", f"la partida P1 se computa en 'm' {resto}"),
        ("P2", f"la partida P2 se computa en 'm' {resto}"),
        ("P3", f"la partida P3 se computa en 'ml' (normalizada 'm') {resto}"),
    ]
    hallazgos = CoherenciaDimensional().evaluar(presupuesto(sin, igual, otra))
    assert [(h.origen_ids[0], h.descripcion) for h in hallazgos] == [
        (f"fila-{codigo}", descripcion) for codigo, descripcion in esperado
    ]
    assert all(h.severidad is Severidad.ERROR and h.regla == "R3" for h in hallazgos)


# --- R4: la contradicción citada y la comparación por unidad ----------------------------------


def test_r4_cita_la_primera_contradiccion_del_texto_en_su_orden():
    """Mata 437 (`0 -> 1`) y 424 (`!= -> ==`). La especificación `3/4 pulg` contradice a `4 pulg`
    (descripción del APU, primero) y a `2 pulg` (línea de equipo, después): se cita la primera."""
    p = partida(
        "P1",
        "1",
        especificaciones={"diametro": "3/4 pulg"},
        descripcion_apu="Tubo PVC 4 pulg",
        equipos=(equipo("Codo 2 pulg", "0.5"),),
    )
    assert CorrespondenciaEspecificaciones().evaluar(presupuesto(p)) == [
        Hallazgo(
            regla="R4",
            severidad=Severidad.ERROR,
            descripcion=(
                "la especificacion 'diametro' de P1 declara 3/4 pulg y el texto de su APU dice "
                "4 pulg: contradiccion entre el computo y la partida que lo costea"
            ),
            origen_ids=("fila-P1",),
        )
    ]


def test_r4_una_magnitud_de_otra_unidad_no_contradice():
    """Mata 424 (`== -> !=`, `and -> or`). `6 m` frente a un texto que solo dice `4 pulg`: las
    unidades difieren, no hay contradicción y la especificación queda «no contrastable» (INFO)."""
    p = partida("P1", "1", especificaciones={"largo": "6 m"}, descripcion_apu="Tubo PVC 4 pulg")
    assert CorrespondenciaEspecificaciones().evaluar(presupuesto(p)) == [
        Hallazgo(
            regla="R4",
            severidad=Severidad.INFO,
            descripcion=(
                "la especificacion 'largo' = '6 m' de P1 no aparece en el texto de su APU: "
                "no es contrastable"
            ),
            origen_ids=("fila-P1",),
        )
    ]


# --- R5: balance volumétrico -------------------------------------------------------------------


def _r5(cantidad_b: str, **especificaciones: str):
    a = partida("P-A", "100")
    b = partida(
        "P-B", cantidad_b, pu="10", especificaciones={"_balance": "{P-A}", **especificaciones}
    )
    return BalanceVolumetrico().evaluar(presupuesto(a, b))


def test_r5_el_error_cuantifica_el_exceso_y_cita_la_tolerancia_en_por_ciento():
    """Mata 553 (`- -> +`), 561 (`* -> /`) y 563 (`* -> /`). P-B declara 120 y el balance
    `{P-A}` da 100; diferencia 120 - 100 = 20 > 5 % de 100; impacto 20 x 10 = 200; tolerancia
    0,05 x 100 = 5 %. Con `+` la diferencia sería 220 y con `/` el impacto 2."""
    assert _r5("120") == [
        Hallazgo(
            regla="R5",
            severidad=Severidad.ERROR,
            descripcion=(
                "la partida P-B declara 120 m y su balance '{P-A}' da 100 m con las cantidades "
                "del presupuesto (tolerancia 5 %)"
            ),
            impacto=D("200"),
            origen_ids=("fila-P-B", "fila-P-A"),
            valor_observado=D("120"),
            valor_esperado=D("100"),
        )
    ]


def test_r5_la_tolerancia_del_sistema_es_inclusiva_en_su_borde():
    """Mata 123 (`<= -> <`), la frontera de `_dentro_de_tolerancia`: 105 = 100 + 5 % pasa;
    105,01 no, con impacto (105,01 - 100) x 10 = 50,10."""
    assert _r5("105") == []
    (hallazgo,) = _r5("105.01")
    assert (hallazgo.regla, hallazgo.severidad) == ("R5", Severidad.ERROR)
    assert hallazgo.impacto == D("50.10")
    assert (hallazgo.valor_observado, hallazgo.valor_esperado) == (D("105.01"), D("100"))
    assert hallazgo.origen_ids == ("fila-P-B", "fila-P-A")


def test_r5_una_tolerancia_declarada_en_cero_es_valida():
    """Mata 597 (`< -> <=`). `_tolerancia = 0` no es negativa: se respeta, sin aviso, y 101 frente
    a 100 es error con impacto 1 x 10 = 10 y «tolerancia 0 %». Con `<=` se descartaría con un
    aviso y se usaría 5 %, bajo el cual 101 pasaría."""
    assert _r5("101", _tolerancia="0") == [
        Hallazgo(
            regla="R5",
            severidad=Severidad.ERROR,
            descripcion=(
                "la partida P-B declara 101 m y su balance '{P-A}' da 100 m con las cantidades "
                "del presupuesto (tolerancia 0 %)"
            ),
            impacto=D("10"),
            origen_ids=("fila-P-B", "fila-P-A"),
            valor_observado=D("101"),
            valor_esperado=D("100"),
        )
    ]


def test_r5_una_tolerancia_negativa_se_avisa_y_se_usa_la_del_sistema():
    """Contraste de 597 (`< -> <=`), que mata la prueba del cero: -0,01 es inválida ->
    ADVERTENCIA y tolerancia 5 %."""
    assert _r5("101", _tolerancia="-0.01") == [
        Hallazgo(
            regla="R5",
            severidad=Severidad.ADVERTENCIA,
            descripcion=(
                "P-B declara una tolerancia de balance no numerica ('-0.01'); se usa la del "
                "sistema (0.05)"
            ),
            origen_ids=("fila-P-B",),
        )
    ]


# --- R6: el orden de los factores en el detalle -----------------------------------------------


def test_r6_ordena_los_factores_empatados_por_su_valor_y_no_por_los_codigos():
    """Mata 639 (`0 -> 1`). El insumo `mezcladora` lleva 0,1 en Z-1 y 0,2 en A-1 (un APU cada
    uno): con el mismo tamaño de grupo manda el factor, así que el detalle dice
    `0.1 en Z-1; 0.2 en A-1`. Ordenando por los códigos saldría A-1 primero."""
    z = partida("Z-1", "1", equipos=(equipo("Mezcladora", "0.1"),))
    a = partida("A-1", "1", equipos=(equipo("Mezcladora", "0.2"),))
    assert CriterioDepreciacion().evaluar(presupuesto(z, a)) == [
        Hallazgo(
            regla="R6",
            severidad=Severidad.ERROR,
            descripcion=(
                "el insumo 'mezcladora' lleva 2 factores de depreciacion distintos: "
                "0.1 en Z-1; 0.2 en A-1. El criterio de amortizacion no esta declarado y la "
                "imputacion no es reproducible"
            ),
            origen_ids=("Z-1", "A-1"),
        )
    ]


# --- R7: la tolerancia del plan es inclusiva ---------------------------------------------------


def _r7(monto: str):
    p = partida("P1", "10", pu="10")  # total 10 x 10 = 100
    return ConciliacionPresupuestoPlan().evaluar(
        presupuesto(p, curva=(punto("Mes 1 [P1]", monto, monto),))
    )


def test_r7_una_diferencia_de_un_centimo_pasa_y_de_dos_centimos_no():
    """Mata 755 (`<= -> <`). Tolerancia 0,01: 100,01 - 100 = 0,01 y 99,99 - 100 = -0,01 pasan;
    100,02 - 100 = 0,02 es error con impacto 0,02."""
    assert _r7("100.01") == []
    assert _r7("99.99") == []
    assert _r7("100.02") == [
        Hallazgo(
            regla="R7",
            severidad=Severidad.ERROR,
            descripcion=(
                "el plan de trabajo asigna 100.02 USD a 'Mes 1 [P1]' y el presupuesto asigna "
                "100 USD a P1: difieren en 0.02 USD"
            ),
            impacto=D("0.02"),
            origen_ids=("fila-P1",),
            valor_observado=D("100.02"),
            valor_esperado=D("100"),
        )
    ]
