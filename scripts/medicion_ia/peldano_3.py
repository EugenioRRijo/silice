"""El peldaño 3 de la medición de IA: la corrida oficial con Gemini en la capa gratuita (diseño de
la corrida, §3; diseño del peldaño 3, archivo c).

Lo corre Eugenio en su equipo, con la misma clave del peldaño 1 (guía: `docs/guias/peldano-3.md`),
sobre los bancos de EVALUACIÓN que arma Nicolaz. Seis órdenes:

    uv run python -m scripts.medicion_ia.peldano_3 sellar --carpeta C:\\SiliceCorridas\\peldano-3
        --banco-a <cotizaciones> --banco-b <sentido> --huellas-a <lista> --huellas-b <lista>
    uv run python -m scripts.medicion_ia.peldano_3 estado --carpeta <c> --sello-a <A> --sello-b <B>
    uv run python -m scripts.medicion_ia.peldano_3 correr --carpeta <c> --sello-a <A> --sello-b <B>
    uv run python -m scripts.medicion_ia.peldano_3 medir --carpeta <c> --sello-a <A> --sello-b <B>

`--sello-a` y `--sello-b` son los sellos del acta (al menos 16 caracteres; los imprime `sellar`):
una tanda reescrita en la carpeta no se corre (S1). Toda orden sale con 2 si Sílice tiene cambios
sin commit (S2). El cupo de 20 por día es de la clave: un registro en `%LOCALAPPDATA%` suma lo que
salió de cada carpeta que la usó (S4).
    uv run python -m scripts.medicion_ia.peldano_3 guardar-clave | borrar-clave

- `sellar` (sin red): sella la tanda (`tanda.py`: los dos manifiestos, el commit, los bancos y las
  huellas de Nicolaz) en `tanda.json` y marca la carpeta; imprime los dos sellos y el commit.
- `estado` (sin red, el ensayo en seco): solo conteos y huellas, nunca el contenido de un caso.
- `correr` (cada día): si algo cambió desde el sello, o hay grabaciones ajenas al plan, o una
  petición pasa del tope de fichas por minuto, sale con 2 sin anotar nada. Si no, corre A
  (k = 3) con `ClienteUnoPorUno` (20 por día, 13 s entre envíos) y, con A completa y cupo, las
  vueltas de B (el turno 2 solo después del turno 1). A y B comparten la carpeta y el archivo de
  envíos. Una falla rápida de Google se repite una vez por día hasta el último de la ventana, sin
  detener la corrida ni frenar a B; la que nunca contestó cuenta como fallida y se informa aparte
  (decisión de Eugenio del 2026-12-24). Escribe `progreso.md`. Sale con 0 si la tanda está
  completa, 1 si quedó en pausa (o se detuvo), 2 si no envió y 3 si falló (la traza va tapada).
- `medir` (sin red): con A y B completas, reproduce las grabaciones y escribe en
  `salida/medicion-AAAAMMDD-HHMM/` los JSON de A y B (IA y línea base) y `informe.md`, con los
  sellos, lo repetido por falla técnica y lo que tardó Google (F10).

Solo salen casos construidos del banco sellado (D2 = «No»: `ClienteUnoPorUno` y la guarda de casos
rehacen cada cuerpo). La carpeta va fuera del repositorio y fuera de OneDrive. La clave nunca se
imprime ni se escribe: todo texto pasa por `tapar`.
"""

from __future__ import annotations

import argparse
import getpass
import math
import os
import statistics
import sys
import time
import traceback
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Final, Protocol, cast

from aplicacion.cifras import entero_con_miles, texto_de_cifra
from asistente.clave import almacen_del_sistema
from asistente.cotizaciones.casos_construidos import BancoSellado, CasoConstruido, CasoInvalido
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA
from asistente.proveedores.base import Turno
from asistente.proveedores.gemini import (
    FICHAS_POR_MINUTO,
    LIMITE_DIARIO,
    MODELO,
    RAZONAMIENTO,
    TEMPERATURA,
    ClienteUnoPorUno,
    TransporteHTTP,
    abrir_sin_redirecciones,
    peticion_gemini,
    turno_de_llamadas,
    turno_de_respuesta,
)
from asistente.sentido.revisor import TopesDeRevision
from asistente.tarifas import tarifa_de
from scripts import medir_cotizaciones, medir_sentido
from scripts.medicion_ia import BancoInvalido, DestinoInvalido, Formato, banco_sentido, huella_lf
from scripts.medicion_ia.capa_gratuita import (
    CORTE_DEL_PRODUCTO,
    ENVIOS,
    ERRORES,
    SEGUNDOS_ENTRE_ENVIOS,
    Abrir,
    AlmacenNoSeguro,
    CarpetaNoPermitida,
    CuerpoDelError,
    Envio,
    FaltaKeyring,
    almacen_de_la_orden,
    borrar_clave,
    carpeta_de_la_corrida,
    carpetas_de_onedrive,
    clave_guardada,
    cortadas,
    cuando_reintentar,
    envios_de_la_clave,
    errores_de_google,
    guardar_clave,
    hora,
    latencias_de_google,
    otra_corrida_abierta,
    reenviadas_tras_quedar_en_vuelo,
    registro_de_envios,
    tapar,
)
from scripts.medicion_ia.corrida import (
    DIA,
    Corrida,
    CorridaDetenida,
    CorridaEnCurso,
    EstadoDeCorrida,
    ProveedorGrabado,
    fallas_con_hora,
)
from scripts.medicion_ia.diario import Diario
from scripts.medicion_ia.extractor_ia import ExtractorIA, PeticionesDelBanco, peticiones_del_banco
from scripts.medicion_ia.grabaciones import (
    GRATIS,
    Grabacion,
    Peticion,
    leer_grabaciones,
    respuestas_por_clave,
)
from scripts.medicion_ia.manifiesto import manifiesto_de_a, manifiesto_de_b
from scripts.medicion_ia.sentido_ia import RondaDeSentido, correr_ronda, ronda_de_sentido
from scripts.medicion_ia.tanda import (
    TANDA,
    EstadoDeGit,
    K,
    Tanda,
    TandaNegada,
    claves_ajenas,
    diferencias,
    estado_de_git,
    exigir_carpeta_aparte,
    exigir_sellos,
    leer_huellas,
    leer_tanda,
    sellar_tanda,
    tanda_actual,
)

__all__ = [
    "FIN_DE_LA_CORRIDA",
    "Contexto",
    "MARCA",
    "PROGRESO",
    "borrar_clave",
    "carpeta_de_la_corrida",
    "correr",
    "estado",
    "guardar_clave",
    "main",
    "medir",
    "otra_corrida_abierta",
    "plan_de_la_tanda",
    "que_pasan_el_tope",
    "sellar",
    "ya_no_se_repite",
]

RAIZ: Final = Path(__file__).resolve().parents[2]
#: La marca de una carpeta de la corrida oficial: solo una carpeta con ella (o vacía) se usa.
MARCA: Final = "peldano-3.marca"
PROGRESO: Final = "progreso.md"
INFORME: Final = "informe.md"
#: El último día de la corrida oficial (cronograma del 2026-12-12: del 9 al 23 de enero).
FIN_DE_LA_CORRIDA: Final = date(2027, 1, 23)
#: Cuánto espera el transporte cada respuesta (decisión de Eugenio del 2026-12-23: «espere 300
#: segundos»). Google cuenta en el cupo del día también la petición que el cliente corta, y en el
#: peldaño 1c el transporte cortó a los 90 s dos de tres lecturas. La medición sigue aplicando el
#: tope de 90 s por lectura de RNF-32 (`TOPES.segundos`) y el de 120 s por revisión de RNF-34 con
#: lo que tardó Google (`latencias_de_google`): una lectura que tardó 90 s o más cuenta como
#: `fallida` (`tope_de_tiempo`), como la habría contado el producto, que sigue cortando a los 90 s.
PLAZO_DE_ESPERA: Final = 300

Salida = Callable[[str], None]
Git = Callable[[], EstadoDeGit]


class _ConFichas(Protocol):
    """Lo que la comprobación de la cota lee de una petición de A o de B."""

    @property
    def clave(self) -> str: ...
    @property
    def fichas(self) -> int: ...


class CotaQuePasa(ValueError):  # noqa: N818 (nombre de dominio)
    """Una petición pasa del tope de fichas por minuto de la capa gratuita: no se envía (F8)."""


@dataclass(frozen=True)
class Contexto:
    """Lo que toda orden sobre la carpeta recibe: la carpeta, los sellos del acta (S1) y lo
    inyectado (ninguna prueba abre la red ni lee el reloj, git o el registro del equipo)."""

    carpeta: Path
    sellos: tuple[str, str] = ("", "")
    salida: Salida = print
    reloj: Callable[[], float] = time.time
    esperar: Callable[[float], None] = time.sleep
    git: Git = estado_de_git
    raiz_repo: Path = RAIZ
    entorno: Mapping[str, str] = field(default_factory=lambda: dict(os.environ))
    #: El registro de las carpetas que enviaron con la clave (S4); `None`: el del equipo.
    registro: Path | None = None

    def registro_de_envios(self) -> Path:
        return self.registro or registro_de_envios(self.entorno)


# --- lo que lleva la carpeta ---------------------------------------------------------------------


def ya_no_se_repite(fallas: Sequence[float], ahora: float) -> bool:
    """Si una clave con esas `fallas` rápidas (sus horas) se quedó sin otro día para repetirse: la
    repetición, 24 horas después de la última, caería fuera de la ventana, o la ventana ya terminó
    (decisión de Eugenio del 2026-12-24). La que nunca falló no la cierra el servicio de Google:
    le falta enviarse."""
    cierre = datetime.combine(FIN_DE_LA_CORRIDA + timedelta(days=1), datetime.min.time())
    return bool(fallas) and max(max(fallas) + DIA, ahora) >= cierre.timestamp()


@dataclass(frozen=True)
class Llevado:
    """Lo que la carpeta dice de cada clave, leído de una vez. Sin nada: no se envió ninguna."""

    respuestas: Mapping[str, Grabacion] = field(default_factory=dict)
    #: Lo que tardó Google en cada una (respuesta, falla o 429).
    latencias: Mapping[str, float] = field(default_factory=dict)
    #: Las que el producto habría cortado por tiempo (90 s o más), con respuesta o sin ella (P1).
    cortadas: frozenset[str] = frozenset()
    #: Las que Google nunca contestó, con una falla rápida cada vez, y ya no se repiten.
    sin_servicio: frozenset[str] = frozenset()

    @property
    def cerradas(self) -> frozenset[str]:
        """Las que no se vuelven a enviar aunque no tengan respuesta."""
        return self.cortadas | self.sin_servicio


def _llevado(carpeta: Path, ahora: float) -> Llevado:
    respuestas = respuestas_por_clave(leer_grabaciones(carpeta / "grabaciones.jsonl"))
    latencias = latencias_de_google(carpeta)
    por_tiempo = cortadas(latencias)
    fallas = fallas_con_hora(Diario(carpeta / "diario.jsonl"))
    return Llevado(
        respuestas,
        latencias,
        por_tiempo,
        frozenset(
            clave
            for clave, horas in fallas.items()
            if clave not in respuestas and clave not in por_tiempo and ya_no_se_repite(horas, ahora)
        ),
    )


# --- el plan de la tanda -------------------------------------------------------------------------


def _lector_de_a(respuesta: Mapping[str, object]) -> Turno:
    return turno_de_respuesta(respuesta, herramienta=HERRAMIENTA_DE_LECTURA.nombre)


@dataclass(frozen=True)
class Plan:
    """Lo que se envía y se mide, armado con los bancos sellados: las peticiones de A (k = 3) y
    los libros de B como casos construidos."""

    tanda: Tanda
    a: PeticionesDelBanco
    formatos: Mapping[str, Formato]
    libros: Mapping[str, CasoConstruido]
    sellado_a: BancoSellado
    de_a: Mapping[str, tuple[str, int]] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "de_a", {c: k for k, c in self.a.clave_de.items()})

    def ronda(self, llevado: Llevado) -> RondaDeSentido:
        """La ronda de B con lo que lleva la carpeta (sin red): lo que falta por enviar. El
        revisor mide su tope de tiempo con lo que tardó Google en cada respuesta (`latencias`), y
        el turno que no se repite (`cortadas` y `sin_servicio`) termina su revisión."""
        return ronda_de_sentido(
            self.libros, llevado.respuestas, constructor=peticion_gemini, lector=turno_de_llamadas,
            tarifa=tarifa_de(MODELO), k=K, latencias=llevado.latencias, cortadas=llevado.cortadas,
            sin_servicio=llevado.sin_servicio,
        )  # fmt: skip

    def nombre_de(self, clave: str, ronda: RondaDeSentido) -> str:
        """De qué caso es una clave, sin su contenido: «COT-001, corrida 2» o «LIB-01, corrida
        1, turno 2»."""
        if clave in self.de_a:
            caso, r = self.de_a[clave]
            return f"{caso}, corrida {r}"
        if clave in ronda.de_quien:
            libro, r, turno = ronda.de_quien[clave]
            return f"{libro}, corrida {r}, turno {turno}"
        return f"{clave[:12]}…"


def plan_de_la_tanda(tanda: Tanda) -> Plan:
    """El plan con los bancos de la tanda, abiertos con sus manifiestos sellados: un caso que no
    tiene la huella del manifiesto es `CasoInvalido` y no se envía nada."""
    banco_a, banco_b = Path(tanda.banco_a), Path(tanda.banco_b)
    sellado_a = BancoSellado.abrir(banco_a, tanda.manifiesto_a, str(tanda.manifiesto_a["sha256"]))
    sellado_b = BancoSellado.abrir(banco_b, tanda.manifiesto_b, str(tanda.manifiesto_b["sha256"]))
    _, entradas = medir_cotizaciones.cargar_banco(banco_a)
    casos = [(e.id, e.archivo, e.formato) for e in entradas]
    a = peticiones_del_banco(
        casos, constructor=peticion_gemini, tarifa=tarifa_de(MODELO), k=K, banco=sellado_a
    )
    libros = {
        libro: CasoConstruido.cargar(banco_b / f"{libro}.xlsx", banco=sellado_b)
        for libro in banco_sentido.cargar_banco(banco_b).libros
    }
    return Plan(tanda, a, {e.id: e.formato for e in entradas}, libros, sellado_a)


def _tanda_sin_cambios(contexto: Contexto) -> tuple[Path, Tanda]:
    """La carpeta y su tanda, si es la del acta (los sellos que copia Eugenio, S1), Sílice no
    tiene cambios sin commit (S2) y nada cambió desde el sello; si no, `TandaNegada`."""
    destino = carpeta_de_la_corrida(
        contexto.carpeta, MARCA, contexto.raiz_repo, nubes=carpetas_de_onedrive(contexto.entorno)
    )
    tanda = leer_tanda(destino)
    exigir_sellos(tanda, *contexto.sellos)
    repositorio = contexto.git()
    if repositorio.cambios:
        raise TandaNegada(
            f"Sílice tiene cambios sin commit: {'; '.join(repositorio.cambios[:5])}. No siga y "
            "avise a Claude."
        )
    ahora = tanda_actual(
        Path(tanda.banco_a), Path(tanda.banco_b), repositorio.commit, raiz=contexto.raiz_repo
    )
    if cambios := diferencias(tanda, ahora):
        raise TandaNegada("algo cambió desde el sello: " + "; ".join(cambios) + ". Avise a Claude.")
    return destino, tanda


def que_pasan_el_tope[P: _ConFichas](peticiones: Iterable[P]) -> list[P]:
    """Las peticiones cuya cota de fichas pasa el tope por minuto de la capa gratuita (F8): la
    que llega justo al tope cabe."""
    return [p for p in peticiones if p.fichas > FICHAS_POR_MINUTO]


def _que_pasan(plan: Plan, ronda: RondaDeSentido, peticiones: Sequence[_ConFichas]) -> list[str]:
    return [
        f"{plan.nombre_de(p.clave, ronda)} ({entero_con_miles(p.fichas)} fichas)"
        for p in que_pasan_el_tope(peticiones)
    ]


def _exigir_cota(plan: Plan, ronda: RondaDeSentido, peticiones: Sequence[_ConFichas]) -> None:
    if grandes := _que_pasan(plan, ronda, peticiones):
        raise CotaQuePasa(
            f"{len(grandes)} peticiones pasan del tope de {entero_con_miles(FICHAS_POR_MINUTO)} "
            f"fichas por minuto de la capa gratuita: {', '.join(grandes[:3])}. Avise a Claude."
        )


def _exigir_plan(plan: Plan, carpeta: Path, ahora: float) -> None:
    """Antes de anotar nada: ninguna grabación ajena al plan y ninguna cota que pase el tope."""
    ronda = plan.ronda(_llevado(carpeta, ahora))
    propias = set(plan.de_a) | set(ronda.de_quien)
    if ajenas := claves_ajenas(propias, leer_grabaciones(carpeta / "grabaciones.jsonl")):
        raise TandaNegada(
            f"la carpeta tiene {len(ajenas)} respuestas que no son de esta tanda (la primera: "
            f"{ajenas[0][:12]}…). Avise a Claude."
        )
    _exigir_cota(plan, ronda, [*plan.a.peticiones, *ronda.peticiones])


# --- lo que se cuenta: estado y progreso ----------------------------------------------------------


@dataclass(frozen=True)
class Cuenta:
    """Lo que se lleva de la tanda, sin contenido: conteos, huellas y días."""

    cotizaciones: int
    a_total: int
    a_respondidas: int
    #: Las de A sin respuesta que no se repiten: cortadas por tiempo (P1) o sin servicio.
    a_cerradas: int
    #: Toda petición que el producto habría cortado (90 s o más), de A y de B (nota de #261).
    cortadas_a: int
    cortadas_b: int
    #: Las que Google nunca contestó y ya no se repiten (decisión del 2026-12-24), de A y de B.
    sin_servicio_a: int
    sin_servicio_b: int
    negadas: tuple[tuple[str, str, int], ...]
    turnos: Mapping[int, tuple[int, int]]
    b_por_enviar: int
    b_por_venir: int
    fichas_maximas: int
    fichas_por_venir: int
    enviadas: int
    repetidas: int
    #: Las reenviadas tras quedar en vuelo (B1), como «COT-001, corrida 2, 0a1b2c3d4e5f…».
    en_vuelo: tuple[str, ...]
    hoy: date


def _cuenta(plan: Plan, carpeta: Path, contexto: Contexto) -> Cuenta:
    llevado = _llevado(carpeta, contexto.reloj())
    respuestas = llevado.respuestas
    ronda = plan.ronda(llevado)
    turnos: dict[int, tuple[int, int]] = {}
    for clave, (_, _, turno) in ronda.de_quien.items():
        respondidos, pedidos = turnos.get(turno, (0, 0))
        turnos[turno] = (respondidos + (clave in respuestas), pedidos + 1)
    negadas = Counter((plan.formatos[caso].value, motivo) for caso, motivo in plan.a.negadas)
    fichas = [p.fichas for p in plan.a.peticiones] + [p.fichas for p in ronda.peticiones]
    contador = _cliente_que_cuenta(carpeta, contexto.reloj, _otros(contexto, carpeta, anotar=False))
    return Cuenta(
        cotizaciones=len(plan.formatos),
        a_total=len(plan.a.peticiones),
        a_respondidas=sum(c in respuestas for c in plan.de_a),
        a_cerradas=sum(c in llevado.cerradas and c not in respuestas for c in plan.de_a),
        cortadas_a=sum(c in llevado.cortadas for c in plan.de_a),
        cortadas_b=sum(c in llevado.cortadas for c in ronda.de_quien),
        sin_servicio_a=sum(c in llevado.sin_servicio for c in plan.de_a),
        sin_servicio_b=sum(c in llevado.sin_servicio for c in ronda.de_quien),
        negadas=tuple((f, m, n) for (f, m), n in sorted(negadas.items())),
        turnos=turnos,
        b_por_enviar=len(ronda.peticiones),
        b_por_venir=len(ronda.por_venir),
        fichas_maximas=max(fichas, default=0),
        fichas_por_venir=max((p.fichas for p in ronda.por_venir), default=0),
        enviadas=contador.enviadas_en_24_horas(),
        repetidas=len(_fallas_tecnicas(carpeta)),
        en_vuelo=tuple(
            f"{plan.nombre_de(clave, ronda)}, {clave[:12]}…"
            for clave in reenviadas_tras_quedar_en_vuelo(carpeta)
        ),
        hoy=datetime.fromtimestamp(contexto.reloj()).date(),
    )


def _otros(contexto: Contexto, carpeta: Path, *, anotar: bool) -> list[Path]:
    """Los archivos de envíos de las demás carpetas que usaron la clave (S4); `correr` anota el
    de esta carpeta, `estado` solo lee."""
    return envios_de_la_clave(contexto.registro_de_envios(), carpeta / ENVIOS, anotar=anotar)


def _cliente_que_cuenta(
    carpeta: Path, reloj: Callable[[], float], otros: Sequence[Path]
) -> ClienteUnoPorUno:
    """Un cliente que solo cuenta lo enviado con la clave (nunca envía)."""
    return ClienteUnoPorUno(_sin_envio, archivo=carpeta / ENVIOS, reloj=reloj, otros=otros)


def _sin_envio(_modelo: str, _cuerpo: Mapping[str, Any]) -> Mapping[str, Any]:
    raise AssertionError("contar lo enviado no envía")


def _lineas(c: Cuenta) -> list[str]:
    m = entero_con_miles
    pasa = c.fichas_maximas > FICHAS_POR_MINUTO
    return [
        f"- Lectura de cotizaciones: {m(c.a_respondidas)} de {m(c.a_total)} peticiones "
        f"respondidas ({m(c.cotizaciones)} cotizaciones × {K} corridas).",
        *(f"- Negadas antes de enviar: {n} de {f} («{t}»)." for f, t, n in c.negadas),
        "- Revisión de sentido: "
        + "; ".join(f"turnos {t}: {r} de {p} respondidos" for t, (r, p) in sorted(c.turnos.items()))
        + f"; por enviar ahora: {c.b_por_enviar}; turnos de corrección que pueden venir: "
        f"{c.b_por_venir}.",
        f"- La petición más grande: {m(c.fichas_maximas)} fichas de cota; el tope por minuto de "
        f"la capa gratuita es {m(FICHAS_POR_MINUTO)}"
        + (" y la petición lo pasa: no se envía." if pasa else "."),
        f"- La cota más alta de un turno de corrección que todavía no existe: "
        f"{m(c.fichas_por_venir)} fichas (el peor caso; el turno real lleva lo que pide el "
        "revisor, y `correr` lo comprueba antes de enviarlo).",
        f"- En las últimas 24 horas salieron {c.enviadas} de {LIMITE_DIARIO} peticiones.",
        *_cortadas(c),
        *_sin_servicio(c),
        f"- Peticiones repetidas por una falla técnica de Google: {c.repetidas}.",
        *(
            [
                "- Peticiones reenviadas tras quedar en vuelo (sin respuesta ni falla "
                f"registrada): {len(c.en_vuelo)} ({'; '.join(c.en_vuelo)})."
            ]
            if c.en_vuelo
            else []
        ),
        _dias(c),
    ]


def _cortadas(c: Cuenta) -> list[str]:
    if not (c.cortadas_a or c.cortadas_b):
        return []
    return [
        f"- Peticiones que el producto habría cortado por pasar los {CORTE_DEL_PRODUCTO} s "
        f"(cuentan como fallidas y no se repiten): {entero_con_miles(c.cortadas_a)} de la "
        f"lectura de cotizaciones y {entero_con_miles(c.cortadas_b)} de la revisión de sentido."
    ]


def _sin_servicio(c: Cuenta) -> list[str]:
    if not (c.sin_servicio_a or c.sin_servicio_b):
        return []
    return [
        "- Peticiones que Google nunca contestó, con una falla rápida cada vez (cuentan como "
        f"fallidas por falla del servicio): {entero_con_miles(c.sin_servicio_a)} de la lectura de "
        f"cotizaciones y {entero_con_miles(c.sin_servicio_b)} de la revisión de sentido."
    ]


def _dias(c: Cuenta) -> str:
    faltan = (FIN_DE_LA_CORRIDA - c.hoy).days
    if faltan < 0:
        return (
            f"- El {FIN_DE_LA_CORRIDA:%d/%m/%Y}, último día de la corrida, ya pasó (hace "
            f"{-faltan} días). Avise a Claude."
        )
    quedan = c.a_total - c.a_respondidas - c.a_cerradas + c.b_por_enviar
    fin = f"- Faltan {faltan} días para el {FIN_DE_LA_CORRIDA:%d/%m/%Y}"
    if quedan == 0 and c.b_por_venir == 0:
        return f"{fin}; no queda ninguna petición por enviar."
    dias = math.ceil((quedan + c.b_por_venir) / LIMITE_DIARIO)
    return (
        f"{fin}; quedan {entero_con_miles(quedan)} peticiones (y hasta {c.b_por_venir} turnos de "
        f"corrección): a {LIMITE_DIARIO} por día, unos {dias} días como mucho."
    )


def _sellos(tanda: Tanda) -> list[str]:
    return [
        f"- Sello de la lectura de cotizaciones: {tanda.manifiesto_a['sha256']}",
        f"- Sello de la revisión de sentido: {tanda.manifiesto_b['sha256']}",
        f"- Commit de Sílice: {tanda.commit}",
    ]


def _escribir_progreso(plan: Plan, carpeta: Path, situacion: str, contexto: Contexto) -> list[str]:
    lineas = _lineas(_cuenta(plan, carpeta, contexto))
    texto = [
        "# Peldaño 3: progreso de la corrida oficial",
        "",
        f"- Fecha: {hora(contexto.reloj())}",
        f"- Estado: {situacion}",
        *_sellos(plan.tanda),
        *lineas,
    ]
    (carpeta / PROGRESO).write_text(tapar("\n".join(texto)) + "\n", encoding="utf-8")
    return lineas


# --- las órdenes sin red: sellar y estado ---------------------------------------------------------


def _marcar(carpeta: Path) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    marca = carpeta / MARCA
    if not marca.is_file():
        marca.write_text(
            "Carpeta de la corrida oficial (peldaño 3) de la medición de IA de Sílice.\n",
            encoding="utf-8",
        )


def sellar(contexto: Contexto, *, bancos: tuple[Path, Path], huellas: tuple[Path, Path]) -> int:
    """Sella la tanda (sin red) e imprime los dos sellos y el commit. Antes de escribir hace el
    ensayo completo del plan (S5): lo que `correr` rechazaría no se sella."""
    salida = contexto.salida
    try:
        exigir_carpeta_aparte(contexto.carpeta, bancos)
        destino = carpeta_de_la_corrida(
            contexto.carpeta, MARCA, contexto.raiz_repo,
            nubes=carpetas_de_onedrive(contexto.entorno),
        )  # fmt: skip
        tanda = sellar_tanda(
            destino, bancos[0], bancos[1], leer_huellas(huellas[0]), leer_huellas(huellas[1]),
            git=contexto.git(), raiz=contexto.raiz_repo, ensayo=plan_de_la_tanda,
        )  # fmt: skip
    except (CarpetaNoPermitida, TandaNegada, CasoInvalido, BancoInvalido, ValueError) as error:
        salida(f"No se selló nada: {error}")
        return 2
    _marcar(destino)
    salida(f"Tanda sellada en {destino / TANDA}.")
    salida("\n".join(_sellos(tanda)))
    salida("Copie estas tres líneas y páseselas a Claude: van al acta del sello.")
    return 0


def estado(contexto: Contexto) -> int:
    """El ensayo en seco: conteos, huellas, la cota máxima, el cupo y los días que faltan. Sale
    con 2 si la tanda no es la del acta, si algo cambió desde el sello o si una petición pasa del
    tope por minuto."""
    try:
        destino, tanda = _tanda_sin_cambios(contexto)
        plan = plan_de_la_tanda(tanda)
    except (CarpetaNoPermitida, TandaNegada, CasoInvalido, BancoInvalido) as error:
        contexto.salida(f"Peldaño 3: {tapar(str(error))}")
        return 2
    cuenta = _cuenta(plan, destino, contexto)
    contexto.salida("Peldaño 3: estado de la corrida oficial (no se envió nada).")
    contexto.salida("\n".join([*_sellos(tanda), *_lineas(cuenta)]))
    return 2 if cuenta.fichas_maximas > FICHAS_POR_MINUTO else 0


# --- correr ---------------------------------------------------------------------------------------


def correr(contexto: Contexto, *, clave: str, abrir: Abrir = abrir_sin_redirecciones) -> int:
    """Lo de un día de la corrida oficial: A y, con A completa y cupo, B. Devuelve 0 si la tanda
    está completa, 1 si quedó en pausa o se detuvo y 2 si no se envió nada."""
    salida, reloj = contexto.salida, contexto.reloj
    try:
        destino, tanda = _tanda_sin_cambios(contexto)
        plan = plan_de_la_tanda(tanda)
        _exigir_plan(plan, destino, reloj())
        cuerpos = CuerpoDelError(abrir)
        http = TransporteHTTP(clave, abrir=cuerpos, segundos=PLAZO_DE_ESPERA)
    except (CarpetaNoPermitida, TandaNegada, CasoInvalido, BancoInvalido, ValueError) as error:
        salida(f"No se envió nada: {tapar(str(error))}")
        return 2
    _marcar(destino)
    cliente = ClienteUnoPorUno(
        Envio(http, cuerpos, destino / ERRORES, reloj), archivo=destino / ENVIOS,
        limite_diario=LIMITE_DIARIO, fichas_por_minuto=FICHAS_POR_MINUTO,
        separacion=SEGUNDOS_ENTRE_ENVIOS, reloj=reloj, esperar=contexto.esperar, avisar=salida,
        otros=_otros(contexto, destino, anotar=True),
    )  # fmt: skip
    inicio = reloj()
    try:
        with Corrida(
            destino, cliente, clave_de_google=GRATIS, tarifas={MODELO: tarifa_de(MODELO)},
            esperar=contexto.esperar, reloj=reloj, una_falla_por_dia=True,
            cerradas=lambda: _llevado(destino, reloj()).cerradas,
        ) as corrida:  # fmt: skip
            completa = _correr_a_y_b(corrida, plan, destino, cliente, reloj)
    except CorridaEnCurso:
        salida(otra_corrida_abierta(destino))
        return 1
    except CorridaDetenida as error:
        _escribir_progreso(plan, destino, "detenida", contexto)
        salida(f"Peldaño 3: la corrida se detuvo: {tapar(str(error))}")
        salida("Esto no se arregla esperando. Avise a Claude con el archivo progreso.md.")
        return 1
    except CotaQuePasa as error:
        salida(f"No se envió nada más: {tapar(str(error))}")
        return 2
    return _cerrar_el_dia(plan, destino, cliente, completa, inicio, contexto)


#: Con esto se sigue: lo que falta de ese plan falló hoy y se repite mañana, y el cupo no se agotó.
_SE_SIGUE: Final = frozenset({EstadoDeCorrida.COMPLETA, EstadoDeCorrida.FALLAS_POR_REPETIR})


def _correr_a_y_b(
    corrida: Corrida,
    plan: Plan,
    carpeta: Path,
    cliente: ClienteUnoPorUno,
    reloj: Callable[[], float],
) -> bool:
    """A primero; con A enviada y cupo, las vueltas de B hasta que la ronda esté completa, quede
    en pausa o no avance. `True` si la tanda quedó completa. Lo que falló hoy no frena lo demás:
    ni una lectura de A frena a B ni un turno 1 frena los turnos 2 de otros libros. A se corre
    conociendo las peticiones de B que faltan: un corte a mitad de B se reconcilia con ellas al día
    siguiente (S3)."""

    def ronda_de_b() -> RondaDeSentido:
        return plan.ronda(_llevado(carpeta, reloj()))

    # `PeticionDeCaso` y `PeticionDeSentido` tienen los campos que la corrida lee de una `Peticion`.
    pendientes_de_b = cast("list[Peticion]", list(ronda_de_b().peticiones))
    a = corrida.correr(cast("list[Peticion]", list(plan.a.peticiones)), conocidas=pendientes_de_b)
    if a.estado not in _SE_SIGUE:
        return False
    a_completa = a.estado is EstadoDeCorrida.COMPLETA
    anteriores: frozenset[str] | None = None
    for _ in range(TopesDeRevision().turnos + 1):
        ronda = ronda_de_b()
        claves = frozenset(p.clave for p in ronda.peticiones)
        if ronda.completa:
            return a_completa
        if claves == anteriores or cliente.cabe_otra_desde() is not None:
            return False
        _exigir_cota(plan, ronda, ronda.peticiones)
        if correr_ronda(corrida, ronda)[1].estado not in _SE_SIGUE:
            return False
        anteriores = claves
    return a_completa and ronda_de_b().completa


def _cerrar_el_dia(  # noqa: PLR0913 (lo que dice cómo quedó el día)
    plan: Plan,
    carpeta: Path,
    cliente: ClienteUnoPorUno,
    completa: bool,
    inicio: float,
    contexto: Contexto,
) -> int:
    salida = contexto.salida
    lineas = _escribir_progreso(plan, carpeta, "completa" if completa else "en pausa", contexto)
    salida(f"Peldaño 3: {'la corrida está completa' if completa else 'EN PAUSA'}.")
    salida("\n".join(lineas))
    if completa:
        salida("Listo: avise a Claude. Después corra la orden «medir».")
        return 0
    recientes = [e for e in errores_de_google(carpeta) if float(e.get("cuando", 0)) >= inicio]
    proxima = cliente.cabe_otra_desde()
    repetir = _fallas_de_hoy(carpeta, contexto.reloj())
    # Con cupo y sin un 429, solo faltan las que fallaron hoy: volver antes no enviaría nada.
    if not repetir or proxima is not None or any(e.get("codigo") == 429 for e in recientes):
        salida(cuando_reintentar(recientes, cliente.enviadas_en_24_horas(), proxima=proxima))
    if repetir:
        salida(
            f"{len(repetir)} peticiones tuvieron una falla de Google y se repiten solas desde el "
            f"{hora(max(repetir) + DIA)} (24 horas después), con la misma orden."
        )
    salida("Al reanudar no se reenvía nada de lo ya grabado.")
    return 1


def _fallas_de_hoy(carpeta: Path, ahora: float) -> list[float]:
    """La última hora de falla de cada clave que falló en las últimas 24 horas y se repite."""
    cerradas = _llevado(carpeta, ahora).cerradas
    horas = fallas_con_hora(Diario(carpeta / "diario.jsonl"))
    return [max(h) for c, h in horas.items() if c not in cerradas and ahora - max(h) < DIA]


# --- medir ----------------------------------------------------------------------------------------


def medir(contexto: Contexto) -> int:
    """Con A y B completas, mide sin red: los JSON y `informe.md` en `salida/medicion-…`."""
    salida = contexto.salida
    try:
        destino, tanda = _tanda_sin_cambios(contexto)
        plan = plan_de_la_tanda(tanda)
    except (CarpetaNoPermitida, TandaNegada, CasoInvalido, BancoInvalido) as error:
        salida(f"No se midió nada: {tapar(str(error))}")
        return 2
    llevado = _llevado(destino, contexto.reloj())
    if sin_latencia := set(llevado.respuestas) - set(llevado.latencias):
        salida(
            f"No se midió nada: a {len(sin_latencia)} respuestas les falta lo que tardó Google "
            f"(su hora de llegada en {ENVIOS}), y sin eso no se aplican los topes de tiempo del "
            "producto. No mueva ni edite los archivos de la carpeta; avise a Claude."
        )
        return 2
    ronda = plan.ronda(llevado)
    hechas = {*llevado.respuestas, *llevado.cerradas}
    faltan = sum(c not in hechas for c in plan.de_a) + len(ronda.peticiones)
    if faltan:
        salida(
            f"No se midió nada: la corrida no está completa (faltan {faltan} peticiones). Corra "
            "«correr» cada día hasta que diga que está completa."
        )
        return 2
    sello = datetime.fromtimestamp(contexto.reloj()).strftime("%Y%m%d-%H%M")
    medicion = destino / "salida" / f"medicion-{sello}"
    try:
        resumenes = _medir_todo(plan, ronda, llevado, destino, medicion, contexto.raiz_repo)
    except DestinoInvalido as error:
        salida(f"No se midió nada: {error} Espere un minuto y repita la orden.")
        return 2
    texto = _informe(plan, ronda, llevado, destino, resumenes, contexto.reloj())
    with (medicion / INFORME).open("x", encoding="utf-8") as archivo:
        archivo.write(tapar(texto))
    salida("Peldaño 3: medición escrita (sin red).")
    salida("\n\n".join(resumenes))
    salida(f"El informe está en {medicion / INFORME}. Avise a Claude.")
    return 0


def _medir_todo(  # noqa: PLR0913 (lo que se mide y dónde)
    plan: Plan,
    ronda: RondaDeSentido,
    llevado: Llevado,
    carpeta: Path,
    medicion: Path,
    raiz_repo: Path,
) -> list[str]:
    """Las cuatro mediciones: A y B con la IA (reproduciendo lo grabado) y sus líneas base. Cada
    lectura de A se mide con el reloj de su `ProveedorGrabado`, que avanza lo que tardó Google: el
    servicio del producto aplica así el tope de 90 s de RNF-32 aunque el transporte haya esperado
    hasta `PLAZO_DE_ESPERA`."""
    banco_a, banco_b = Path(plan.tanda.banco_a), Path(plan.tanda.banco_b)
    grabaciones = carpeta / "grabaciones.jsonl"
    tarifa = tarifa_de(MODELO)
    # P1: la falla que el producto habría cortado se reproduce como su corte; la respuesta de 90 s
    # o más ya la corta el servicio de lectura (RNF-32), que la registra y la cuenta como fallida.
    sin_respuesta = llevado.cortadas - set(llevado.respuestas)
    envios = {"sha256_envios": huella_lf(carpeta / ENVIOS)}
    grabados = [
        ProveedorGrabado(
            llevado.respuestas,
            constructor=peticion_gemini,
            lector=_lector_de_a,
            r=r,
            latencias=llevado.latencias,
            cortadas=sin_respuesta,
            sin_servicio=llevado.sin_servicio,
        )  # fmt: skip
        for r in range(1, K + 1)
    ]
    with ExitStack() as pila:
        extractores = [
            pila.enter_context(
                ExtractorIA(grabado, tarifa=tarifa, banco=plan.sellado_a, reloj=grabado.reloj)
            )
            for grabado in grabados
        ]
        _, ia_a = medir_cotizaciones.ejecutar_ia(
            banco_a, medicion, extractores=extractores, raiz_repo=raiz_repo,
            manifiesto={**manifiesto_de_a(
                banco_a, grabaciones, modelo=MODELO, razonamiento=RAZONAMIENTO,
                temperatura=TEMPERATURA, raiz=raiz_repo,
            ), **envios},
        )  # fmt: skip
    _, ia_b = medir_sentido.ejecutar_ia(
        banco_b, medicion, ronda=ronda, raiz_repo=raiz_repo,
        manifiesto={**manifiesto_de_b(
            banco_b, grabaciones, modelo=MODELO, razonamiento=RAZONAMIENTO,
            temperatura=TEMPERATURA, raiz=raiz_repo,
        ), **envios},
    )  # fmt: skip
    _, base_a = medir_cotizaciones.ejecutar(banco_a, medicion, raiz_repo=raiz_repo)
    _, base_b = medir_sentido.ejecutar(banco_b, medicion, raiz_repo=raiz_repo)
    return [ia_a, base_a, ia_b, base_b]


def _informe(  # noqa: PLR0913 (lo que dice el informe)
    plan: Plan,
    ronda: RondaDeSentido,
    llevado: Llevado,
    carpeta: Path,
    resumenes: Sequence[str],
    ahora: float,
) -> str:
    ia_a, base_a, ia_b, base_b = resumenes
    secciones = [
        "# Peldaño 3: medición de la corrida oficial",
        "",
        f"- Fecha: {hora(ahora)}",
        *_sellos(plan.tanda),
        "",
        "## Lectura de cotizaciones con IA",
        "",
        ia_a,
        "",
        "## Lectura de cotizaciones por reglas (línea base)",
        "",
        base_a,
        "",
        "## Revisión de sentido con IA",
        "",
        ia_b,
        "",
        "## Revisión de sentido por palabras clave (línea base)",
        "",
        base_b,
        "",
        "## Lo repetido por falla técnica",
        "",
        *_repetidas(plan, ronda, carpeta, llevado.sin_servicio),
        "",
        "## Lo reenviado tras quedar en vuelo",
        "",
        *_reenviadas(plan, ronda, carpeta),
        "",
        "## Lo que tardó Google en responder",
        "",
        *_latencias(plan, ronda, carpeta),
    ]
    return "\n".join(secciones) + "\n"


def _fallas_tecnicas(carpeta: Path) -> dict[str, int]:
    """Las fallas técnicas de cada clave, como las anotó la corrida al recogerlas (F7 b): sin las
    que el producto habría cortado, que no se repiten, pero con las que se repitieron aunque la
    repetición se cortara después (M2 de la revisión de #261)."""
    return {c: len(h) for c, h in fallas_con_hora(Diario(carpeta / "diario.jsonl")).items() if h}


def _repetidas(
    plan: Plan, ronda: RondaDeSentido, carpeta: Path, sin_servicio: Collection[str]
) -> list[str]:
    fallas = _fallas_tecnicas(carpeta)
    if not fallas:
        return ["Ninguna petición se repitió."]

    def como_termino(clave: str, n: int) -> str:
        if clave in sin_servicio:
            return "nunca contestó y cuenta como fallida por falla del servicio"
        return "se repitió al día siguiente" if n == 1 else "se repitió una vez por día"

    return [
        f"- {plan.nombre_de(clave, ronda)}: {n} {'falla técnica' if n == 1 else 'fallas técnicas'}"
        f" de Google; {como_termino(clave, n)}."
        for clave, n in sorted(fallas.items(), key=lambda par: plan.nombre_de(par[0], ronda))
    ]


def _reenviadas(plan: Plan, ronda: RondaDeSentido, carpeta: Path) -> list[str]:
    """B1: las peticiones que quedaron en vuelo (un corte a mitad de la espera) y se reenviaron.
    No se sabe cuánto habría tardado Google la primera vez: es un límite de la medición."""
    claves = reenviadas_tras_quedar_en_vuelo(carpeta)
    if not claves:
        return ["Ninguna petición quedó en vuelo."]
    return [
        f"- {plan.nombre_de(clave, ronda)} (clave {clave}): no se sabe cuánto habría tardado; "
        "su respuesta cuenta como las demás."
        for clave in claves
    ]


def _latencias(plan: Plan, ronda: RondaDeSentido, carpeta: Path) -> list[str]:
    """F10: `recibida - enviada` de cada petición del archivo de envíos (respuestas y, desde P1,
    fallas), por capacidad, y la huella del archivo (P2)."""
    segundos: dict[str, list[float]] = {"Lectura de cotizaciones": [], "Revisión de sentido": []}
    for clave, latencia in latencias_de_google(carpeta).items():
        capacidad = "Lectura de cotizaciones" if clave in plan.de_a else "Revisión de sentido"
        segundos[capacidad].append(latencia)
    return [
        *(_latencia(capacidad, valores) for capacidad, valores in segundos.items()),
        f"- SHA-256 de {ENVIOS}: {huella_lf(carpeta / ENVIOS)}",
    ]


def _latencia(capacidad: str, valores: Sequence[float]) -> str:
    if not valores:
        return f"- {capacidad}: sin peticiones con hora de llegada."
    mediana, maxima = (_segundos(x) for x in (statistics.median(valores), max(valores)))
    return (
        f"- {capacidad}: {len(valores)} peticiones con hora de llegada (respuestas y fallas); "
        f"mediana {mediana}; máxima {maxima}."
    )


def _segundos(valor: float) -> str:
    return f"{texto_de_cifra(Decimal(str(round(valor, 1))))} s"


# --- la línea de órdenes --------------------------------------------------------------------------


def _analizador() -> argparse.ArgumentParser:
    analizador = argparse.ArgumentParser(
        prog="python -m scripts.medicion_ia.peldano_3",
        description="Peldaño 3 de la medición de IA: la corrida oficial en la capa gratuita.",
    )
    ordenes = analizador.add_subparsers(dest="orden", required=True)
    ordenes.add_parser("guardar-clave", help="guarda la clave de Google (no se muestra)")
    ordenes.add_parser("borrar-clave", help="borra la clave de Google del equipo")
    sellar_ = ordenes.add_parser("sellar", help="sella la tanda antes de enviar nada")
    for nombre in ("--carpeta", "--banco-a", "--banco-b", "--huellas-a", "--huellas-b"):
        sellar_.add_argument(nombre, type=Path, required=True)
    for orden, ayuda in (
        ("estado", "conteos y días que faltan, sin enviar nada"),
        ("correr", "envía lo de hoy y escribe progreso.md"),
        ("medir", "mide lo grabado, sin red"),
    ):
        sub = ordenes.add_parser(orden, help=ayuda)
        sub.add_argument("--carpeta", type=Path, required=True)
        sub.add_argument("--sello-a", required=True, help="el sello de la lectura, del acta")
        sub.add_argument("--sello-b", required=True, help="el sello de la revisión, del acta")
    return analizador


def main(  # noqa: PLR0913 (las piezas inyectadas: ninguna prueba abre la red)
    argv: Sequence[str] | None = None,
    *,
    leer_clave: Callable[[str], str] = getpass.getpass,
    almacen: Any = None,
    abrir: Abrir = abrir_sin_redirecciones,
    reloj: Callable[[], float] = time.time,
    esperar: Callable[[float], None] = time.sleep,
    git: Git = estado_de_git,
    entorno: Mapping[str, str] | None = None,
    raiz_repo: Path = RAIZ,
    registro: Path | None = None,
) -> int:
    argumentos = _analizador().parse_args(argv)
    contexto = Contexto(
        carpeta=getattr(argumentos, "carpeta", Path()),
        sellos=(getattr(argumentos, "sello_a", ""), getattr(argumentos, "sello_b", "")),
        reloj=reloj, esperar=esperar, git=git, raiz_repo=raiz_repo,
        entorno=os.environ if entorno is None else entorno, registro=registro,
    )  # fmt: skip
    try:
        if argumentos.orden in ("sellar", "estado", "medir"):
            return _sin_clave(argumentos, contexto)
        if almacen is None:
            almacen = almacen_de_la_orden(argumentos.orden == "guardar-clave", almacen_del_sistema)
        if argumentos.orden == "guardar-clave":
            return guardar_clave(leer_clave, almacen, print)
        if argumentos.orden == "borrar-clave":
            return borrar_clave(almacen, print)
        return _correr_con_la_clave(contexto, almacen, abrir)
    except (FaltaKeyring, AlmacenNoSeguro) as error:
        print(error)
        return 2
    except Exception as error:  # noqa: BLE001 (la traza se muestra tapada: nunca con la clave)
        print(tapar("".join(traceback.format_exception(error))), file=sys.stderr)
        print(
            f"Falla inesperada ({type(error).__name__}). Copie todo lo de arriba y páseselo a "
            "Claude."
        )
        return 3


def _sin_clave(argumentos: argparse.Namespace, contexto: Contexto) -> int:
    if argumentos.orden == "sellar":
        return sellar(
            contexto,
            bancos=(argumentos.banco_a, argumentos.banco_b),
            huellas=(argumentos.huellas_a, argumentos.huellas_b),
        )
    return (estado if argumentos.orden == "estado" else medir)(contexto)


def _correr_con_la_clave(contexto: Contexto, almacen: Any, abrir: Abrir) -> int:
    clave = clave_guardada(almacen)
    if clave is None:
        print(
            "No hay una clave guardada. Corra primero: "
            "uv run python -m scripts.medicion_ia.peldano_3 guardar-clave"
        )
        return 2
    return correr(contexto, clave=clave, abrir=abrir)


if __name__ == "__main__":
    sys.exit(main())
