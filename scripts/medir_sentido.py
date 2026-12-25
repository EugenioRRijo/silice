"""Mide un revisor de sentido sobre el banco de la capacidad B (C2, tarjeta E0-04).

Herramienta LOCAL de la Etapa 0: carga y valida el banco (`scripts/medicion_ia/banco_sentido.py`),
pasa cada libro por el revisor, empareja sus avisos con la clave de la siembra y mide, con el
intervalo de Wilson al 95 % y en coma decimal (protocolo de evaluación, §4.5):

- la **detección** por tipo y total: errores sembrados con un aviso del MISMO tipo en su partida.
  Los de un tipo que agregó quien sembró (§4.3) van en su propia fila y cuentan en el total;
- los **falsos avisos**: avisos (uno por partida y tipo) que no están en la clave, sobre los
  avisos emitidos;
- el **kappa por partida** contra la clave (sanas incluidas), con la prevalencia y el acuerdo
  bruto, con `kappa_por_partida` de `scripts/medir_partidas.py`.

**El emparejamiento** (una sola regla, en `medir`): varios avisos de la misma partida y el mismo
tipo cuentan una vez; un aviso `partida_duplicada` sobre el par de una duplicada sembrada se le
acredita a la duplicada (las dos filas son la misma partida repetida, y no se castiga avisar la
otra); un aviso de otro tipo en una partida sembrada es un falso aviso, vaya solo o junto al
correcto, y sí cuenta como «señalada» en el kappa, que es por partida; `con_otro_tipo` cuenta las
partidas sembradas que recibieron SOLO avisos de otro tipo (las vio, pero no supo qué tenían); un
aviso que no cae en ninguna partida del libro se informa aparte y no entra en ninguna cifra.

**No llama a ninguna IA.** «palabras_clave» es la línea base
(`scripts/medicion_ia/linea_base_sentido.py`). «ia», el `RevisorIA` del producto (T10), está en
`REVISORES` con el mismo contrato, pero se mide con `ejecutar_ia`: sobre la ronda COMPLETA de la
corrida (`scripts/medicion_ia/sentido_ia.py`, que reproduce las grabaciones sin red ni costo),
con sus k corridas, la detección de cada una, su media (pass@1), la estabilidad pass^k (los
sembrados señalados en LAS k corridas, protocolo §4.5), el costo por libro (RF-242) y el
manifiesto de la corrida (`manifiesto_de_b`, protocolo §4.6).

Es un banco de DESARROLLO: su cifra es una COTA OPTIMISTA, no la de la tesis (protocolo §4.3).
Solo los errores de entrada (banco, destino o revisor) devuelven el código 2.

    uv run python scripts/medir_sentido.py --banco tests/fixtures/sentido --salida D:/medicion
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from asistente.cotizaciones.casos_construidos import MARCA_DE_EVALUACION  # noqa: E402
from asistente.experimento.metricas import wilson  # noqa: E402
from asistente.sentido.revisor import TopesDeRevision  # noqa: E402
from asistente.sentido.servicio import CostoDelLibro  # noqa: E402
from scripts.medicion_ia import (  # noqa: E402
    TIPO_AGREGADO,
    TIPOS_SENTIDO,
    Aviso,
    DestinoInvalido,
    ErrorSembrado,
    PartidaVista,
    Revisor,
    TipoSentido,
    destino_seguro,
    huella_lf,
)
from scripts.medicion_ia.banco_sentido import (  # noqa: E402
    BancoCargado,
    BancoInvalido,
    cargar_banco,
)
from scripts.medicion_ia.capa_gratuita import CORTE_DEL_PRODUCTO  # noqa: E402
from scripts.medicion_ia.linea_base_sentido import RevisorPorPalabrasClave  # noqa: E402
from scripts.medicion_ia.sentido_ia import RondaDeSentido  # noqa: E402
from scripts.medir_auditoria_libro import (  # noqa: E402
    decimal_coma,
    intervalo_wilson,
    porcentaje_de,
)
from scripts.medir_partidas import (  # noqa: E402
    ClasificacionSilice,
    KappaPartidas,
    kappa_por_partida,
)


class RevisorConGrabaciones(RuntimeError):  # noqa: N818 (nombre de dominio)
    """El revisor «ia» se mide con las grabaciones de la corrida (`ejecutar_ia`)."""


class ManifiestoQueNoCuadra(ValueError):  # noqa: N818 (nombre de dominio)
    """El manifiesto de la corrida da otra huella que el banco medido para una misma clave."""


class MedicionIncompleta(RuntimeError):  # noqa: N818 (nombre de dominio)
    """La ronda todavía tiene peticiones por enviar: medir ahora daría una cifra parcial."""


def _ia_con_grabaciones() -> Revisor:
    raise RevisorConGrabaciones(
        "El revisor «ia» se mide con las grabaciones de la corrida oficial: corra «uv run python "
        "-m scripts.medicion_ia.peldano_3 medir --carpeta <carpeta de la corrida>» (o arme la "
        "ronda con `ronda_de_sentido`, scripts/medicion_ia/sentido_ia.py, y, completa, mídala "
        "con `ejecutar_ia`). Así no se llama a ninguna IA al medir."
    )


#: Los revisores que se pueden medir, por nombre: cada uno cumple `Revisor`. Ninguno llama a un
#: modelo de lenguaje al medir: «ia» (el `RevisorIA` de la capacidad B, T10) reproduce las
#: grabaciones de la corrida y por eso se mide con `ejecutar_ia`.
REVISORES: dict[str, Callable[[], Revisor]] = {
    "palabras_clave": RevisorPorPalabrasClave,
    "ia": _ia_con_grabaciones,
}

_LINEA_BASE = RAIZ / "scripts" / "medicion_ia" / "linea_base_sentido.py"


class RevisorDesconocido(ValueError):  # noqa: N818 (nombre de dominio)
    """El revisor pedido no está en `REVISORES`."""


# --- la medición (pura) -------------------------------------------------------------------------


@dataclass(frozen=True)
class Medicion:
    """Lo medido. `por_tipo` va por tipo: (detectados, sembrados)."""

    por_tipo: Mapping[str, tuple[int, int]]
    con_otro_tipo: int
    avisos: int
    falsos: int
    fuera_de_partida: int
    kappa: KappaPartidas
    partidas: int
    con_error: int

    @property
    def total(self) -> tuple[int, int]:
        return (
            sum(d for d, _ in self.por_tipo.values()),
            sum(s for _, s in self.por_tipo.values()),
        )


def _emparejados(
    libro: str, filas: set[int], clave: Sequence[ErrorSembrado], avisos: Sequence[Aviso]
) -> tuple[set[tuple[str, int, str]], int]:
    """Los avisos del libro como (libro, fila, tipo), sin repetir y con la duplicada avisada en su
    par acreditada a la duplicada; y cuántos no caen en ninguna partida."""
    par_de = {
        e.par: e.fila for e in clave if e.libro == libro and e.tipo is TipoSentido.PARTIDA_DUPLICADA
    }
    dados: set[tuple[str, int, str]] = set()
    fuera = 0
    for a in avisos:
        if a.fila not in filas:
            fuera += 1
            continue
        fila = par_de.get(a.fila, a.fila) if a.tipo is TipoSentido.PARTIDA_DUPLICADA else a.fila
        dados.add((libro, fila, a.tipo))
    return dados, fuera


def _todos_emparejados(
    libros: Mapping[str, Sequence[PartidaVista]],
    clave: Sequence[ErrorSembrado],
    avisos: Mapping[str, Sequence[Aviso]],
) -> tuple[set[tuple[str, int, str]], int]:
    """Los avisos de todos los libros emparejados (`_emparejados`) y los que caen fuera."""
    dados: set[tuple[str, int, str]] = set()
    fuera = 0
    for libro, partidas in libros.items():
        del_libro, f = _emparejados(libro, {p.fila for p in partidas}, clave, avisos.get(libro, ()))
        dados |= del_libro
        fuera += f
    return dados, fuera


def estabilidad(
    libros: Mapping[str, Sequence[PartidaVista]],
    clave: Sequence[ErrorSembrado],
    por_corrida: Sequence[Mapping[str, Sequence[Aviso]]],
) -> tuple[int, int]:
    """Pass^k (protocolo §4.5): (los errores sembrados señalados en LAS k corridas, los errores
    sembrados), con el emparejamiento de `medir`."""
    sembrados = {(e.libro, e.fila, e.tipo) for e in clave}
    estables = set(sembrados)
    for avisos in por_corrida:
        estables &= _todos_emparejados(libros, clave, avisos)[0]
    return len(estables), len(sembrados)


def medir(
    libros: Mapping[str, Sequence[PartidaVista]],
    clave: Sequence[ErrorSembrado],
    avisos: Mapping[str, Sequence[Aviso]],
) -> Medicion:
    """Empareja los avisos de cada libro con la clave y mide (ver el docstring del módulo)."""
    sembrados = {(e.libro, e.fila, e.tipo) for e in clave}
    agregados = (TIPO_AGREGADO,) if any(e.tipo == TIPO_AGREGADO for e in clave) else ()
    dados, fuera = _todos_emparejados(libros, clave, avisos)
    con_aviso = {(lib, fila) for lib, fila, _ in dados}
    todas = [(lib, p.fila) for lib, partidas in libros.items() for p in partidas]
    con_error = {(e.libro, e.fila) for e in clave}
    kappa = kappa_por_partida(
        {i: par in con_error for i, par in enumerate(todas)},
        ClasificacionSilice(
            partidas=tuple(range(len(todas))),
            con_error=frozenset(i for i, par in enumerate(todas) if par in con_aviso),
            sin_partida=(),
        ),
    )
    return Medicion(
        por_tipo={
            t: (
                sum(1 for s in sembrados if s[2] == t and s in dados),
                sum(1 for s in sembrados if s[2] == t),
            )
            for t in (*TIPOS_SENTIDO, *agregados)
        },
        con_otro_tipo=sum(
            1
            for e in clave
            if (e.libro, e.fila) in con_aviso and (e.libro, e.fila, e.tipo) not in dados
        ),
        avisos=len(dados),
        falsos=len(dados - sembrados),
        fuera_de_partida=fuera,
        kappa=kappa,
        partidas=len(todas),
        con_error=len(con_error),
    )


# --- el informe ----------------------------------------------------------------------------------


def _proporcion(aciertos: int, total: int) -> dict[str, object]:
    return {
        "aciertos": aciertos,
        "total": total,
        "porcentaje": porcentaje_de(aciertos, total),
        "intervalo_wilson_95": list(wilson(aciertos, total)) if total else None,
    }


def _manifiesto(cargado: BancoCargado) -> dict[str, object]:
    return {
        "semilla_banco": cargado.semilla,
        "marca_del_banco": cargado.marca,
        "sha256_indice": huella_lf(cargado.ruta_indice),
        "sha256_clave": huella_lf(cargado.ruta_clave),
        "sha256_linea_base": huella_lf(_LINEA_BASE),
        "sha256_metrica": huella_lf(Path(__file__)),
    }


def _banco(cargado: BancoCargado, m: Medicion) -> dict[str, object]:
    return {
        "libros": len(cargado.libros),
        "partidas": m.partidas,
        "errores": len(cargado.clave),
        "partidas_con_error": m.con_error,
    }


def _carga(revisor: str, cargado, m: Medicion, avisos: Mapping[str, Sequence[Aviso]]) -> dict:
    return {
        "revisor": revisor,
        "manifiesto": _manifiesto(cargado),
        "banco": _banco(cargado, m),
        **_cifras(m, avisos),
    }


def _cifras(m: Medicion, avisos: Mapping[str, Sequence[Aviso]]) -> dict[str, object]:
    """La detección, los falsos avisos, el kappa y los avisos de UNA corrida."""
    k = m.kappa
    acuerdo = k.ambos_si + k.ambos_no
    return {
        "deteccion": {
            "por_tipo": {t: _proporcion(*par) for t, par in m.por_tipo.items()},
            "total": _proporcion(*m.total),
            "con_otro_tipo": m.con_otro_tipo,
        },
        "falsos_avisos": {
            **_proporcion(m.falsos, m.avisos),
            "falsos": m.falsos,
            "fuera_de_partida": m.fuera_de_partida,
        },
        "kappa": {
            "kappa": None if k.kappa is None else decimal_coma(float(k.kappa), 3),
            "ambos_si": k.ambos_si,
            "solo_clave": k.solo_experto,
            "solo_revisor": k.solo_silice,
            "ambos_no": k.ambos_no,
            "prevalencia": porcentaje_de(m.con_error, m.partidas),
            "acuerdo_bruto": porcentaje_de(acuerdo, m.partidas),
        },
        "avisos": {
            libro: [
                {"fila": a.fila, "tipo": a.tipo, "evidencia": a.evidencia, "celdas": list(a.celdas)}
                for a in dados
            ]
            for libro, dados in avisos.items()
        },
    }


def _costo(costo: CostoDelLibro) -> dict[str, object]:
    return {
        "revisiones": costo.revisiones,
        "turnos": costo.turnos,
        "fichas_de_entrada": costo.entrada,
        "fichas_de_salida": costo.salida,
        "costo_usd": str(costo.costo),
    }


def _de_la_corrida(revisiones: Collection[tuple[str, int]], r: int) -> int:
    return sum(de_r == r for _, de_r in revisiones)


def _llegaron_al_tope(ronda: RondaDeSentido, r: int) -> int:
    """Las revisiones de la repetición `r` que pasaron un tope de tiempo del producto, medido con
    lo que tardó Google (`RondaDeSentido.pasaron_un_tope`; P3 de la revisión de plazo-300 y M1 de
    la de #261): un turno de `CORTE_DEL_PRODUCTO` s o más, que el producto habría cortado
    (decisión del orquestador del 2026-12-24; sus avisos no cuentan), o los 120 s por revisión de
    RNF-34, aunque la revisión termine bien."""
    return _de_la_corrida(ronda.pasaron_un_tope, r)


def _carga_ia(cargado: BancoCargado, ronda: RondaDeSentido, manifiesto: Mapping[str, object]):
    repeticiones = sorted({r for _, r in ronda.revisiones})
    por_corrida = [ronda.avisos(r) for r in repeticiones]
    medidas = [medir(cargado.libros, cargado.clave, avisos) for avisos in por_corrida]
    tope = [_llegaron_al_tope(ronda, r) for r in repeticiones]
    # Decisión de Eugenio del 2026-12-24: las revisiones con un turno que Google no contestó
    sin_servicio = [_de_la_corrida(ronda.sin_servicio, r) for r in repeticiones]
    return {
        "revisor": "ia",
        "k": len(repeticiones),
        "manifiesto": _sin_choques(_manifiesto(cargado), manifiesto),
        "banco": _banco(cargado, medidas[0]),
        "corridas": [
            {"r": r, **_cifras(m, avisos)}
            for r, m, avisos in zip(repeticiones, medidas, por_corrida, strict=True)
        ],
        "deteccion_media_pass_1": _proporcion(
            sum(m.total[0] for m in medidas), sum(m.total[1] for m in medidas)
        ),
        "estabilidad_pass_k": _proporcion(*estabilidad(cargado.libros, cargado.clave, por_corrida)),
        "costo_por_libro": {libro: _costo(c) for libro, c in sorted(ronda.costos.items())},
        "tope_de_tiempo": {
            "segundos": TopesDeRevision().segundos,
            "segundos_por_turno": CORTE_DEL_PRODUCTO,
            "por_corrida": tope,
            "total": sum(tope),
        },
        "fallas_del_servicio": {"por_corrida": sin_servicio, "total": sum(sin_servicio)},
    }


def _sin_choques(
    del_banco: Mapping[str, object], de_la_corrida: Mapping[str, object]
) -> dict[str, object]:
    """Los dos manifiestos juntos; `ManifiestoQueNoCuadra` si una clave de los dos trae otra huella
    (revisión de seguridad de T10, G6: el de la corrida no pisa lo que se midió del banco)."""
    choques = sorted(
        clave
        for clave in set(del_banco) & set(de_la_corrida)
        if del_banco[clave] != de_la_corrida[clave]
    )
    if choques:
        raise ManifiestoQueNoCuadra(
            f"El manifiesto de la corrida no es el del banco medido: {', '.join(choques)}."
        )
    return {**del_banco, **de_la_corrida}


def resumen_ia(carga: Mapping, *, destino: Path) -> str:
    """Resumen de la medición de la IA en español con coma decimal, solo en caracteres cp1252."""
    media, estable = carga["deteccion_media_pass_1"], carga["estabilidad_pass_k"]
    costo = sum(Decimal(c["costo_usd"]) for c in carga["costo_por_libro"].values())
    lineas = [
        f"Revisor «ia» sobre {carga['banco']['libros']} libros y {carga['banco']['errores']} "
        f"errores sembrados, {carga['k']} corridas",
        *(
            f"- corrida {c['r']}: detección {c['deteccion']['total']['aciertos']} de "
            f"{c['deteccion']['total']['total']} ({c['deteccion']['total']['porcentaje']}); "
            f"falsos avisos {c['falsos_avisos']['falsos']}"
            for c in carga["corridas"]
        ),
        f"Detección media (pass@1): {media['aciertos']} de {media['total']} "
        f"({media['porcentaje']})",
        f"Estabilidad (pass^k): {estable['aciertos']} de {estable['total']} "
        f"({estable['porcentaje']}); Wilson 95 %: "
        f"{intervalo_wilson(estable['aciertos'], estable['total'])}",
        f"Pasaron un tope del producto (un turno de "
        f"{carga['tope_de_tiempo']['segundos_por_turno']:g} s o más, o "
        f"{carga['tope_de_tiempo']['segundos']:g} s por revisión): "
        f"{carga['tope_de_tiempo']['total']} {carga['tope_de_tiempo']['por_corrida']}",
        "Google no contestó un turno por falla de su servicio: "
        f"{carga['fallas_del_servicio']['total']} {carga['fallas_del_servicio']['por_corrida']}",
        f"Costo registrado: {str(costo).replace('.', ',')} USD",
        f"Informe JSON: {destino}",
    ]
    return "\n".join(lineas)


def ejecutar_ia(
    banco: Path,
    salida: Path,
    *,
    ronda: RondaDeSentido,
    manifiesto: Mapping[str, object],
    raiz_repo: Path = RAIZ,
) -> tuple[Path, str]:
    """Mide la IA sobre la `ronda` COMPLETA de la corrida (las k repeticiones ya grabadas) y escribe
    el JSON. No abre ninguna red ni cuesta nada. `manifiesto` es el de la corrida
    (`manifiesto_de_b`). Una ronda con peticiones por enviar es `MedicionIncompleta`."""
    if not ronda.completa:
        raise MedicionIncompleta(
            f"Faltan {len(ronda.peticiones)} peticiones por enviar: corra la ronda siguiente "
            "antes de medir."
        )
    cargado = cargar_banco(Path(banco))
    destino = destino_seguro(Path(salida) / "medicion_sentido_ia.json", Path(raiz_repo))
    carga = _carga_ia(cargado, ronda, manifiesto)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(carga, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destino, resumen_ia(carga, destino=destino)


def _nombre_del_tipo(tipo: str) -> str:
    if tipo == TIPO_AGREGADO:
        return "tipos que agregó quien sembró (ningún sistema los conoce)"
    return tipo.replace("_", " ")


def resumen_pantalla(carga: Mapping, *, destino: Path) -> str:
    """Resumen en español con coma decimal, solo en caracteres cp1252."""
    banco, det, falsos, k = (
        carga["banco"],
        carga["deteccion"],
        carga["falsos_avisos"],
        carga["kappa"],
    )

    def fila(titulo: str, p: Mapping) -> str:
        return (
            f"- {titulo}: {p['aciertos']} de {p['total']} ({p['porcentaje']}); "
            f"Wilson 95 %: {intervalo_wilson(p['aciertos'], p['total'])}"
        )

    lineas = [
        f"Revisor «{carga['revisor']}» sobre {banco['libros']} libros, {banco['partidas']} "
        f"partidas y {banco['errores']} errores sembrados",
        "Detección (aviso del mismo tipo en la partida sembrada):",
        *(fila(_nombre_del_tipo(t), p) for t, p in det["por_tipo"].items()),
        fila("total", det["total"]),
        f"Partidas sembradas avisadas con otro tipo: {det['con_otro_tipo']}",
        fila("falsos avisos (sobre los avisos emitidos)", falsos),
        f"Avisos fuera de toda partida: {falsos['fuera_de_partida']}",
        f"Kappa por partida contra la clave: {k['kappa'] or 'sin dato'} (prevalencia "
        f"{k['prevalencia']}, acuerdo bruto {k['acuerdo_bruto']})",
        _aviso_del_banco(carga["manifiesto"].get("marca_del_banco")),
        f"Informe JSON: {destino}",
    ]
    return "\n".join(lineas)


def _aviso_del_banco(marca: object) -> str:
    """Lo que vale la cifra según el banco (F6 del peldaño 3)."""
    if marca == MARCA_DE_EVALUACION:
        return "Banco de evaluación, sellado antes de la corrida (la siembra a ciegas, §4.3)."
    return (
        "Banco de DESARROLLO: su cifra es una COTA OPTIMISTA (el mismo autor escribió la siembra y "
        "las palabras clave); la cifra de la tesis sale de la siembra a ciegas (protocolo §4.3)."
    )


def ejecutar(
    banco: Path,
    salida: Path,
    *,
    revisor: str = "palabras_clave",
    raiz_repo: Path = RAIZ,
) -> tuple[Path, str]:
    """Valida el banco y el destino, corre el revisor sobre cada libro, mide y escribe el JSON."""
    cargado = cargar_banco(Path(banco))
    if revisor not in REVISORES:
        raise RevisorDesconocido(
            f"revisor «{revisor}» desconocido; los que hay: {', '.join(sorted(REVISORES))}"
        )
    destino = destino_seguro(Path(salida) / f"medicion_sentido_{revisor}.json", Path(raiz_repo))
    motor = REVISORES[revisor]()
    avisos = {libro: motor.revisar(partidas) for libro, partidas in cargado.libros.items()}
    medicion = medir(cargado.libros, cargado.clave, avisos)
    carga = _carga(revisor, cargado, medicion, avisos)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(carga, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destino, resumen_pantalla(carga, destino=destino)


def main(argv: list[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analizador.add_argument("--banco", required=True, help="carpeta del banco (con indice.json)")
    analizador.add_argument("--salida", required=True, help="carpeta fuera del repositorio")
    analizador.add_argument(
        "--revisor",
        default="palabras_clave",
        help=f"revisor a medir ({', '.join(sorted(REVISORES))}; ninguno llama a una IA)",
    )
    analizador.add_argument("--raiz-repo", default=str(RAIZ))
    args = analizador.parse_args(argv)
    try:
        _, texto = ejecutar(
            Path(args.banco),
            Path(args.salida),
            revisor=args.revisor,
            raiz_repo=Path(args.raiz_repo),
        )
    except (BancoInvalido, DestinoInvalido, RevisorDesconocido, RevisorConGrabaciones) as error:
        print(error)  # errores de entrada; un defecto del programa sale con su traza
        return 2
    print(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
