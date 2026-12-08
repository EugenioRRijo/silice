"""El Estado de cada fila del espacio y de cada ítem, según los hallazgos del informe."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING

from adapters.espacio import Espacio
from aplicacion.hoja.items import claves_de_items
from aplicacion.hoja.modelo import PREFIJO_ORIGEN_IA, TEXTO_OK, TEXTO_PENDIENTE, EstadoFila
from core.budget import CODIGO_PENDIENTE
from core.contracts import ItemComputo, Severidad

if TYPE_CHECKING:
    from core.contracts.verificacion import Hallazgo
    from core.verification.informe import InformeAuditoria


# --- Estado por fila ----------------------------------------------------------------------------

_PREFIJO_ESP = "esp_"


def _claves_de_filas(espacio: Espacio) -> list[str]:
    return (
        [f"esp_ambientes:{a.id}" for a in espacio.ambientes]
        + [f"esp_fuentes:{f.id}" for f in espacio.fuentes]
        + [f"esp_puntos:{p.id}" for p in espacio.puntos]
    )


def _claves_citadas(origen_ids: Iterable[str]) -> list[str]:
    """Las claves `esp_*` de unos `origen_ids`, tambien dentro de un `origen_id` compuesto.

    Un item de la derivacion separa sus fuentes con «;» (y un resumen `+N`); el hallazgo de una
    regla del nucleo cita ese texto entero.
    """
    return [
        trozo.strip()
        for origen in origen_ids
        for trozo in origen.split(";")
        if trozo.strip().startswith(_PREFIJO_ESP)
    ]


def estado_de_filas(espacio: Espacio, informe: InformeAuditoria) -> dict[str, EstadoFila]:
    """El Estado de cada fila editable (ambiente, fuente, punto): el peor hallazgo que la toca.

    La clave es la de `adapters.espacio.clave_esp` (`esp_puntos:P1`). Una fila sin hallazgos es
    `EstadoFila(None, TEXTO_OK)`. Los hallazgos de una fila van agrupados por severidad, de la
    mas grave a la menos, cada severidad con su rotulo una sola vez: `ADVERTENCIA: a; b`.

    Un item sin APU en el catalogo (hallazgo `PENDIENTE` del nucleo, ERROR) no es un error de la
    medida: la fila lo dice aparte, `PENDIENTE: sin APU en el catálogo (AF-SALIDA; ...)`, con las
    partidas que faltan, y va despues del `ERROR:` de medida si lo hay. La severidad de la fila
    sigue siendo la del informe.
    """
    por_fila: dict[str, dict[Severidad, list[str]]] = {}
    sin_apu: dict[str, list[str]] = {}
    for hallazgo in informe.hallazgos:
        for clave in dict.fromkeys(_claves_citadas(hallazgo.origen_ids)):
            if hallazgo.regla == CODIGO_PENDIENTE:
                partida = hallazgo.origen_ids[0]
                if partida not in sin_apu.setdefault(clave, []):
                    sin_apu[clave].append(partida)
                continue
            textos = por_fila.setdefault(clave, {}).setdefault(hallazgo.severidad, [])
            if hallazgo.descripcion not in textos:
                textos.append(hallazgo.descripcion)
    return {
        clave: _estado_de(por_fila.get(clave, {}), sin_apu.get(clave))
        for clave in _claves_de_filas(espacio)
    }


def _estado_de(
    grupos: Mapping[Severidad, Sequence[str]], partidas: Sequence[str] | None
) -> EstadoFila:
    """El Estado de una fila a partir de sus hallazgos por severidad y de sus partidas sin APU."""
    if not grupos and not partidas:
        return EstadoFila(None, TEXTO_OK)
    segmentos = [(s, f"{s.name}: {'; '.join(grupos[s])}") for s in grupos]
    if partidas:
        segmentos.append((Severidad.ERROR, f"{TEXTO_PENDIENTE} ({'; '.join(sorted(partidas))})"))
    # de la mas grave a la menos; a igual severidad la medida va antes que la partida pendiente
    segmentos.sort(key=lambda sg: (-sg[0], sg[1].startswith(TEXTO_PENDIENTE)))
    return EstadoFila(segmentos[0][0], " | ".join(t for _, t in segmentos))


def _con_procedencia(estado: EstadoFila, origen_id: str) -> EstadoFila:
    """La procedencia de una partida propuesta por la IA, junto a su Estado (S4 §5.4)."""
    if not origen_id.startswith(PREFIJO_ORIGEN_IA):
        return estado
    sesion = origen_id.split(":")[1] if origen_id.count(":") >= 2 else "?"
    return replace(estado, texto=f"{estado.texto} | Propuesta de IA (sesion {sesion})")


def estado_de_items(
    items: Sequence[ItemComputo], informe: InformeAuditoria
) -> dict[str, EstadoFila]:
    """El Estado de cada renglon del presupuesto, por su clave (`claves_de_items`).

    Un hallazgo toca un item si cita su `origen_id` o, si no cita ningun renglon de `items`, si el
    informe lo atribuye a su partida (`InformeAuditoria.partida_de`): el que ya cita su renglon no
    se reparte a los demas renglones de la misma partida (E2E-3f de la prueba de punta a punta del
    2026-11-13). Un hallazgo `PENDIENTE` es solo del item que cita (partida y origen). Mismo
    formato que `estado_de_filas`.
    """
    por_origen: dict[str, list[Hallazgo]] = {}
    por_partida: dict[str, list[Hallazgo]] = {}
    pendientes: dict[tuple[str, ...], bool] = {}
    renglones = {item.origen_id for item in items}
    for hallazgo in informe.hallazgos:
        if hallazgo.regla == CODIGO_PENDIENTE:
            pendientes[hallazgo.origen_ids] = True
            continue
        for origen in hallazgo.origen_ids:
            por_origen.setdefault(origen, []).append(hallazgo)
        if renglones.intersection(hallazgo.origen_ids):
            continue
        partida = informe.partida_de(hallazgo)
        if partida is not None:
            por_partida.setdefault(partida, []).append(hallazgo)
    estado: dict[str, EstadoFila] = {}
    for clave, item in zip(claves_de_items(items), items, strict=True):
        grupos: dict[Severidad, list[str]] = {}
        vistos: set[int] = set()
        for hallazgo in [
            *por_origen.get(item.origen_id, ()),
            *por_partida.get(item.codigo_partida, ()),
        ]:
            if id(hallazgo) in vistos:
                continue
            vistos.add(id(hallazgo))
            textos = grupos.setdefault(hallazgo.severidad, [])
            if hallazgo.descripcion not in textos:
                textos.append(hallazgo.descripcion)
        falta_apu = (item.codigo_partida, item.origen_id) in pendientes
        estado[clave] = _con_procedencia(
            _estado_de(grupos, [item.codigo_partida] if falta_apu else None), item.origen_id
        )
    return estado
