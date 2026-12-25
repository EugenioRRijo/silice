"""`ExtractorIA` y la medición extendida de la capacidad A (RF-232; T11).

Se graba UNA corrida de mentira (el conductor con el cliente de lotes de mentira) sobre tres
cotizaciones del banco de desarrollo con k = 2, y se mide dos veces reproduciendo las grabaciones
por clave con `ProveedorGrabado`: es el camino «se paga una vez y se mide sin costo» (§3.13). Los
oráculos son cuentas a mano sobre las respuestas que escribe esta misma prueba, que salen de la
VERDAD del banco (independiente del código bajo prueba), no de la salida del extractor.

Las respuestas de mentira:

- COT-001 (5 líneas). r = 1: 4 buenas y la del cemento Portland con una cita que no está en el
  texto (el validador la rechaza). r = 2: las 5 buenas.
- COT-007 (4 líneas): las 4 buenas en las dos corridas.
- COT-003 (6 líneas). r = 1: 5 buenas y la piedra picada con precio 3 («3/4» está en la cita: pasa
  el validador y es un ERROR PELIGROSO). r = 2: las 6 buenas.

Cada cotización cuesta 900 fichas de entrada y 700 de salida a 1 y 2 USD por millón: 900·1 + 700·2
= 2.300 / 10⁶ = 0,0023 USD; el reloj de mentira da 1,5 s por lectura.
"""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from pathlib import Path

import pytest
from reportlab.lib.pdfencrypt import StandardEncryption
from sqlalchemy import create_engine

from asistente.cotizaciones.casos_construidos import CasoInvalido
from asistente.cotizaciones.entrada import MENSAJE_PDF
from asistente.cotizaciones.servicio import HERRAMIENTA_DE_LECTURA, INSTRUCCIONES, TOPES
from asistente.proveedores.base import (
    FinTurno,
    LlamadaHerramienta,
    Mensaje,
    Tarifa,
    Turno,
    Uso,
    fichas_de_entrada_cota,
)
from asistente.proveedores.gemini import peticion_gemini
from asistente.proveedores.guionado import ProveedorGuionado
from asistente.registro import volcado
from scripts.medicion_ia import BancoInvalido, DestinoInvalido, Extraccion, Formato
from scripts.medicion_ia.banco_cotizaciones import CAMPOS_VERDAD
from scripts.medicion_ia.corrida import Corrida, ProveedorGrabado
from scripts.medicion_ia.extractor_ia import ExtractorIA, peticiones_del_banco
from scripts.medicion_ia.grabaciones import (
    PAGADA,
    Grabacion,
    leer_grabaciones,
    respuestas_por_clave,
)
from scripts.medicion_ia.linea_base_cotizaciones import aciertos_por_linea, exactitud_por_campo
from scripts.medicion_ia.manifiesto import manifiesto_de_a
from scripts.medir_cotizaciones import (
    EXTRACTORES,
    AdaptadorDeIANoDisponible,
    ejecutar,
    ejecutar_ia,
    main,
)
from tests.fixtures.entrega_de_nicolaz import pdf
from tests.fixtures.medicion_ia.bancos import sellado
from tests.fixtures.medicion_ia.clientes import ClienteDeLotesDeMentira
from tests.fixtures.medicion_ia.peticiones import (
    cuerpo_de_mentira,
    lector_de_mentira,
    respuesta_de_lineas,
)

BANCO = Path(__file__).resolve().parents[1] / "fixtures" / "cotizaciones"
TARIFA = Tarifa(Decimal(1), Decimal(2))
TARIFAS = {"gemini-helium:lotes": TARIFA}
K = 2
RAIZ_REAL = Path(__file__).resolve().parents[2]
IDS = ("COT-001", "COT-003", "COT-007")
CASOS = [(i, BANCO / f"{i}.txt", Formato.TEXTO) for i in IDS]
CRITICOS = ("precio", "moneda", "tasa_declarada")

#: El renglón literal de cada línea de la verdad, copiado a mano de los textos del banco.
FRAGMENTOS = {
    ("COT-001", 'Cabilla de 1/2"'): '• Cabilla de 1/2" $ 1,15 x kg',
    ("COT-001", "Cemento asfáltico AC-20"): "2) Cemento asfáltico AC-20 (kilo) ..... $1,00",
    ("COT-001", "Mezcla asfáltica en caliente"): "Mezcla asfáltica en caliente tonelada: 91,90 $",
    (
        "COT-001",
        'Tubo de concreto de 36"',
    ): '* Tubo de concreto de 36" a 114,35 USD por metro lineal',
    ("COT-001", "Cemento Portland tipo I"): "- Cemento Portland tipo I: USD 10,22 el saco",
    (
        "COT-003",
        "Mezcla asfáltica en caliente",
    ): "Mezcla asfáltica en caliente tonelada: Bs.S 3925,06",
    ("COT-003", 'Piedra picada 3/4"'): '* Piedra picada 3/4" a 25,48 USD por m3',
    ("COT-003", 'Tubo de concreto de 48"'): '- Tubo de concreto de 48": USD 332,72 el ml',
    ("COT-003", "Emulsión asfáltica RC-250"): "• Emulsión asfáltica RC-250 1,41$ x litro",
    (
        "COT-003",
        "Brocal prefabricado de concreto",
    ): "5) Brocal prefabricado de concreto (ml) ..... $ 15,62",
    ("COT-003", "Base granular"): "Base granular m³: $23,74",
    ("COT-007", "Pintura de tráfico blanca"): (
        "1) Pintura de tráfico blanca: 23 galón x Bs. 1.254,18 = Bs. 28.846,14"
    ),
    ("COT-007", 'Cabilla de 1/2"'): 'Cabilla de 1/2" kilo: Bs 66,73',
    ("COT-007", "Cemento asfáltico AC-20"): "* Cemento asfáltico AC-20 a Bs.S 40,38 por kg",
    ("COT-007", "Arena lavada"): "- Arena lavada: 906,10 Bs el m3",
}


def _verdad(id_: str) -> list[dict]:
    return json.loads((BANCO / f"{id_}.json").read_text(encoding="utf-8"))["lineas"]


def _linea_del_modelo(id_: str, verdad: dict, **cambios: object) -> dict:
    """La línea que lee un modelo perfecto, a partir de la VERDAD y del renglón de su texto."""
    tasa = verdad["tasa_declarada"]
    linea = {
        **{c: verdad[c] for c in CAMPOS_VERDAD},
        "tasa_declarada": None,
        "condiciones": "pago a tasa BCV del día" if tasa == "BCV" else None,
        "cita": {
            "fragmento": FRAGMENTOS[(id_, verdad["insumo"])],
            "fragmento_moneda": None,
            "fragmento_tasa": None,
        },
    }
    return {**linea, **cambios}


def _respuesta(id_: str, r: int) -> dict:
    lineas = [_linea_del_modelo(id_, v) for v in _verdad(id_)]
    if r == 1 and id_ == "COT-001":  # el cemento Portland cita un renglón que no está en el texto
        lineas[4]["cita"]["fragmento"] = "- Cemento Portland tipo I: USD 10,22 el saco, oferta"
    if r == 1 and id_ == "COT-003":  # la piedra picada: precio 3 («3/4» está en la cita)
        lineas[1]["precio"] = "3,00"
    return respuesta_de_lineas(lineas, entrada=900, salida=700)


@pytest.fixture(scope="module")
def corrida_grabada(tmp_path_factory: pytest.TempPathFactory):
    """La corrida de mentira ya grabada: (carpeta de la corrida, lote de peticiones)."""
    carpeta = tmp_path_factory.mktemp("corrida") / "corrida"
    lote = peticiones_del_banco(CASOS, constructor=cuerpo_de_mentira, tarifa=TARIFA, k=K)
    por_clave = {clave: (id_, r) for (id_, r), clave in lote.clave_de.items()}
    cliente = ClienteDeLotesDeMentira(lambda p: _respuesta(*por_clave[p.clave]))
    with Corrida(
        carpeta, cliente, clave_de_google=PAGADA, tarifas=TARIFAS, esperar=lambda s: None
    ) as corrida:
        corrida.correr(lote.peticiones)
    return carpeta, lote


def _relojes():
    """Un reloj de mentira por extractor: cada lectura dura 1,5 s."""
    marcas = iter(x for _ in range(1000) for x in (0.0, 1.5))
    return marcas.__next__


def _extractores(carpeta: Path, tmp_path: Path, *, k: int = K) -> list[ExtractorIA]:
    respuestas = respuestas_por_clave(leer_grabaciones(carpeta / "grabaciones.jsonl"))
    return [
        ExtractorIA(
            ProveedorGrabado(
                respuestas, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=r
            ),
            tarifa=TARIFA,
            carpeta_de_trabajo=tmp_path / f"registro-{r}",
            reloj=_relojes(),
        )
        for r in range(1, k + 1)
    ]


# --- las peticiones del banco --------------------------------------------------------------------


def test_hay_una_peticion_por_cotizacion_y_repeticion_con_clave_distinta(corrida_grabada):
    _, lote = corrida_grabada
    assert len(lote.peticiones) == 3 * K
    assert len({p.clave for p in lote.peticiones}) == 3 * K
    assert lote.negadas == ()
    assert {p.r for p in lote.peticiones} == {1, 2}
    assert {p.tope_salida for p in lote.peticiones} == {TOPES.fichas_de_salida}  # 4.096


def test_la_peticion_lleva_las_instrucciones_y_la_cita_entre_los_delimitadores(corrida_grabada):
    _, lote = corrida_grabada
    peticion = next(p for p in lote.peticiones if p.clave == lote.clave_de[("COT-007", 1)])
    assert peticion.cuerpo["sistema"] == INSTRUCCIONES
    texto = peticion.cuerpo["mensajes"][0]["texto"]  # type: ignore[index]
    assert "Arena lavada: 906,10 Bs el m3" in texto
    assert [h["nombre"] for h in peticion.cuerpo["herramientas"]] == ["leer_cotizacion"]  # type: ignore[union-attr]


def test_la_cota_de_cada_peticion_es_la_unica_cuenta(corrida_grabada):
    _, lote = corrida_grabada
    peticion = lote.peticiones[0]
    mensaje = Mensaje("usuario", peticion.cuerpo["mensajes"][0]["texto"])  # type: ignore[index]
    assert peticion.fichas == fichas_de_entrada_cota(
        INSTRUCCIONES, (mensaje,), (HERRAMIENTA_DE_LECTURA,)
    )


# --- la medición: la misma tabla dos veces -------------------------------------------------------


def _medir(corrida_grabada, tmp_path: Path, nombre: str):
    carpeta, _ = corrida_grabada
    destino, resumen = ejecutar_ia(
        BANCO, tmp_path / nombre, extractores=_extractores(carpeta, tmp_path / nombre), ids=IDS,
        raiz_repo=Path(__file__).resolve().parents[2],
    )  # fmt: skip
    return json.loads(destino.read_text(encoding="utf-8")), resumen


def test_con_una_grabacion_de_prueba_la_medicion_da_la_misma_tabla_dos_veces(
    corrida_grabada, tmp_path: Path
):
    primera, resumen_1 = _medir(corrida_grabada, tmp_path, "uno")
    segunda, resumen_2 = _medir(corrida_grabada, tmp_path, "dos")
    assert primera == segunda
    assert resumen_1.replace(str(tmp_path / "uno"), "") == resumen_2.replace(
        str(tmp_path / "dos"), ""
    )


def test_la_tabla_por_campo_de_cada_corrida_es_la_calculada_a_mano(corrida_grabada, tmp_path: Path):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    primera, segunda = informe["corridas"]
    # 15 líneas de la verdad: 5 (COT-001) + 6 (COT-003) + 4 (COT-007). r = 1: la del cemento
    # Portland (COT-001) es omitida porque la rechazó el validador: 14 emparejadas, y el precio de
    # la piedra picada es el único campo mal entre ellas.
    for campo in CAMPOS_VERDAD:
        aciertos, total = (primera["por_campo"][campo][x] for x in ("aciertos", "total"))
        assert (aciertos, total) == (13 if campo == "precio" else 14, 15), campo
        aciertos, total = (segunda["por_campo"][campo][x] for x in ("aciertos", "total"))
        assert (aciertos, total) == (15, 15), campo
    assert primera["lineas_sobrantes"] == 0


def test_f12_linea_completa_omitidas_inventadas_y_discordancias_de_cada_corrida(
    corrida_grabada, tmp_path: Path
):
    """Las métricas de la §3.5 que faltaban (F12), con las mismas cuentas a mano de la prueba de
    arriba: r = 1, 15 líneas, una omitida (la rechazó el validador) y la piedra picada con el
    precio mal, así que 13 completas; r = 2, todo bien."""
    informe, resumen = _medir(corrida_grabada, tmp_path, "uno")
    primera, segunda = informe["corridas"]
    completa = [(c["linea_completa_correcta"]["aciertos"], c["linea_completa_correcta"]["total"])
                for c in (primera, segunda)]  # fmt: skip
    assert completa == [(13, 15), (15, 15)]
    assert (primera["lineas_omitidas"]["cuenta"], primera["lineas_omitidas"]["total"]) == (1, 15)
    assert segunda["lineas_omitidas"]["cuenta"] == 0
    assert primera["lineas_inventadas"]["cuenta"] == segunda["lineas_inventadas"]["cuenta"] == 0
    for corrida in (primera, segunda):
        por_formato = corrida["por_campo_por_formato"]
        assert sum(t["precio"]["total"] for t in por_formato.values()) == 15
        tablas = corrida["discordancias_con_la_regla"]
        assert set(tablas) == {"total", "solo_texto"}
        assert all(sum(c.values()) == 15 for c in tablas["total"].values())
    # F5: el resumen dice cada cifra por corrida, con coma decimal (13/15 = 86,7 %; 1/15 = 6,7 %)
    assert "Línea completa correcta por corrida: 86,7 %, 100,0 %" in resumen
    assert "Omitidas por corrida: 6,7 %, 0,0 %; inventadas: 0,0 %, 0,0 %" in resumen
    # F5: con n > 0 el intervalo de la línea completa está; las tres cotizaciones son de texto
    assert primera["linea_completa_correcta"]["intervalo_wilson_95"] is not None
    # F1: el desglose por formato de las métricas por línea (aquí, solo texto)
    for corrida, esperado in (
        (primera, ((13, 15), (1, 15), (0, 14))),
        (segunda, ((15, 15), (0, 15), (0, 15))),
    ):
        assert _tres(corrida["lineas_solo_texto"]) == esperado
        assert set(corrida["lineas_por_formato"]) == {"texto"}
        assert _tres(corrida["lineas_por_formato"]["texto"]) == esperado


def _tres(metricas: dict) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int]]:
    completa, omitidas, inventadas = (
        metricas[c] for c in ("linea_completa_correcta", "lineas_omitidas", "lineas_inventadas")
    )
    return (
        (completa["aciertos"], completa["total"]),
        (omitidas["cuenta"], omitidas["total"]),
        (inventadas["cuenta"], inventadas["total"]),
    )


def test_f4_las_discordancias_cuadran_con_la_ia_y_con_la_regla_sobre_las_mismas_lineas(
    corrida_grabada, tmp_path: Path
):
    """Oráculo cruzado (F4): por campo crítico, «ambos + solo IA» son los aciertos de la IA en esa
    corrida y «ambos + solo regla», los de la regla medida aparte (`ejecutar`, su propio JSON)
    sobre las mismas cotizaciones; igual solo en texto."""
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    destino, _ = ejecutar(BANCO, tmp_path / "regla", extractor="reglas", raiz_repo=RAIZ_REAL)
    de_la_regla = json.loads(destino.read_text(encoding="utf-8"))
    por_id = {c["id"]: c for c in de_la_regla["cotizaciones"]}
    regla = {campo: sum(por_id[i]["por_campo"][campo][0] for i in IDS) for campo in CRITICOS}
    regla_texto = {
        campo: sum(por_id[i]["por_campo"][campo][0] for i in IDS if por_id[i]["formato"] == "texto")
        for campo in CRITICOS
    }
    assert any(regla.values()), "la regla acierta algo en estas tres: el oráculo no es trivial"
    for corrida in informe["corridas"]:
        tablas = corrida["discordancias_con_la_regla"]
        for alcance, ia, de_regla in (
            ("total", corrida["por_campo"], regla),
            ("solo_texto", corrida["por_campo_solo_texto"], regla_texto),
        ):
            for campo in CRITICOS:
                casillas = tablas[alcance][campo]
                assert casillas["ambos"] + casillas["solo_ia"] == ia[campo]["aciertos"], campo
                assert casillas["ambos"] + casillas["solo_regla"] == de_regla[campo], campo


def test_f1_la_estabilidad_pass_k_se_desglosa_por_formato(corrida_grabada, tmp_path: Path):
    """Las tres cotizaciones son de texto: el desglose tiene solo «texto» y es la misma tabla."""
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    assert informe["estabilidad_pass_k_por_formato"] == {"texto": informe["estabilidad_pass_k"]}


def test_f7_una_lectura_que_no_queda_completa_no_suma_lineas_propuestas(
    corrida_grabada, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """F7 (protocolo §3.5: lo que no entra al emparejamiento es omitido, no propuesto): si la
    lectura termina `incompleta` aunque traiga propuestas ya validadas, el extractor devuelve cero
    líneas, y `lineas_propuestas` de la corrida tiene que ser 0, el mismo denominador de las
    inventadas. Se simula con el servicio real envuelto: su resultado pasa a `limite_de_salida`
    con sus propuestas intactas (el tipo `ResultadoLectura` lo admite)."""
    import dataclasses

    from asistente.cotizaciones.servicio import EstadoLectura
    from asistente.orquestador import MotivoFin
    from scripts.medicion_ia import extractor_ia

    real = extractor_ia.leer_cotizacion

    def cortada(*args, **kwargs):
        resultado = real(*args, **kwargs)
        assert resultado.propuestas, "la simulación necesita propuestas parciales"
        return dataclasses.replace(
            resultado, estado=EstadoLectura.INCOMPLETA, motivo=MotivoFin.LIMITE_DE_SALIDA
        )

    monkeypatch.setattr(extractor_ia, "leer_cotizacion", cortada)
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    for corrida in informe["corridas"]:
        assert corrida["lineas_propuestas"] == 0
        assert corrida["lineas_propuestas"] == corrida["lineas_inventadas"]["total"]
        assert (corrida["lineas_omitidas"]["cuenta"], corrida["lineas_omitidas"]["total"]) == (
            15,
            15,
        )
        assert [c["lineas_propuestas"] for c in corrida["cotizaciones"]] == [0, 0, 0]


def test_la_estabilidad_pass_k_cuenta_los_campos_correctos_en_las_k_corridas(
    corrida_grabada, tmp_path: Path
):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    # En las dos corridas acierta: todo salvo la línea omitida en r = 1 (14 de 15) y, en el
    # precio, además la piedra picada (13 de 15).
    for campo in CAMPOS_VERDAD:
        fila = informe["estabilidad_pass_k"][campo]
        assert (fila["aciertos"], fila["total"]) == (13 if campo == "precio" else 14, 15), campo


def test_la_exactitud_media_pass_1_es_el_promedio_de_las_corridas(corrida_grabada, tmp_path: Path):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    # Aciertos de las dos corridas juntas sobre sus totales: precio (13 + 15) de 30 y el resto
    # (14 + 15) de 30.
    fila = informe["exactitud_media_pass_1"]
    assert (fila["precio"]["aciertos"], fila["precio"]["total"]) == (28, 30)
    assert (fila["moneda"]["aciertos"], fila["moneda"]["total"]) == (29, 30)


def test_las_rechazadas_por_la_validacion_se_cuentan_aparte_y_su_linea_cuenta_como_omitida(
    corrida_grabada, tmp_path: Path
):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    assert [c["rechazadas_por_la_validacion"] for c in informe["corridas"]] == [1, 0]
    assert informe["rechazadas_por_la_validacion"] == {"por_corrida": [1, 0], "total": 1}
    # r = 1 propone 14 líneas (no 15): la rechazada no entra a `lineas`.
    assert [c["lineas_propuestas"] for c in informe["corridas"]] == [14, 15]


def test_los_errores_peligrosos_son_los_campos_criticos_mal_que_pasaron_el_validador(
    corrida_grabada, tmp_path: Path
):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    # r = 1: el precio de la piedra picada (acepta «3», que está en «3/4»); ninguno en moneda ni en
    # la tasa. r = 2: ninguno. La línea rechazada no es un error peligroso: es omitida.
    peligrosos = [c["errores_peligrosos"] for c in informe["corridas"]]
    assert [p["total"] for p in peligrosos] == [1, 0]
    assert [p["moneda"] for p in peligrosos] == [0, 0]
    assert peligrosos[0]["por_campo"] == {"precio": 1, "moneda": 0, "tasa_declarada": 0}
    assert informe["errores_peligrosos"]["maximo"] == 1


def test_el_costo_y_el_tiempo_salen_del_registro_ia(corrida_grabada, tmp_path: Path):
    informe, _ = _medir(corrida_grabada, tmp_path, "uno")
    # 3 cotizaciones por corrida · 2.300 / 10⁶ = 0,0069 USD; 3 · 1,5 s = 4,5 s; 2 corridas.
    for corrida in informe["corridas"]:
        assert Decimal(corrida["costo_usd"]) == Decimal("0.0069")
        assert corrida["segundos"] == 4.5
        assert (corrida["fichas_de_entrada"], corrida["fichas_de_salida"]) == (2700, 2100)
    assert Decimal(informe["costo_y_tiempo"]["costo_usd"]) == Decimal("0.0138")
    assert informe["costo_y_tiempo"]["segundos"] == 9.0


def test_el_informe_dice_que_es_la_ia_y_trae_el_manifiesto_del_banco(
    corrida_grabada, tmp_path: Path
):
    informe, resumen = _medir(corrida_grabada, tmp_path, "uno")
    assert informe["extractor"] == "ia"
    assert informe["k"] == K
    assert informe["manifiesto"]["sha256_indice"]
    assert "Banco de desarrollo: es una referencia" in resumen


def test_el_informe_no_trae_veredicto_porque_la_7_1_del_protocolo_aun_no_esta_firmada(
    corrida_grabada, tmp_path: Path
):
    """RF-232: «hasta entonces no hay veredicto». La medición da cifras y un banco de desarrollo
    (cota optimista); ninguna clave del informe, a cualquier profundidad, dice «veredicto»,
    «cumple», «aprobado» ni «supera»."""
    informe, resumen = _medir(corrida_grabada, tmp_path, "uno")

    def claves(valor):
        if isinstance(valor, dict):
            for clave, interior in valor.items():
                yield clave
                yield from claves(interior)
        elif isinstance(valor, list):
            for interior in valor:
                yield from claves(interior)

    prohibidas = ("veredicto", "cumple", "aprobad", "supera")
    assert [c for c in claves(informe) if any(p in c.lower() for p in prohibidas)] == []
    assert "veredicto" not in resumen.lower()


# --- el extractor, una cotización ---------------------------------------------------------------


def test_cada_linea_trae_los_diez_campos_y_su_fragmento_con_coma_decimal(
    corrida_grabada, tmp_path: Path
):
    carpeta, _ = corrida_grabada
    (primero, _) = _extractores(carpeta, tmp_path)
    extraccion = primero.extraer(BANCO / "COT-007.txt", Formato.TEXTO)
    assert isinstance(extraccion, Extraccion) and extraccion.leida
    assert [set(x) for x in extraccion.lineas] == [set(CAMPOS_VERDAD) | {"fragmento"}] * 4
    # El precio es el de la verdad, en la forma de la casa (punto de miles y coma decimal).
    assert [x["precio"] for x in extraccion.lineas] == ["1.254,18", "66,73", "40,38", "906,10"]
    assert extraccion.lineas[0]["fragmento"] == (
        "1) Pintura de tráfico blanca: 23 galón x Bs. 1.254,18 = Bs. 28.846,14"
    )


def test_la_tasa_bcv_de_las_condiciones_se_lee_como_bcv_y_sin_tasa_queda_vacia(
    corrida_grabada, tmp_path: Path
):
    carpeta, _ = corrida_grabada
    (primero, _) = _extractores(carpeta, tmp_path)
    bcv = primero.extraer(BANCO / "COT-001.txt", Formato.TEXTO).lineas
    sin_tasa = primero.extraer(BANCO / "COT-007.txt", Formato.TEXTO).lineas
    assert {x["tasa_declarada"] for x in bcv} == {"BCV"}
    assert {x["tasa_declarada"] for x in sin_tasa} == {None}


def test_la_tasa_declarada_con_cifra_se_conserva_como_cifra(tmp_path: Path):
    texto = "Cemento gris tipo I: Bs 1.250,00\nTasa 36,5 Bs por dólar"
    contenido = texto.encode()
    banco = tmp_path / "banco"
    banco.mkdir()
    (banco / "t.txt").write_bytes(contenido)
    huellas = {"t.txt": hashlib.sha256(contenido).hexdigest()}
    linea = {
        **{c: None for c in CAMPOS_VERDAD},
        "insumo": "Cemento gris tipo I", "precio": "1.250,00", "moneda": "Bs",
        "tasa_declarada": "36,5", "condiciones": None,
        "cita": {
            "fragmento": "Cemento gris tipo I: Bs 1.250,00",
            "fragmento_moneda": None,
            "fragmento_tasa": "Tasa 36,5 Bs por dólar",
        },
    }  # fmt: skip
    llamada = LlamadaHerramienta(
        "c1", "leer_cotizacion", {"transcripcion": None, "lineas": [linea], "ilegibles": []}
    )
    guion = ProveedorGuionado(
        [Turno("", (llamada,), FinTurno.HERRAMIENTAS, Uso(10, 5))],
        envia_fuera_del_equipo=True,
        admite_adjuntos=True,
    )
    extractor = ExtractorIA(
        guion, tarifa=TARIFA, carpeta_de_trabajo=tmp_path / "reg", banco=sellado(banco, huellas)
    )
    (resultado,) = extractor.extraer(banco / "t.txt", Formato.TEXTO).lineas
    assert resultado["tasa_declarada"] == "36,5"


def test_una_linea_rechazada_no_va_en_lineas_y_guarda_su_causa(corrida_grabada, tmp_path: Path):
    carpeta, _ = corrida_grabada
    (primero, segundo) = _extractores(carpeta, tmp_path)
    extraccion = primero.extraer(BANCO / "COT-001.txt", Formato.TEXTO)
    assert len(extraccion.lineas) == 4
    assert "Cemento Portland tipo I" not in {x["insumo"] for x in extraccion.lineas}
    detalle = primero.detalles["COT-001.txt"]
    assert [r.causa for r in detalle.rechazos] == ["cita_no_literal"]
    assert segundo.extraer(BANCO / "COT-001.txt", Formato.TEXTO).lineas[4]["insumo"] == (
        "Cemento Portland tipo I"
    )


def test_el_detalle_sale_del_registro_ia_en_una_base_temporal(corrida_grabada, tmp_path: Path):
    carpeta, _ = corrida_grabada
    (primero, _) = _extractores(carpeta, tmp_path)
    primero.extraer(BANCO / "COT-007.txt", Formato.TEXTO)
    detalle = primero.detalles["COT-007.txt"]
    assert (detalle.fichas_entrada, detalle.fichas_salida, detalle.segundos) == (900, 700, 1.5)
    assert detalle.costo == Decimal("0.0023")
    assert (detalle.leida, detalle.estado, detalle.pendiente) == (True, "completa", False)
    primero.cerrar()
    base = primero.ruta_del_registro
    assert base.is_file() and tmp_path in base.parents  # fuera del repositorio
    motor = create_engine(f"sqlite:///{base.as_posix()}")
    with motor.connect() as conexion:
        sesiones = volcado(conexion)["ia_sesiones"]
    motor.dispose()
    assert [s["capacidad"] for s in sesiones] == ["cotizaciones"]


def test_una_clave_sin_grabacion_deja_la_cotizacion_no_leida_y_su_clave_pendiente(tmp_path: Path):
    proveedor = ProveedorGrabado({}, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=1)
    extractor = ExtractorIA(proveedor, tarifa=TARIFA, carpeta_de_trabajo=tmp_path / "reg")
    extraccion = extractor.extraer(BANCO / "COT-002.txt", Formato.TEXTO)
    assert (extraccion.leida, extraccion.lineas) == (False, [])
    assert "sin respuesta grabada" in (extraccion.motivo or "")
    assert extractor.detalles["COT-002.txt"].pendiente is True
    assert len(proveedor.pendientes) == 1


def test_un_texto_que_no_es_utf8_no_se_lee_y_no_llega_al_proveedor(tmp_path: Path):
    contenido = "Cañería: $ 1,00".encode("latin-1")
    banco = tmp_path / "banco"
    banco.mkdir()
    (banco / "x.txt").write_bytes(contenido)
    huellas = {"x.txt": hashlib.sha256(contenido).hexdigest()}
    proveedor = ProveedorGrabado({}, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=1)
    extractor = ExtractorIA(
        proveedor, tarifa=TARIFA, carpeta_de_trabajo=tmp_path / "reg", banco=sellado(banco, huellas)
    )
    extraccion = extractor.extraer(banco / "x.txt", Formato.TEXTO)
    assert extraccion.leida is False and "UTF-8" in (extraccion.motivo or "")
    assert proveedor.pendientes == []  # ni siquiera se armó la petición


def test_un_archivo_fuera_de_las_carpetas_de_casos_no_se_mide(tmp_path: Path):
    archivo = tmp_path / "cotizacion_de_la_empresa.txt"
    archivo.write_text("Cemento: $ 10,00", encoding="utf-8")
    proveedor = ProveedorGrabado({}, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=1)
    extractor = ExtractorIA(proveedor, tarifa=TARIFA, carpeta_de_trabajo=tmp_path / "reg")
    with pytest.raises(CasoInvalido, match="fuera"):
        extractor.extraer(archivo, Formato.TEXTO)
    assert proveedor.pendientes == []


def test_el_extractor_declara_su_nombre_y_los_formatos_que_lee(tmp_path: Path):
    extractor = ExtractorIA(
        ProveedorGrabado({}, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=1),
        tarifa=TARIFA,
        carpeta_de_trabajo=tmp_path / "reg",
    )
    assert extractor.nombre == "ia"
    assert extractor.formatos == {Formato.TEXTO, Formato.PDF, Formato.IMAGEN}


# --- el formato del índice y el del archivo -------------------------------------------------------


@pytest.mark.parametrize(
    ("nombre", "datos"),
    [
        ("A-051.jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 64),
        ("A-052.jpeg", b"\xff\xd8\xff\xe1" + b"\x00" * 64),
        ("A-053.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 64),
    ],
)
def test_una_imagen_es_una_png_o_una_jpeg(nombre: str, datos: bytes, tmp_path: Path):
    """La lectura llega al proveedor (queda pendiente de su grabación): no se niega antes."""
    (tmp_path / nombre).write_bytes(datos)
    banco = sellado(tmp_path, {nombre: hashlib.sha256(datos).hexdigest()})
    proveedor = ProveedorGrabado({}, constructor=peticion_gemini, lector=lector_de_mentira, r=1)
    extractor = ExtractorIA(
        proveedor, tarifa=TARIFA, carpeta_de_trabajo=tmp_path / "reg", banco=banco
    )
    extractor.extraer(tmp_path / nombre, Formato.IMAGEN)
    assert extractor.detalles[nombre].pendiente is True
    assert len(proveedor.pendientes) == 1


def test_un_formato_del_indice_que_no_es_el_del_archivo_es_un_banco_invalido(tmp_path: Path):
    """Ni se arma la petición ni se mide: contarlo como no leída sería cargarle a la IA un error
    de quien armó el banco."""
    datos = b"Cemento gris: $ 12,50 el saco\n"
    (tmp_path / "A-001.txt").write_bytes(datos)
    banco = sellado(tmp_path, {"A-001.txt": hashlib.sha256(datos).hexdigest()})
    ruta = tmp_path / "A-001.txt"
    mensaje = "«A-001.txt»: el índice dice «pdf» y el archivo es de formato «texto»"
    with pytest.raises(BancoInvalido, match=mensaje):
        peticiones_del_banco(
            [("A-001", ruta, Formato.PDF)],
            constructor=cuerpo_de_mentira, tarifa=TARIFA, k=K, banco=banco,
        )  # fmt: skip
    proveedor = ProveedorGrabado({}, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=1)
    extractor = ExtractorIA(
        proveedor, tarifa=TARIFA, carpeta_de_trabajo=tmp_path / "reg", banco=banco
    )
    with pytest.raises(BancoInvalido, match=mensaje):
        extractor.extraer(ruta, Formato.PDF)


# --- los PDF, como en el producto -----------------------------------------------------------------


def _linea_citada(insumo: str, precio: str) -> dict:
    return {
        **{c: None for c in CAMPOS_VERDAD},
        "insumo": insumo, "precio": precio, "moneda": "Bs", "condiciones": None,
        "cita": {
            "fragmento": f"{insumo}: Bs {precio}",
            "fragmento_moneda": None,
            "fragmento_tasa": None,
        },
    }  # fmt: skip


def test_las_citas_de_un_pdf_con_texto_se_comprueban_contra_el_pdf(tmp_path: Path):
    """El modelo leyó 609,10 donde el PDF dice 906,10, y así lo escribió en su transcripción. En
    Sílice esa línea se rechaza; medida contra la transcripción, era un error peligroso."""
    datos = pdf("Cemento gris: Bs 1.250,00", "Arena lavada: Bs 906,10")
    (tmp_path / "A-041.pdf").write_bytes(datos)
    lectura = {
        "transcripcion": "Cemento gris: Bs 1.250,00\nArena lavada: Bs 609,10",
        "lineas": [
            _linea_citada("Cemento gris", "1.250,00"),
            _linea_citada("Arena lavada", "609,10"),
        ],
        "ilegibles": [],
    }
    llamada = LlamadaHerramienta("c1", "leer_cotizacion", lectura)
    guion = ProveedorGuionado(
        [Turno("", (llamada,), FinTurno.HERRAMIENTAS, Uso(10, 5))],
        envia_fuera_del_equipo=True,
        admite_adjuntos=True,
    )
    extractor = ExtractorIA(
        guion,
        tarifa=TARIFA,
        carpeta_de_trabajo=tmp_path / "reg",
        banco=sellado(tmp_path, {"A-041.pdf": hashlib.sha256(datos).hexdigest()}),
    )
    extraccion = extractor.extraer(tmp_path / "A-041.pdf", Formato.PDF)
    assert [x["insumo"] for x in extraccion.lineas] == ["Cemento gris"]
    assert [r.causa for r in extractor.detalles["A-041.pdf"].rechazos] == ["cita_no_literal"]
    ((_, (enviado,), _),) = guion.recibidos
    assert enviado.adjuntos == ()
    assert "Arena lavada: Bs 906,10" in enviado.texto


PDF_NO_ADMITIDOS = pytest.mark.parametrize(
    "datos",
    [b"%PDF-1.7\nroto", pdf("Piedra", cifrado=StandardEncryption("", "x"))],
    ids=["danado", "que-restringe-copiar"],
)


@PDF_NO_ADMITIDOS
def test_un_pdf_que_el_producto_no_admite_queda_negado_y_los_demas_siguen(
    tmp_path: Path, datos: bytes
):
    """Sílice no deja subirlo: cuenta como no leída, con el mismo mensaje, y no impide sellar ni
    enviar las demás cotizaciones."""
    texto = b"Cemento gris: $ 12,50 el saco\n"
    (tmp_path / "A-041.pdf").write_bytes(datos)
    (tmp_path / "A-001.txt").write_bytes(texto)
    banco = sellado(
        tmp_path,
        {
            "A-041.pdf": hashlib.sha256(datos).hexdigest(),
            "A-001.txt": hashlib.sha256(texto).hexdigest(),
        },
    )
    del_banco = peticiones_del_banco(
        [
            ("A-041", tmp_path / "A-041.pdf", Formato.PDF),
            ("A-001", tmp_path / "A-001.txt", Formato.TEXTO),
        ],
        constructor=peticion_gemini, tarifa=TARIFA, k=K, banco=banco,
    )  # fmt: skip
    assert del_banco.negadas == (("A-041", MENSAJE_PDF),)
    assert list(del_banco.clave_de) == [("A-001", 1), ("A-001", 2)]

    proveedor = ProveedorGrabado({}, constructor=peticion_gemini, lector=lector_de_mentira, r=1)
    extractor = ExtractorIA(
        proveedor, tarifa=TARIFA, carpeta_de_trabajo=tmp_path / "reg", banco=banco
    )
    extraccion = extractor.extraer(tmp_path / "A-041.pdf", Formato.PDF)
    assert (extraccion.leida, extraccion.lineas, extraccion.motivo) == (False, [], MENSAJE_PDF)
    assert extractor.detalles["A-041.pdf"].estado == "negada"
    assert proveedor.pendientes == []


@PDF_NO_ADMITIDOS
def test_el_formato_del_indice_se_exige_tambien_de_un_pdf_que_no_se_admite(
    tmp_path: Path, datos: bytes
):
    ruta = tmp_path / "A-041.pdf"
    ruta.write_bytes(datos)
    with pytest.raises(BancoInvalido, match="el índice dice «imagen» y el archivo es de formato"):
        peticiones_del_banco(
            [("A-041", ruta, Formato.IMAGEN)],
            constructor=peticion_gemini, tarifa=TARIFA, k=K,
            banco=sellado(tmp_path, {"A-041.pdf": hashlib.sha256(datos).hexdigest()}),
        )  # fmt: skip


# --- la métrica por línea que usa pass^k ---------------------------------------------------------


def test_aciertos_por_linea_concuerda_con_exactitud_por_campo():
    verdad = _verdad("COT-002")
    propuestas = [{**{c: v[c] for c in CAMPOS_VERDAD}, "fragmento": "x"} for v in verdad]
    propuestas[1]["moneda"] = "Bs"  # un error de moneda en la segunda
    por_linea = aciertos_por_linea(propuestas, verdad)
    assert [linea["moneda"] for linea in por_linea] == [True, False, True]  # type: ignore[index]
    esperado = exactitud_por_campo(propuestas, verdad)
    for campo in CAMPOS_VERDAD:
        suma = sum(1 for linea in por_linea if linea is not None and linea[campo])
        assert (suma, len(verdad)) == esperado[campo], campo


def test_una_linea_de_la_verdad_sin_pareja_no_tiene_aciertos():
    verdad = _verdad("COT-002")
    assert aciertos_por_linea([], verdad) == [None, None, None]


# --- la entrada de la medición y el registro de la IA en `EXTRACTORES` ---------------------------


def test_el_manifiesto_de_la_corrida_entra_al_informe(corrida_grabada, tmp_path: Path):
    carpeta, _ = corrida_grabada
    manifiesto = manifiesto_de_a(
        BANCO, carpeta / "grabaciones.jsonl", modelo="m", razonamiento="low", temperatura=0
    )
    destino, _ = ejecutar_ia(
        BANCO,
        tmp_path / "con-manifiesto",
        extractores=_extractores(carpeta, tmp_path),
        ids=IDS,
        manifiesto=manifiesto,
    )
    informe = json.loads(destino.read_text(encoding="utf-8"))
    assert informe["manifiesto"]["sha256_grabaciones"] == manifiesto["sha256_grabaciones"]
    assert informe["manifiesto"]["sha256"] == manifiesto["sha256"]
    assert informe["manifiesto"]["sha256_indice"]  # lo propio de la medición sigue ahí


def test_pedir_una_cotizacion_que_no_esta_en_el_banco_es_un_banco_invalido(
    corrida_grabada, tmp_path: Path
):
    carpeta, _ = corrida_grabada
    with pytest.raises(BancoInvalido, match="COT-999"):
        ejecutar_ia(
            BANCO, tmp_path / "x", extractores=_extractores(carpeta, tmp_path), ids=["COT-999"]
        )


def test_sin_corridas_no_hay_medicion(tmp_path: Path):
    with pytest.raises(BancoInvalido, match="k >= 1"):
        ejecutar_ia(BANCO, tmp_path / "x", extractores=[], ids=IDS)


def test_el_informe_no_se_escribe_dentro_del_repositorio(corrida_grabada, tmp_path: Path):
    carpeta, _ = corrida_grabada
    with pytest.raises(DestinoInvalido):
        ejecutar_ia(
            BANCO,
            RAIZ_REAL / "informe-de-la-ia-que-no-debe-existir",
            extractores=_extractores(carpeta, tmp_path),
            ids=IDS,
        )
    assert not (RAIZ_REAL / "informe-de-la-ia-que-no-debe-existir").exists()


def test_la_ia_esta_registrada_pero_pide_el_adaptador_real_de_t12(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
):
    assert "ia" in EXTRACTORES
    with pytest.raises(AdaptadorDeIANoDisponible, match="T12"):
        EXTRACTORES["ia"]()
    salida = tmp_path / "salida"
    codigo = main(["--banco", str(BANCO), "--salida", str(salida), "--extractor", "ia"])
    assert codigo == 2
    assert "T12" in capsys.readouterr().out
    assert not salida.exists()  # no escribió nada


def test_la_linea_base_sigue_midiendo_igual_con_la_ia_registrada(tmp_path: Path):
    destino, _ = ejecutar(BANCO, tmp_path / "reglas", extractor="reglas")
    informe = json.loads(destino.read_text(encoding="utf-8"))
    assert informe["extractor"] == "reglas"
    assert "corridas" not in informe  # el informe de la línea base no cambió de forma


# --- el tope de 90 s de RNF-32, medido con lo que tardó Google (decisión del 2026-12-23) ---------
# En la corrida oficial el transporte espera hasta 300 s cada respuesta («espere 300 segundos»),
# y la medición sigue aplicando el tope de 90 s por lectura de RNF-32 con el mismo servicio del
# producto: `ProveedorGrabado` adelanta su reloj lo que tardó cada respuesta grabada, y
# `leer_cotizacion` decide con `segundos >= TOPES.segundos` (servicio.py). A los 90,0 s justos la
# lectura ya es `fallida` (`tope_de_tiempo`), como en el producto.


def _extractores_con_latencias(
    carpeta: Path, tmp_path: Path, latencias: dict[str, float]
) -> list[ExtractorIA]:
    respuestas = respuestas_por_clave(leer_grabaciones(carpeta / "grabaciones.jsonl"))
    extractores = []
    for r in range(1, K + 1):
        grabado = ProveedorGrabado(
            respuestas, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=r,
            latencias=latencias,
        )  # fmt: skip
        extractores.append(
            ExtractorIA(
                grabado,
                tarifa=TARIFA,
                carpeta_de_trabajo=tmp_path / f"registro-{r}",
                reloj=grabado.reloj,
            )  # fmt: skip
        )
    return extractores


def test_la_lectura_que_tardo_90_segundos_o_mas_cuenta_como_fallida_por_el_tope(
    corrida_grabada, tmp_path: Path
):
    carpeta, lote = corrida_grabada
    latencias = {
        lote.clave_de[("COT-001", 1)]: 90.5,
        lote.clave_de[("COT-003", 1)]: 89.75,
        lote.clave_de[("COT-007", 1)]: 90.0,
        lote.clave_de[("COT-001", 2)]: 12.25,
    }
    destino, resumen = ejecutar_ia(
        BANCO, tmp_path / "m", extractores=_extractores_con_latencias(carpeta, tmp_path, latencias),
        ids=IDS, raiz_repo=RAIZ_REAL,
    )  # fmt: skip
    informe = json.loads(destino.read_text(encoding="utf-8"))
    primera, segunda = informe["corridas"]
    assert {c["id"]: (c["estado"], c["motivo"]) for c in primera["cotizaciones"]} == {
        "COT-001": ("fallida", "tope_de_tiempo"),
        "COT-003": ("completa", "fin_del_modelo"),
        "COT-007": ("fallida", "tope_de_tiempo"),
    }
    assert {c["motivo"] for c in segunda["cotizaciones"]} == {"fin_del_modelo"}
    assert primera["pasaron_el_tope_de_tiempo"] == ["COT-001", "COT-007"]
    assert segunda["pasaron_el_tope_de_tiempo"] == []
    assert informe["tope_de_tiempo"] == {
        "segundos": TOPES.segundos, "por_corrida": [2, 0], "total": 2,
    }  # fmt: skip
    # La respuesta llegó: se registra y se paga (3 · 0,0023 USD), pero no propone nada. Solo
    # COT-003 suma sus 6 líneas, y la del cemento Portland de COT-001 ya no llega al validador.
    assert Decimal(primera["costo_usd"]) == Decimal("0.0069")
    assert primera["lineas_propuestas"] == 6
    assert primera["rechazadas_por_la_validacion"] == 0
    # La latencia de todas queda anotada: 90,5 + 89,75 + 90,0 en r = 1; 12,25 en r = 2.
    assert (primera["segundos"], segunda["segundos"]) == (270.25, 12.25)
    assert "Pasaron el tope de 90 s por lectura (cuentan como fallidas): 2 [2, 0]" in resumen


def test_el_informe_dice_cuantas_ilegibles_habia_y_cuantas_declaro_la_ia(tmp_path: Path):
    """Protocolo §3.4: el cemento no tiene UN precio, y lo correcto es no proponerlo. En r = 1 la IA
    lo declara ilegible; en r = 2 propone el 8, que está en la cita y pasa el validador: es una
    línea inventada (1 de 2 propuestas), no un acierto ni un error peligroso."""
    arena, cemento = "Arena lavada: $ 12,50 el m3", "Cemento gris: entre $ 8 y $ 10 el saco"
    datos = f"{arena}\n{cemento}\n".encode()
    (tmp_path / "A-001.txt").write_bytes(datos)
    calla = dict.fromkeys(
        ("tasa_declarada", "fecha", "validez_dias", "proveedor", "iva_incluido", "flete_aparte")
    )
    verdad = {"insumo": "Arena lavada", "unidad": "m3", "precio": "12,50", "moneda": "USD", **calla}
    (tmp_path / "A-001.json").write_text(
        json.dumps({"lineas": [verdad], "ilegibles": 1}), encoding="utf-8"
    )
    una = {"id": "A-001", "formato": "texto", "archivo": "A-001.txt", "verdad": "A-001.json"}
    (tmp_path / "indice.json").write_text(
        json.dumps({"banco": "evaluacion", "cotizaciones": [una]}), encoding="utf-8"
    )
    banco = sellado(tmp_path, {"A-001.txt": hashlib.sha256(datos).hexdigest()})

    def leida(insumo: str, unidad: str, precio: str, fragmento: str) -> dict:
        cita = {"fragmento": fragmento, "fragmento_moneda": None, "fragmento_tasa": None}
        propia = {"insumo": insumo, "unidad": unidad, "precio": precio, "moneda": "USD"}
        return {**propia, **calla, "condiciones": None, "cita": cita}

    buena = leida("Arena lavada", "m3", "12,50", arena)
    respuestas = {
        1: respuesta_de_lineas(
            [buena], ilegibles=[{"fragmento": cemento, "motivo": "da dos precios"}]
        ),
        2: respuesta_de_lineas([buena, leida("Cemento gris", "saco", "8", cemento)]),
    }
    lote = peticiones_del_banco(
        [("A-001", tmp_path / "A-001.txt", Formato.TEXTO)],
        constructor=cuerpo_de_mentira, tarifa=TARIFA, k=K, banco=banco,
    )  # fmt: skip
    grabadas = {
        clave: Grabacion(
            clave, r, Uso(900, 700), "gemini-helium", PAGADA, respuesta_cruda=respuestas[r]
        )
        for (_, r), clave in lote.clave_de.items()
    }
    destino, resumen = ejecutar_ia(
        tmp_path, tmp_path / "m", raiz_repo=RAIZ_REAL,
        extractores=[
            ExtractorIA(
                ProveedorGrabado(
                    grabadas, constructor=cuerpo_de_mentira, lector=lector_de_mentira, r=r
                ),
                tarifa=TARIFA, carpeta_de_trabajo=tmp_path / f"reg-{r}", banco=banco,
            )
            for r in (1, 2)
        ],
    )  # fmt: skip
    informe = json.loads(destino.read_text(encoding="utf-8"))
    assert informe["banco"] == {"cotizaciones": 1, "lineas": 1, "ilegibles": 1}
    primera, segunda = informe["corridas"]
    assert [
        (c["cotizaciones"][0]["ilegibles_en_la_verdad"],
         c["cotizaciones"][0]["ilegibles_declaradas"])
        for c in (primera, segunda)
    ] == [(1, 1), (1, 0)]  # fmt: skip
    assert [
        (c["lineas_omitidas"]["cuenta"], c["lineas_inventadas"]["cuenta"],
         c["lineas_inventadas"]["total"], c["errores_peligrosos"]["total"])
        for c in (primera, segunda)
    ] == [(0, 0, 1, 0), (0, 1, 2, 0)]  # fmt: skip
    assert "1 líneas en la verdad y 1 ilegibles (lo correcto es no proponerlas)" in resumen


def test_sin_latencias_grabadas_ninguna_lectura_pasa_el_tope(corrida_grabada, tmp_path: Path):
    carpeta, _ = corrida_grabada
    destino, resumen = ejecutar_ia(
        BANCO, tmp_path / "m", extractores=_extractores_con_latencias(carpeta, tmp_path, {}),
        ids=IDS, raiz_repo=RAIZ_REAL,
    )  # fmt: skip
    informe = json.loads(destino.read_text(encoding="utf-8"))
    assert informe["tope_de_tiempo"] == {
        "segundos": TOPES.segundos, "por_corrida": [0, 0], "total": 0,
    }  # fmt: skip
    assert [c["segundos"] for c in informe["corridas"]] == [0.0, 0.0]
    assert "Pasaron el tope de 90 s por lectura (cuentan como fallidas): 0 [0, 0]" in resumen
