"""El informe en markdown de la prueba MaPreX: las secciones de cobertura, derivacion, insumos,
comparativo, hallazgos, atipicos, equipos, revaloracion y salvedades, y `informe_markdown`
(partido de `probar_precios_maprex.py` el 2026-12-09, sin cambiar conducta). Solo da formato: no
siembra ni calcula. `probar_precios_maprex.py` lo reexporta."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))


from core.verification.informe import DECIMALES_PRESENTACION  # noqa: E402
from core.verification.texto import formatear_decimal  # noqa: E402
from scripts.derivar_listas_telecom import (  # noqa: E402
    TASA,
)
from scripts.lista_maprex_usd import CARPETA  # noqa: E402
from scripts.probar_precios_maprex_derivacion import (  # noqa: E402
    _TRUNCADA,
    CIEN,
    DECIMALES_PRECIO,
    ORDEN_TIPOS,
    REF_AYUDANTE_N2,
    VIGENCIA,
    ContrasteEquipo,
    DerivacionCivil,
    _leer_csv,
    bono_ayudante_maprex,
)
from tests.fixtures import apu_linea_base as linea_base  # noqa: E402

if TYPE_CHECKING:
    from scripts.probar_precios_maprex import Resultado, Revaloracion

# ---------------------------------------------------------------------------------------------
# Informe en markdown
# ---------------------------------------------------------------------------------------------


def _m(valor: Decimal) -> str:
    return formatear_decimal(valor, DECIMALES_PRESENTACION)


def _p(valor: Decimal) -> str:
    return formatear_decimal(valor, DECIMALES_PRECIO)


def _pct(valor: Decimal) -> str:
    texto = formatear_decimal(valor, DECIMALES_PRESENTACION)
    return texto if texto.startswith("-") else f"+{texto}"


def _tabla(encabezados: Sequence[str], filas: Sequence[Sequence[object]]) -> list[str]:
    lineas = [
        "| " + " | ".join(encabezados) + " |",
        "|" + "|".join("---" for _ in encabezados) + "|",
    ]
    lineas += ["| " + " | ".join(str(celda) for celda in fila) + " |" for fila in filas]
    return lineas


def _seccion_cobertura(resultado: Resultado) -> list[str]:
    lineas = [
        "## 1. Cobertura del listado crudo `lista_maprex_usd.csv`",
        "",
        "Carga sin confirmar sobre cada base sembrada (la transaccion se deshace).",
        "",
    ]
    lineas += _tabla(
        ("Base", "Filas del archivo", "Casadas", "Desconocidas (2a)", "Rechazadas (2b)"),
        [
            (c.base, c.filas, c.casados, len(c.desconocidos), len(c.rechazados))
            for c in resultado.coberturas
        ],
    )
    rechazos = [
        f"- {c.base}: "
        + ", ".join(f"{r.tipo.value} {r.descripcion!r} ({r.unidad})" for r in c.rechazados)
        for c in resultado.coberturas
        if c.rechazados
    ]
    if rechazos:
        lineas += ["", "Rechazadas por unidad no equivalente (flujo 2b):", "", *rechazos]
    return lineas


def _seccion_derivacion(derivacion: DerivacionCivil) -> list[str]:
    lineas = [
        "### Lista civil derivada de `referencia_civil.csv`",
        "",
        f"{len(derivacion.filas)} filas casadas (materiales y mano de obra); "
        f"{len(derivacion.excluidas)} excluidas.",
        "",
    ]
    lineas += _tabla(
        ("Tipo", "Insumo del catalogo", "Unidad", "USD", "Ref MaPreX", "Descripcion MaPreX"),
        [
            (
                f.tipo,
                f.insumo,
                f.unidad or "(jornal)",
                _p(f.precio),
                f.ref_maprex,
                f.descripcion_maprex,
            )
            for f in derivacion.filas
        ],
    )
    lineas += ["", "Excluidas:", ""]
    lineas += _tabla(
        ("Tipo", "Descripcion MaPreX", "Ref", "Equivalente de", "Motivo"),
        [
            (e.tipo, e.descripcion_maprex, e.ref_maprex, e.equivalente, e.motivo)
            for e in derivacion.excluidas
        ],
    )
    return lineas


def _seccion_insumos(revaloracion: Revaloracion) -> list[str]:
    lineas = ["#### Cobertura de insumos del presupuesto", ""]
    lineas += _tabla(
        ("Tipo", "Insumos en los APU", "Con precio nuevo", "Sin revalorar"),
        [
            (
                tipo,
                revaloracion.insumos_presupuesto.get(tipo, 0),
                revaloracion.insumos_revalorados.get(tipo, 0),
                revaloracion.insumos_presupuesto.get(tipo, 0)
                - revaloracion.insumos_revalorados.get(tipo, 0),
            )
            for tipo in ORDEN_TIPOS
        ],
    )
    return lineas


def _seccion_comparativo(revaloracion: Revaloracion, solo_cambios: bool = False) -> list[str]:
    comparativo = revaloracion.comparativo
    filas = [
        (
            fila.codigo_partida,
            fila.descripcion,
            _m(fila.pu_anterior),
            _m(fila.pu_nuevo),
            _pct(fila.variacion_pct),
            _pct(fila.incidencia_pct),
        )
        for fila in comparativo.tabla.itertuples(index=False)
        if not solo_cambios or fila.pu_nuevo != fila.pu_anterior
    ]
    filas.append(
        (
            "**Total**",
            "",
            _m(comparativo.total_anterior),
            _m(comparativo.total_nuevo),
            _pct(comparativo.variacion_pct),
            _pct(comparativo.variacion_pct),
        )
    )
    titulo = "#### Comparativo por partida"
    if solo_cambios:
        titulo += f" (solo las que cambian, de {len(comparativo.tabla)} renglones)"
    lineas = [titulo, ""]
    lineas += _tabla(
        ("Partida", "Descripcion", "PU anterior", "PU nuevo", "Variacion %", "Incidencia %"),
        filas,
    )
    lineas += [
        "",
        f"Insumos con precio cambiado por la lista: {comparativo.insumos_afectados}. "
        f"`IncidenciaCambio` registradas para las partidas de este presupuesto: "
        f"{revaloracion.incidencias}.",
    ]
    return lineas


def _severidades(hallazgos: Sequence) -> str:
    """`2 ERROR, 1 INFO`: cuantos hallazgos de cada severidad, o `-` si no hay."""
    conteo: dict[str, int] = {}
    for hallazgo in hallazgos:
        conteo[hallazgo.severidad.name] = conteo.get(hallazgo.severidad.name, 0) + 1
    return ", ".join(f"{n} {severidad}" for severidad, n in conteo.items()) or "-"


def _seccion_hallazgos(revaloracion: Revaloracion) -> list[str]:
    """Las siete reglas evaluadas, y los codigos que no son regla (ATIPICO, PENDIENTE)."""
    antes = revaloracion.informe_anterior.por_regla()
    despues = revaloracion.informe_nuevo.por_regla()
    filas = [(codigo, nombre) for codigo, nombre in revaloracion.informe_nuevo.reglas_evaluadas]
    evaluadas = {codigo for codigo, _ in filas}
    filas += [
        (codigo, "(no es regla)") for codigo in sorted((set(antes) | set(despues)) - evaluadas)
    ]
    lineas = ["#### Hallazgos por regla", ""]
    lineas += _tabla(
        ("Regla", "Nombre", "Antes", "Despues", "Severidades despues"),
        [
            (
                codigo,
                nombre,
                len(antes.get(codigo, ())),
                len(despues.get(codigo, ())),
                _severidades(despues.get(codigo, ())),
            )
            for codigo, nombre in filas
        ],
    )
    lineas += [
        "",
        f"Antes: {'CUMPLE' if revaloracion.informe_anterior.cumple else 'NO CUMPLE'}; "
        f"despues: {'CUMPLE' if revaloracion.informe_nuevo.cumple else 'NO CUMPLE'}.",
    ]
    return lineas


def _minimo_observaciones() -> int | None:
    """El minimo de variaciones del detector de `ml` (sin el extra, no se sabe: `None`)."""
    try:
        from ml.anomaly import MINIMO_OBSERVACIONES
    except ImportError:
        return None
    return MINIMO_OBSERVACIONES


def _seccion_atipicos(revaloracion: Revaloracion) -> list[str]:
    lineas = ["#### Atipicos", ""]
    if not revaloracion.detector:
        lineas.append(
            "Sin detector: el extra `ml` no esta instalado, la revaloracion corrio con "
            "`detectar_atipicos=None` y el informe no puede traer hallazgos ATIPICO."
        )
        return lineas
    lineas.append(
        f"Variaciones en el historico al revalorar: {revaloracion.variaciones_historico}."
    )
    minimo = _minimo_observaciones()
    if minimo is not None and revaloracion.variaciones_historico < minimo:
        lineas.append(
            f"Con menos de {minimo} variaciones el detector no marca nada "
            "(`ml.anomaly.MINIMO_OBSERVACIONES`): no hay comportamiento observado que contrastar."
        )
    elif revaloracion.marcas:
        lineas += [""]
        lineas += _tabla(
            (
                "Insumo",
                "Precio anterior",
                "Precio nuevo",
                "Variacion %",
                "Puntaje",
                "Cambio de esta lista",
            ),
            [
                (
                    m.insumo,
                    _p(m.precio_anterior),
                    _p(m.precio_nuevo),
                    _pct(m.variacion * CIEN),
                    f"{m.puntaje:.3f}",
                    "si" if m.de_esta_lista else "no",
                )
                for m in revaloracion.marcas
            ],
        )
    else:
        lineas.append("El detector no marco ninguna variacion.")
    lineas += ["", f"Hallazgos ATIPICO en el informe nuevo: {revaloracion.atipicos_en_informe}."]
    return lineas


def _seccion_equipos(contrastes: Sequence[ContrasteEquipo]) -> list[str]:
    lineas = [
        "### Contraste de equipos (no se cargan; ruling C6-9)",
        "",
        "Tarifa diaria del APU = precio x depreciacion; tarifa diaria MaPreX = Precio/Alq. x "
        "Cop/Depr. (la columna Total de `equipos.pdf`).",
        "",
    ]
    lineas += _tabla(
        (
            "Equipo",
            "Partidas",
            "Precio APU",
            "Depr. APU",
            "Tarifa APU",
            "Ref",
            "Precio/Alq. MaPreX",
            "Factor MaPreX",
            "Tarifa MaPreX",
            "MaPreX / APU",
        ),
        [
            (
                c.equipo,
                ", ".join(c.partidas),
                _m(c.precio_apu),
                formatear_decimal(c.depreciacion_apu),
                _p(c.tarifa_apu),
                c.ref_maprex,
                _m(c.precio_alq_maprex),
                formatear_decimal(c.factor_maprex),
                _p(c.tarifa_maprex),
                formatear_decimal(c.tarifa_maprex / c.tarifa_apu, DECIMALES_PRESENTACION)
                if c.tarifa_apu
                else "-",
            )
            for c in contrastes
        ],
    )
    return lineas


def _seccion_revaloracion(revaloracion: Revaloracion, solo_cambios: bool = False) -> list[str]:
    lineas = [
        f"### {revaloracion.caso} -> {revaloracion.codigo_nuevo}",
        "",
        f"Lista `{revaloracion.lista}`: {revaloracion.filas_lista} filas; desconocidas al "
        f"cargarla: {len(revaloracion.desconocidos)}.",
        "",
    ]
    for parte in (
        _seccion_insumos(revaloracion),
        _seccion_comparativo(revaloracion, solo_cambios),
        _seccion_hallazgos(revaloracion),
        _seccion_atipicos(revaloracion),
    ):
        lineas += [*parte, ""]
    return lineas


def _truncadas() -> dict[str, list[str]]:
    """Las Ref de cada `referencia_*.csv` cuya nota declara la descripcion truncada en el PDF."""
    truncadas: dict[str, list[str]] = {}
    for ruta in sorted(CARPETA.glob("referencia_*.csv")):
        refs = [fila["ref_maprex"] for fila in _leer_csv(ruta) if _TRUNCADA in fila["notas"]]
        if refs:
            truncadas[ruta.name] = refs
    return truncadas


def _seccion_salvedades(resultado: Resultado) -> list[str]:
    truncadas = _truncadas()
    bono = linea_base.PARAMETROS_LINEA_BASE.bono_alimentacion
    return [
        "## 5. Salvedades",
        "",
        "- Los casos son didacticos (NORMAS.md §1): esto mide su sensibilidad a precios de "
        "referencia publicados, no el costo de ninguna obra.",
        f"- El bono de alimentacion no se revalora: es un parametro de costo "
        f"(`ParametrosCosto.bono_alimentacion` = {_m(bono)} USD por obrero y dia), no un precio "
        f"de la lista; MaPreX trae {_p(bono_ayudante_maprex())} USD/dia para el Ayudante N2 "
        f"(Ref {REF_AYUDANTE_N2}, bono_bs de `referencia_civil.csv` a la tasa {TASA}), que solo "
        "entraria como escenario (UC-08).",
        "- Vigencia unica 2026-07-09 para la lista civil derivada, aunque la mano de obra de "
        "MaPreX es del 01/07/2026.",
        f"- Tasa 633,3644 Bs/USD al 01/07/2026; cada `precio_usd` de `referencia_civil.csv` que "
        f"se usa se verifico contra su `precio_bs` con la tasa {TASA}.",
        "- No se convierte ninguna unidad: una fila cuya unidad MaPreX no equivale a la del "
        "catalogo se excluye y se reporta (`sco` no es alias de `saco` en "
        "`core.contracts.unidades`).",
        "- Los equipos no se revaloran (C6-9): su Precio/Alq. MaPreX no es una tarifa diaria "
        "sin el factor Cop/Depr.; se contrastan aparte.",
        f"- Descripciones truncadas por el propio PDF de MaPreX "
        f"({sum(len(refs) for refs in truncadas.values())}), conservadas tal cual: "
        + (
            "; ".join(f"{archivo}: {', '.join(refs)}" for archivo, refs in truncadas.items())
            if truncadas
            else "ninguna"
        )
        + ". Una lista que las cite casa solo con un catalogo sembrado con la misma grafia.",
    ]


def informe_markdown(resultado: Resultado) -> str:
    """Las tablas del resultado en markdown; montos redondeados solo aqui."""
    lineas = [
        "# Prueba con precios de referencia publicados (MaPreX jul-2026 y tabulador CIV)",
        "",
        f"Tasa {TASA} Bs/USD (01/07/2026). Vigencia de la lista civil derivada y de la telecom: "
        f"{VIGENCIA.isoformat()}. Detector de atipicos: "
        + ("`ml.anomaly.precios_atipicos`." if resultado.detector else "ninguno (sin extra `ml`)."),
        "",
        *_seccion_cobertura(resultado),
        "",
        "## 2. Civil: presupuesto 001 de la linea base",
        "",
        *_seccion_derivacion(resultado.derivacion),
        "",
        *_seccion_revaloracion(resultado.civil),
        *_seccion_equipos(resultado.equipos),
        "",
        "## 3. Telecom: TC-001 y TC-002 (ARENAZA) con la lista MaPreX telecom",
        "",
    ]
    for revaloracion in resultado.telecom:
        lineas += _seccion_revaloracion(revaloracion, solo_cambios=True)
    lineas += [
        "## 4. Industrial y sistemas: comprobacion de la siembra",
        "",
    ]
    lineas += _tabla(
        (
            "Caso",
            "Lista",
            "Filas",
            "Desconocidas",
            "Insumos afectados",
            "Total anterior",
            "Total nuevo",
            "Flujo 3a",
        ),
        [
            (
                c.caso,
                c.lista,
                c.filas,
                c.desconocidos,
                c.insumos_afectados,
                _m(c.total_anterior),
                _m(c.total_nuevo),
                "si" if c.flujo_3a else "NO",
            )
            for c in resultado.comprobaciones
        ],
    )
    lineas += ["", *_seccion_salvedades(resultado), ""]
    return "\n".join(lineas)
