"""El peldaño 1 de la medición de IA: la prueba de contrato de Gemini en la capa gratuita
(diseño de la corrida, §3 y §7; bitácora del carril de A, «Para el peldaño 1»).

Lo corre Eugenio en su equipo, con su clave del proyecto de Google SIN facturación (guía:
`docs/guias/peldano-1.md`). Solo de la capacidad A (lectura de cotizaciones): B no envía hasta su
T10. Tres órdenes:

    uv run python -m scripts.medicion_ia.peldano_1 guardar-clave
    uv run python -m scripts.medicion_ia.peldano_1 correr --carpeta C:\\SiliceCorridas\\peldano-1
    uv run python -m scripts.medicion_ia.peldano_1 borrar-clave

- `guardar-clave` pide la clave sin eco (`getpass`), la valida con `es_clave_de_google` y la guarda
  con `ClaveDeIA` (`asistente/clave.py`: `keyring`, servicio `silice-ia`) bajo el identificador
  `tesis-gemini-gratis` (`grabaciones.GRATIS`). Nunca la imprime, ni entera ni en parte.
- `correr` envía los casos de `RUTAS` (construidos, del banco de DESARROLLO; nunca el de
  evaluación) con `ClienteUnoPorUno` + `TransporteHTTP` y el conductor `Corrida`, en una carpeta
  FUERA del repositorio. Como mucho `MAXIMO_DE_ENVIOS` peticiones por vez, con
  `SEGUNDOS_ENTRE_ENVIOS` o más entre una y otra; ante un 429 o el límite diario queda EN_PAUSA y
  dice cuándo reintentar; reanudar no reenvía lo ya grabado (`Corrida.correr`). Al terminar
  escribe `informe.md` en la carpeta y lo resume en pantalla.
- `borrar-clave` quita la clave del almacén al acabar.

El cuerpo de un error de Google se guarda tapado (`errores_de_google.jsonl`): es lo que dice qué
parámetro rechazó. `TransporteHTTP` no lo copia a su error a propósito (podría repetir la clave);
aquí se lee del `abrir` y se tapa todo formato de clave antes de escribirlo. Nada se copia a
`tests/fixtures/`: eso lo hace Claude después, revisando las respuestas.
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys
import time
import traceback
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Final, cast

from pydantic import ValidationError

from asistente.clave import almacen_del_sistema
from asistente.cotizaciones.casos_construidos import MARCA_DE_EVALUACION, CasoInvalido
from asistente.cotizaciones.esquema import LecturaDeCotizacion, LineaDeCotizacion
from asistente.cotizaciones.huella import huella_de_caso
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA, TOPES
from asistente.proveedores.gemini import (
    LIMITE_DIARIO,
    MODELO,
    RAZONAMIENTO,
    TEMPERATURA,
    ClienteUnoPorUno,
    TransporteHTTP,
    abrir_sin_redirecciones,
    peticion_gemini,
    turno_de_respuesta,
)
from asistente.tarifas import tarifa_de
from scripts.medicion_ia import BancoInvalido, Formato, leer_json
from scripts.medicion_ia.capa_gratuita import (
    ENVIOS,
    ERRORES,
    FALTA_KEYRING,
    SEGUNDOS_ENTRE_ENVIOS,
    Abrir,
    AlmacenNoSeguro,
    CarpetaNoPermitida,
    CuerpoDelError,
    Envio,
    almacen_del_equipo,
    borrar_clave,
    clave_guardada,
    cuando_reintentar,
    enviadas_en_24_horas,
    errores_de_google,
    guardar_clave,
    otra_corrida_abierta,
    tapar,
)
from scripts.medicion_ia.capa_gratuita import carpeta_de_la_corrida as _carpeta_de_la_capa
from scripts.medicion_ia.corrida import (
    Corrida,
    CorridaDetenida,
    CorridaEnCurso,
    EstadoDeCorrida,
)
from scripts.medicion_ia.extractor_ia import PeticionesDelBanco, peticiones_del_banco
from scripts.medicion_ia.grabaciones import GRATIS, Peticion, leer_grabaciones

__all__ = [
    "BANCO_DE_DESARROLLO",
    "MAXIMO_DE_ENVIOS",
    "RUTAS",
    "SEGUNDOS_ENTRE_ENVIOS",
    "AlmacenNoSeguro",
    "CarpetaNoPermitida",
    "CasoNoPermitido",
    "almacen_del_equipo",
    "borrar_clave",
    "carpeta_de_la_corrida",
    "correr",
    "guardar_clave",
    "main",
    "otra_corrida_abierta",
    "peticiones_del_peldano",
]


RAIZ: Final = Path(__file__).resolve().parents[2]
#: El banco ficticio de DESARROLLO (generado con semilla). El de evaluación no se toca aquí.
BANCO_DE_DESARROLLO: Final = RAIZ / "tests" / "fixtures" / "cotizaciones"
#: Los casos del peldaño: tres cotizaciones de texto del banco de desarrollo.
RUTAS: Final = tuple(BANCO_DE_DESARROLLO / f"COT-00{n}.txt" for n in (1, 2, 3))
#: La huella de cada caso (`huella_de_caso`: SHA-256 con finales LF), fijada el 2026-12-17 (P5 de
#: la revisión de seguridad): un caso cambiado no se envía aunque siga en el banco.
HUELLAS: Final = {
    "COT-001.txt": "97e47b6f3bf815e3d1790a6a4b9d036c4e6615375db32be6d4da8932507596f8",
    "COT-002.txt": "87a07982045e8d9f0b95ceab7962ab5eae15f4720f1d3826e76b534c428cd6e4",
    "COT-003.txt": "225a4b2e814df0bca2acd403d78beda8173e32df9c02339352c102637009f2fe",
}
#: Lo más que sale en una vez (el peldaño es una prueba de contrato, no la corrida).
MAXIMO_DE_ENVIOS: Final = 3
INFORME: Final = "informe.md"
#: La marca de una carpeta de corrida del peldaño 1: solo una carpeta con ella (o vacía) se usa.
MARCA: Final = "peldano-1.marca"
#: Los parámetros que el peldaño confirma, y cómo puede nombrarlos un error de Google.
_PARAMETROS: Final = (
    ("temperature", ("temperature",)),
    ("thinkingLevel", ("thinkinglevel", "thinking_level", "thinkingconfig", "thinking_config")),
    ("responseFormat", ("responseformat", "response_format")),
    ("$defs o anyOf del esquema", ("$defs", "anyof", "any_of", "$ref")),
    ("maxOutputTokens", ("maxoutputtokens", "max_output_tokens")),
)

Salida = Callable[[str], None]


class CasoNoPermitido(ValueError):  # noqa: N818 (nombre de dominio)
    """Un caso que no es del banco de desarrollo de cotizaciones."""


# --- la carpeta y los casos -----------------------------------------------------------------------


def carpeta_de_la_corrida(carpeta: Path, raiz_repo: Path = RAIZ) -> Path:
    """`carpeta` resuelta si cae fuera de todo repositorio y, si ya existe, está vacía o es una
    corrida del peldaño 1 (tiene `MARCA`); la regla vive en `capa_gratuita`."""
    return _carpeta_de_la_capa(carpeta, MARCA, raiz_repo)


def peticiones_del_peldano(rutas: Sequence[Path]) -> PeticionesDelBanco:
    """Las peticiones de los casos `rutas` (k = 1), como las arma la medición: `CasoConstruido` y
    el cuerpo de `peticion_gemini`. Solo casos del índice del banco de desarrollo."""
    banco = BANCO_DE_DESARROLLO.resolve()
    indice = leer_json(banco / "indice.json")
    semilla = indice.get("semilla")
    if (
        not isinstance(semilla, int)
        or isinstance(semilla, bool)
        or indice.get("banco") == MARCA_DE_EVALUACION
    ):
        raise CasoNoPermitido("el banco de desarrollo no tiene la semilla de un banco generado")
    formatos = {
        c.get("archivo"): c.get("formato")
        for c in indice.get("cotizaciones", [])
        if isinstance(c, dict)
    }
    if not 1 <= len(rutas) <= MAXIMO_DE_ENVIOS:
        raise CasoNoPermitido(f"el peldaño 1 envía de 1 a {MAXIMO_DE_ENVIOS} casos")
    casos = []
    for ruta in rutas:
        archivo = Path(ruta).resolve()
        if archivo.parent != banco or archivo.name not in formatos:
            raise CasoNoPermitido(
                f"«{archivo.name}» no es un caso del banco de desarrollo de cotizaciones"
            )
        if huella_de_caso(archivo.read_bytes(), archivo.suffix) != HUELLAS.get(archivo.name):
            raise CasoNoPermitido(
                f"«{archivo.name}» no tiene la huella fijada para el peldaño 1: no se envía"
            )
        casos.append((archivo.stem, archivo, Formato(str(formatos[archivo.name]))))
    return peticiones_del_banco(casos, constructor=peticion_gemini, tarifa=tarifa_de(MODELO), k=1)


# --- el envío -------------------------------------------------------------------------------------


# --- el informe -----------------------------------------------------------------------------------


def _miles(numero: object) -> str:
    if isinstance(numero, int) and not isinstance(numero, bool):
        return f"{numero:,}".replace(",", ".")
    return str(numero)


def _coma(numero: float) -> str:
    return f"{numero:.1f}".replace(".", ",")


def _esquema(respuesta: Mapping[str, Any]) -> str:
    """Si la respuesta pasa el esquema estricto de A: la envoltura y cada línea."""
    turno = turno_de_respuesta(respuesta, herramienta=HERRAMIENTA_DE_LECTURA.nombre)
    if not turno.llamadas:
        return f"no pasa (no trae la lectura: {turno.motivo or turno.fin.value})"
    try:
        lectura = LecturaDeCotizacion.model_validate(turno.llamadas[0].argumentos)
    except ValidationError as error:
        return f"no pasa ({_primer_error(error, '')})"
    for numero, linea in enumerate(lectura.lineas, start=1):
        try:
            LineaDeCotizacion.model_validate(linea)
        except ValidationError as error:
            return f"no pasa ({_primer_error(error, f'línea {numero}, ')})"
    cuantas = len(lectura.lineas)
    return f"pasa ({cuantas} {'línea' if cuantas == 1 else 'líneas'})"


def _primer_error(error: ValidationError, prefijo: str) -> str:
    primero = error.errors()[0]
    donde = ".".join(str(parte) for parte in primero["loc"]) or "la lectura"
    return f"{prefijo}{donde}: {primero['type']}"


def _fin(respuesta: Mapping[str, Any]) -> str:
    candidatos = respuesta.get("candidates")
    if isinstance(candidatos, list) and candidatos and isinstance(candidatos[0], dict):
        return str(candidatos[0].get("finishReason") or "sin finishReason")
    bloqueo = respuesta.get("promptFeedback")
    if isinstance(bloqueo, dict) and bloqueo.get("blockReason"):
        return f"bloqueada ({bloqueo['blockReason']})"
    return "sin candidatos"


def _uso(respuesta: Mapping[str, Any]) -> str:
    meta = respuesta.get("usageMetadata")
    if not isinstance(meta, dict) or not meta:
        return "no vino"
    return "; ".join(f"{campo} = {_miles(valor)}" for campo, valor in meta.items())


def _parametros_nombrados(texto: str) -> list[str]:
    minusculas = texto.lower()
    return [nombre for nombre, marcas in _PARAMETROS if any(m in minusculas for m in marcas)]


def _texto_del_error(error: Mapping[str, Any]) -> str:
    estado = f" ({error['estado']})" if "estado" in error else ""
    mensaje = f": «{error['mensaje']}»" if "mensaje" in error else ""
    codigo = error.get("codigo")
    return f"Google respondió {codigo if codigo is not None else 'sin código'}{estado}{mensaje}"


def _caso(
    clave: str, respuestas: Mapping[str, Any], fallas: Sequence[str],
    errores: Sequence[Mapping[str, Any]],
) -> tuple[list[str], str]:  # fmt: skip
    """Las líneas del informe de un caso y su resumen de una línea para la pantalla."""
    respuesta = respuestas.get(clave)
    if respuesta is not None:
        fin, esquema = _fin(respuesta), _esquema(respuesta)
        lineas = [
            "- Respondió: sí",
            f"- finishReason: {fin}",
            f"- Esquema estricto de A: {esquema}",
            f"- usageMetadata: {_uso(respuesta)}",
            f"- modelVersion: {respuesta.get('modelVersion') or 'no vino'}",
        ]
        return lineas, f"respondió ({fin}); esquema: {esquema}"
    lineas = ["- Respondió: no"]
    resumen = "todavía no se envió"
    for falla in fallas:
        lineas.append(f"- Falla pasajera: {falla}")
        resumen = f"falla pasajera ({falla})"
    for error in errores:
        texto = _texto_del_error(error)
        lineas.append(f"- {texto}")
        resumen = texto
        if nombrados := _parametros_nombrados(str(error.get("mensaje", ""))):
            lineas.append(f"- Parámetros que nombra el error: {', '.join(nombrados)}")
            resumen += f" [rechazó: {', '.join(nombrados)}]"
    return lineas, resumen


def _informe(
    carpeta: Path, lote: PeticionesDelBanco, estado: str, ahora: float
) -> tuple[str, list[str]]:
    respuestas: dict[str, Any] = {}
    fallas: dict[str, list[str]] = {}
    for grabacion in leer_grabaciones(carpeta / "grabaciones.jsonl"):
        if grabacion.respuesta_cruda is not None:
            respuestas[grabacion.clave] = grabacion.respuesta_cruda
        elif grabacion.falla_tecnica is not None:
            fallas.setdefault(grabacion.clave, []).append(grabacion.falla_tecnica)
    errores = errores_de_google(carpeta)
    esquema = json.dumps(HERRAMIENTA_DE_LECTURA.esquema)
    texto = [
        "# Peldaño 1: lectura de cotizaciones con Gemini (capa gratuita)",
        "",
        f"- Fecha: {datetime.fromtimestamp(ahora).strftime('%d/%m/%Y %H:%M')}",
        f"- Estado: {estado}",
        f"- Modelo: {MODELO}",
        "",
        "## Lo que se envió en cada petición",
        "",
        f"- temperature: {_coma(TEMPERATURA)}",
        f"- thinkingLevel: {RAZONAMIENTO}",
        f"- maxOutputTokens: {_miles(TOPES.fichas_de_salida)}",
        "- responseFormat con el esquema de la lectura "
        f"(lleva $defs: {'sí' if '$defs' in esquema else 'no'}; "
        f"lleva anyOf: {'sí' if 'anyOf' in esquema else 'no'})",
        "",
        "## Caso por caso",
    ]
    pantalla = []
    for (id_, _r), clave in sorted(lote.clave_de.items()):
        lineas, resumen = _caso(
            clave, respuestas, fallas.get(clave, []), [e for e in errores if e["clave"] == clave]
        )
        texto += ["", f"### {id_}", "", *lineas]
        pantalla.append(f"  {id_}: {resumen}")
    texto += ["", "## Los parámetros", ""]
    if respuestas:
        texto.append(
            "Google aceptó la petición con temperature, thinkingLevel, responseFormat y "
            "maxOutputTokens: al menos una respuesta llegó con todos ellos."
        )
    nombrados = sorted({n for e in errores for n in _parametros_nombrados(str(e.get("mensaje")))})
    if nombrados:
        texto.append(f"Algún error de Google nombra: {', '.join(nombrados)}.")
    if not respuestas and not nombrados:
        texto.append("Todavía no hay respuesta que lo confirme.")
    return "\n".join(texto) + "\n", pantalla


# --- la corrida -----------------------------------------------------------------------------------


def correr(  # noqa: PLR0913 (las piezas inyectadas: ninguna prueba abre la red)
    carpeta: Path,
    *,
    clave: str,
    rutas: Sequence[Path] = RUTAS,
    abrir: Abrir = abrir_sin_redirecciones,
    reloj: Callable[[], float] = time.time,
    esperar: Callable[[float], None] = time.sleep,
    salida: Salida = print,
    raiz_repo: Path = RAIZ,
) -> int:
    """Envía los casos uno por uno, escribe el informe y devuelve el código de salida: 0 si todos
    respondieron, 1 si quedó en pausa o se detuvo, 2 si no se envió nada."""
    try:
        destino = carpeta_de_la_corrida(carpeta, raiz_repo)
        lote = peticiones_del_peldano(rutas)
        cuerpos = CuerpoDelError(abrir)
        http = TransporteHTTP(clave, abrir=cuerpos)
    except (CarpetaNoPermitida, CasoNoPermitido, CasoInvalido, BancoInvalido, ValueError) as error:
        salida(f"No se envió nada: {tapar(str(error))}")
        return 2
    if lote.negadas:
        salida(f"No se envió nada: el servicio negó {lote.negadas[0][0]} ({lote.negadas[0][1]}).")
        return 2
    destino.mkdir(parents=True, exist_ok=True)
    marca = destino / MARCA
    if not marca.is_file():
        marca.write_text(
            "Carpeta de una corrida del peldaño 1 de la medición de IA de Sílice.\n",
            encoding="utf-8",
        )
    transporte = Envio(http, cuerpos, destino / ERRORES, reloj)
    archivo = destino / ENVIOS
    previas = enviadas_en_24_horas(archivo, reloj)
    cliente = ClienteUnoPorUno(
        transporte, archivo=archivo, limite_diario=min(LIMITE_DIARIO, previas + MAXIMO_DE_ENVIOS),
        separacion=SEGUNDOS_ENTRE_ENVIOS, reloj=reloj, esperar=esperar, avisar=salida,
    )  # fmt: skip
    inicio = reloj()
    detenida: str | None = None
    estado = EstadoDeCorrida.COMPLETA
    try:
        with Corrida(
            destino, cliente, clave_de_google=GRATIS, tarifas={MODELO: tarifa_de(MODELO)},
            esperar=esperar,
        ) as corrida:  # fmt: skip
            # `PeticionDeCaso` tiene los campos que la corrida lee de una `Peticion`.
            estado = corrida.correr(cast("list[Peticion]", list(lote.peticiones))).estado
    except CorridaEnCurso:
        salida(otra_corrida_abierta(destino))
        return 1
    except CorridaDetenida as error:
        detenida = tapar(str(error))
    nombre = {
        EstadoDeCorrida.COMPLETA: "completa",
        EstadoDeCorrida.EN_PAUSA: "en pausa",
        EstadoDeCorrida.EN_ESPERA: "en espera",
    }[estado] if detenida is None else "detenida"  # fmt: skip
    texto, pantalla = _informe(destino, lote, nombre, reloj())
    (destino / INFORME).write_text(texto, encoding="utf-8")
    salida(f"Peldaño 1: {nombre}.")
    salida("\n".join(pantalla))
    if detenida is not None:
        salida(f"La corrida se detuvo: {detenida}")
        salida("Esto no se arregla esperando. Avise a Claude con el informe.")
    elif estado is not EstadoDeCorrida.COMPLETA:
        recientes = [e for e in errores_de_google(destino) if float(e.get("cuando", 0)) >= inicio]
        cuando = cuando_reintentar(
            recientes, enviadas_en_24_horas(archivo, reloj), maximo_por_vez=MAXIMO_DE_ENVIOS
        )
        salida(f"La corrida quedó EN PAUSA. {cuando}")
        salida("Al reanudar no se reenvía nada de lo ya grabado.")
    else:
        salida("Listo: avise a Claude.")
    salida(f"El informe completo está en {destino / INFORME}")
    return 0 if detenida is None and estado is EstadoDeCorrida.COMPLETA else 1


# --- la línea de órdenes --------------------------------------------------------------------------


def _analizador() -> argparse.ArgumentParser:
    analizador = argparse.ArgumentParser(
        prog="python -m scripts.medicion_ia.peldano_1",
        description="Peldaño 1 de la medición de IA: Gemini en la capa gratuita.",
    )
    ordenes = analizador.add_subparsers(dest="orden", required=True)
    ordenes.add_parser("guardar-clave", help="guarda la clave de Google (no se muestra)")
    correr_ = ordenes.add_parser("correr", help="envía los casos y escribe el informe")
    correr_.add_argument("--carpeta", type=Path, required=True, help="carpeta fuera del repo")
    ordenes.add_parser("borrar-clave", help="borra la clave de Google del equipo")
    return analizador


def main(  # noqa: PLR0913 (las piezas inyectadas: ninguna prueba abre la red)
    argv: Sequence[str] | None = None,
    *,
    leer_clave: Callable[[str], str] = getpass.getpass,
    almacen: Any = None,
    abrir: Abrir = abrir_sin_redirecciones,
    reloj: Callable[[], float] = time.time,
    esperar: Callable[[float], None] = time.sleep,
) -> int:
    argumentos = _analizador().parse_args(argv)
    try:
        if almacen is None:
            try:
                almacen = (
                    almacen_del_equipo(traer=almacen_del_sistema)
                    if argumentos.orden == "guardar-clave"
                    else almacen_del_sistema()
                )
            except ModuleNotFoundError as error:
                if error.name != "keyring":
                    raise
                print(FALTA_KEYRING)
                return 2
            except AlmacenNoSeguro as error:
                print(error)
                return 2
        if argumentos.orden == "guardar-clave":
            return guardar_clave(leer_clave, almacen, print)
        if argumentos.orden == "borrar-clave":
            return borrar_clave(almacen, print)
        clave = clave_guardada(almacen)
        if clave is None:
            print(
                "No hay una clave guardada. Corra primero: "
                "uv run python -m scripts.medicion_ia.peldano_1 guardar-clave"
            )
            return 2
        return correr(argumentos.carpeta, clave=clave, abrir=abrir, reloj=reloj, esperar=esperar)
    except Exception as error:  # noqa: BLE001 (la traza se muestra tapada: nunca con la clave)
        print(tapar("".join(traceback.format_exception(error))), file=sys.stderr)
        print(
            f"Falla inesperada ({type(error).__name__}). Copie todo lo de arriba y páseselo a "
            "Claude."
        )
        return 3


if __name__ == "__main__":
    sys.exit(main())
