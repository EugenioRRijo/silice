"""El guion del peldaño 1 de la medición de IA (diseño de la corrida, §3 y §7; bitácora del carril
de A, «Para el peldaño 1»): `scripts/medicion_ia/peldano_1.py`.

Lo corre Eugenio con su clave de la capa gratuita. Estas pruebas no abren la red ni usan una clave
real: el `abrir` de `TransporteHTTP` es falso (contesta lo que la prueba programa), el almacén de
claves es un diccionario y el reloj es de mentira (la espera lo adelanta, nada duerme).

Lo que se prueba: la clave no sale en la pantalla, en los archivos de la carpeta ni en la traza de
un error; un formato inválido no se guarda; la carpeta de la corrida va fuera del repositorio; solo
salen casos construidos del banco de desarrollo; como mucho 3 envíos, con 13 s o más entre uno y
otro; un 429 deja la corrida en pausa con un mensaje de cuándo reintentar; reanudar no reenvía lo
ya grabado; y el informe trae lo que el peldaño tiene que confirmar.
"""

from __future__ import annotations

import io
import json
import urllib.error
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from asistente.cotizaciones.casos_construidos import CasoInvalido
from scripts.medicion_ia import peldano_1
from scripts.medicion_ia.peldano_1 import (
    MAXIMO_DE_ENVIOS,
    RUTAS,
    SEGUNDOS_ENTRE_ENVIOS,
    CasoNoPermitido,
    main,
    peticiones_del_peldano,
)

RAIZ = Path(__file__).resolve().parents[2]
BANCO = RAIZ / "tests" / "fixtures" / "cotizaciones"
GUIA = RAIZ / "docs" / "guias" / "peldano-1.md"
#: Ficticia, con la forma de una clave de Google (AIza y 35 caracteres o más). La cola «QZXW» no
#: aparece en ningún otro texto de la prueba: si sale, salió la clave (o su parte final).
CLAVE = "AIzaFICTICIA-de-prueba_0123456789abcdeQZXW"
LECTURA = {
    "transcripcion": None,
    "lineas": [
        {
            "insumo": "Cemento Portland tipo I",
            "unidad": "saco",
            "precio": "10,22",
            "moneda": "USD",
            "tasa_declarada": None,
            "fecha": None,
            "validez_dias": None,
            "proveedor": None,
            "iva_incluido": None,
            "flete_aparte": None,
            "condiciones": None,
            "cita": {
                "fragmento": "Cemento Portland tipo I: USD 10,22 el saco",
                "fragmento_moneda": None,
                "fragmento_tasa": None,
            },
        }
    ],
    "ilegibles": [],
}


class Reloj:
    """Un reloj de mentira: la espera lo adelanta y nada duerme de verdad."""

    def __init__(self, inicio: float = 1_000_000.0) -> None:
        self.ahora = inicio
        self.esperas: list[float] = []

    def __call__(self) -> float:
        return self.ahora

    def esperar(self, segundos: float) -> None:
        self.esperas.append(segundos)
        self.ahora += max(segundos, 0.0)


def _respuesta(argumentos: Mapping[str, Any] = LECTURA, fin: str = "STOP") -> dict[str, Any]:
    return {
        "candidates": [
            {
                "content": {"role": "model", "parts": [{"text": json.dumps(argumentos)}]},
                "finishReason": fin,
                "index": 0,
            }
        ],
        "usageMetadata": {
            "promptTokenCount": 1500,
            "candidatesTokenCount": 120,
            "thoughtsTokenCount": 64,
            "totalTokenCount": 1684,
        },
        "modelVersion": "gemini-helium",
        "responseId": "respuesta-de-prueba",
    }


def _http(codigo: int, cuerpo: Mapping[str, Any]) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        "https://x.invalido/",
        codigo,
        "error",
        None,  # type: ignore[arg-type]
        io.BytesIO(json.dumps(cuerpo).encode()),
    )


def _cuota(por_dia: bool) -> dict[str, Any]:
    cuota = (
        "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
        if por_dia
        else ("GenerateRequestsPerMinutePerProjectPerModel-FreeTier")
    )
    return {
        "error": {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "message": "You exceeded your current quota, please check your plan and billing.",
            "details": [
                {
                    "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                    "violations": [
                        {"quotaMetric": "generate_content_free_tier_requests", "quotaId": cuota}
                    ],
                },
                {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "41s"},
            ],
        }
    }


class Abrir:
    """El `abrir` de `TransporteHTTP`, falso: `plan` dice qué pasa en cada llamada (desde 1); sin
    plan, contesta una lectura válida. Anota el instante, el pedido y el texto enviado."""

    def __init__(self, reloj: Reloj, plan: Mapping[int, Any] | None = None) -> None:
        self.reloj = reloj
        self.plan = dict(plan or {})
        self.instantes: list[float] = []
        self.pedidos: list[Any] = []

    def __call__(self, pedido: Any, *, timeout: float) -> io.BytesIO:
        self.instantes.append(self.reloj())
        self.pedidos.append(pedido)
        resultado = self.plan.get(len(self.pedidos), _respuesta())
        if isinstance(resultado, BaseException):
            raise resultado
        return io.BytesIO(json.dumps(resultado).encode())

    def textos(self) -> list[str]:
        return [json.loads(p.data)["contents"][0]["parts"][-1]["text"] for p in self.pedidos]


class Almacen:
    """El almacén de claves, en un diccionario (cumple `AlmacenDeClaves`)."""

    def __init__(self) -> None:
        self.datos: dict[tuple[str, str], str] = {}

    def get_password(self, servicio: str, usuario: str) -> str | None:
        return self.datos.get((servicio, usuario))

    def set_password(self, servicio: str, usuario: str, clave: str) -> None:
        self.datos[(servicio, usuario)] = clave

    def delete_password(self, servicio: str, usuario: str) -> None:
        self.datos.pop((servicio, usuario), None)


def _con_clave() -> Almacen:
    almacen = Almacen()
    almacen.set_password("silice-ia", "tesis-gemini-gratis", CLAVE)
    return almacen


def _correr(carpeta: Path, abrir: Abrir, reloj: Reloj, almacen: Almacen | None = None) -> int:
    """Solo A: este `Abrir` contesta lecturas. B en el peldaño 1 está en `test_peldano_1_b.py`."""
    return main(
        ["correr", "--carpeta", str(carpeta)],
        almacen=almacen or _con_clave(),
        abrir=abrir,
        reloj=reloj,
        esperar=reloj.esperar,
        con_b=False,
    )


def _archivos(carpeta: Path) -> str:
    return "".join(
        a.read_bytes().decode("utf-8", errors="replace") for a in carpeta.rglob("*") if a.is_file()
    )


def _sin_la_clave(texto: str) -> None:
    assert CLAVE not in texto
    assert "QZXW" not in texto  # ni su parte final


# --- guardar-clave --------------------------------------------------------------------------------


def test_guardar_clave_la_guarda_con_el_identificador_gratis_y_no_la_imprime(capsys):
    almacen = Almacen()
    avisos: list[str] = []

    def leer(aviso: str) -> str:
        avisos.append(aviso)
        return f"  {CLAVE}  "  # pegada con blancos alrededor

    assert main(["guardar-clave"], leer_clave=leer, almacen=almacen) == 0
    assert almacen.datos == {("silice-ia", "tesis-gemini-gratis"): CLAVE}
    salida = capsys.readouterr()
    _sin_la_clave(salida.out + salida.err + "".join(avisos))
    assert "tesis-gemini-gratis" in salida.out


@pytest.mark.parametrize(
    "mala",
    ["", "sk-ant-api03-ficticia-QZXW", "AIzaCORTA-QZXW", f"{CLAVE}\notra", "clave QZXW blancos"],
)
def test_guardar_clave_rechaza_un_formato_invalido_y_no_guarda_nada(capsys, mala: str):
    almacen = Almacen()
    assert main(["guardar-clave"], leer_clave=lambda _: mala, almacen=almacen) != 0
    assert almacen.datos == {}
    salida = capsys.readouterr()
    assert "QZXW" not in salida.out + salida.err
    assert "no se guardó" in salida.out.lower()


def test_borrar_clave_la_quita_del_almacen(capsys):
    almacen = _con_clave()
    assert main(["borrar-clave"], almacen=almacen) == 0
    assert almacen.datos == {}
    _sin_la_clave(capsys.readouterr().out)


def test_correr_sin_clave_guardada_dice_que_se_guarde_primero(tmp_path: Path, capsys):
    reloj = Reloj()
    abrir = Abrir(reloj)
    assert _correr(tmp_path / "corrida", abrir, reloj, almacen=Almacen()) != 0
    assert abrir.pedidos == []
    assert "guardar-clave" in capsys.readouterr().out


# --- la carpeta de la corrida ---------------------------------------------------------------------


def test_la_carpeta_dentro_del_repositorio_se_niega(capsys):
    reloj = Reloj()
    abrir = Abrir(reloj)
    carpeta = RAIZ / "corrida-del-peldano-1-de-prueba"
    assert _correr(carpeta, abrir, reloj) != 0
    assert not carpeta.exists()
    assert abrir.pedidos == []
    assert "fuera" in capsys.readouterr().out


def test_la_carpeta_dentro_de_otro_repositorio_se_niega(tmp_path: Path):
    (tmp_path / "otro" / ".git").mkdir(parents=True)
    reloj = Reloj()
    abrir = Abrir(reloj)
    assert _correr(tmp_path / "otro" / "corrida", abrir, reloj) != 0
    assert abrir.pedidos == []


def test_la_carpeta_fuera_del_repositorio_se_crea(tmp_path: Path):
    reloj = Reloj()
    carpeta = tmp_path / "no" / "existe" / "todavia"
    assert _correr(carpeta, Abrir(reloj), reloj) == 0
    assert (carpeta / "informe.md").is_file()


# --- solo casos construidos del banco de desarrollo -----------------------------------------------


def test_los_casos_son_dos_o_tres_del_banco_de_desarrollo():
    assert 2 <= len(RUTAS) <= MAXIMO_DE_ENVIOS
    assert all(r.resolve().parent == BANCO.resolve() for r in RUTAS)
    indice = json.loads((BANCO / "indice.json").read_text(encoding="utf-8"))
    assert isinstance(indice.get("semilla"), int)  # generado: el de desarrollo, no el de evaluación


def test_lo_que_sale_es_el_texto_de_esos_casos(tmp_path: Path):
    reloj = Reloj()
    abrir = Abrir(reloj)
    assert _correr(tmp_path / "corrida", abrir, reloj) == 0
    textos = abrir.textos()
    assert len(textos) == len(RUTAS)
    for ruta in RUTAS:  # la corrida los envía en orden de clave, no en el de RUTAS
        renglones = ruta.read_text(encoding="utf-8").splitlines()
        assert sum(all(r in texto for r in renglones) for texto in textos) == 1


@pytest.mark.parametrize("donde", ["temporal", "otra_fixture", "evaluacion"])
def test_un_caso_fuera_del_banco_de_desarrollo_no_se_envia(tmp_path: Path, donde: str):
    if donde == "temporal":
        ruta = tmp_path / "COT-001.txt"
        ruta.write_bytes((BANCO / "COT-001.txt").read_bytes())
    elif donde == "otra_fixture":  # un caso construido, pero no del banco de cotizaciones
        ruta = RAIZ / "tests" / "fixtures" / "medicion_ia" / "grabacion.schema.json"
    else:  # un banco marcado como el de evaluación
        banco = tmp_path / "evaluacion"
        banco.mkdir()
        (banco / "indice.json").write_text(json.dumps({"banco": "evaluacion"}), encoding="utf-8")
        ruta = banco / "COT-001.txt"
        ruta.write_bytes((BANCO / "COT-001.txt").read_bytes())
    with pytest.raises((CasoNoPermitido, CasoInvalido)):
        peticiones_del_peldano([ruta])


def test_correr_con_un_caso_que_no_es_caso_construido_no_envia_nada(tmp_path: Path, capsys):
    ajeno = tmp_path / "COT-001.txt"
    ajeno.write_bytes((BANCO / "COT-001.txt").read_bytes())
    reloj = Reloj()
    abrir = Abrir(reloj)
    codigo = peldano_1.correr(
        tmp_path / "corrida", clave=CLAVE, rutas=[ajeno], abrir=abrir, reloj=reloj,
        esperar=reloj.esperar,
    )  # fmt: skip
    assert codigo != 0
    assert abrir.pedidos == []
    _sin_la_clave(capsys.readouterr().out)


def test_las_peticiones_son_de_casos_construidos_con_el_cuerpo_de_gemini():
    lote = peticiones_del_peldano(RUTAS)
    assert len(lote.peticiones) == len(RUTAS)
    assert lote.negadas == ()
    assert all(type(p).__name__ == "PeticionDeCaso" for p in lote.peticiones)
    assert {p.cuerpo["modelo"] for p in lote.peticiones} == {"gemini-helium"}


# --- el ritmo y el máximo -------------------------------------------------------------------------


def test_como_mucho_tres_envios_aunque_fallen(tmp_path: Path, capsys):
    reloj = Reloj()
    plan = {n: _http(503, {"error": {"status": "UNAVAILABLE"}}) for n in range(1, 10)}
    abrir = Abrir(reloj, plan)
    assert _correr(tmp_path / "corrida", abrir, reloj) != 0
    assert len(abrir.pedidos) == MAXIMO_DE_ENVIOS == 3
    assert "en pausa" in capsys.readouterr().out.lower()


def test_entre_un_envio_y_otro_pasan_13_segundos_o_mas(tmp_path: Path):
    reloj = Reloj()
    abrir = Abrir(reloj)
    assert _correr(tmp_path / "corrida", abrir, reloj) == 0
    assert SEGUNDOS_ENTRE_ENVIOS >= 13
    pausas = [b - a for a, b in zip(abrir.instantes, abrir.instantes[1:], strict=False)]
    assert len(pausas) == len(RUTAS) - 1
    assert all(p >= SEGUNDOS_ENTRE_ENVIOS for p in pausas)


def test_el_contrato_espera_hasta_300_segundos_cada_respuesta(tmp_path: Path):
    """Peldaño 1c (2026-12-23): Helium tardó 60 s en una lectura y más de 90 en otras dos, que el
    transporte cortó a los 90 s del tope de RNF-32 (y Google las cuenta igual en el cupo del día).
    El peldaño 1 prueba el contrato, no ese tope: espera hasta 300 s para que la respuesta llegue
    y B pueda salir. El plazo de la corrida oficial no cambia aquí."""
    reloj = Reloj()
    abrir = Abrir(reloj)
    plazos: list[float] = []

    def con_plazo(pedido: Any, *, timeout: float) -> io.BytesIO:
        plazos.append(timeout)
        return abrir(pedido, timeout=timeout)

    assert _correr(tmp_path / "corrida", con_plazo, reloj) == 0
    assert plazos == [300] * len(RUTAS)


# --- el 429 y la reanudación ----------------------------------------------------------------------


def test_un_429_del_limite_diario_deja_la_corrida_en_pausa_hasta_manana(tmp_path: Path, capsys):
    reloj = Reloj()
    abrir = Abrir(reloj, {2: _http(429, _cuota(por_dia=True))})
    assert _correr(tmp_path / "corrida", abrir, reloj) != 0
    assert len(abrir.pedidos) == 2  # tras el 429 no se envía nada más
    salida = capsys.readouterr().out.lower()
    assert "en pausa" in salida
    assert "mañana" in salida


def test_un_429_por_minuto_dice_que_se_reintente_en_unos_minutos(tmp_path: Path, capsys):
    reloj = Reloj()
    abrir = Abrir(reloj, {1: _http(429, _cuota(por_dia=False))})
    assert _correr(tmp_path / "corrida", abrir, reloj) != 0
    assert len(abrir.pedidos) == 1
    salida = capsys.readouterr().out.lower()
    assert "en pausa" in salida
    assert "minuto" in salida


def test_reanudar_no_reenvia_lo_ya_grabado(tmp_path: Path):
    reloj = Reloj()
    carpeta = tmp_path / "corrida"
    primera = Abrir(reloj, {2: _http(429, _cuota(por_dia=False))})
    assert _correr(carpeta, primera, reloj) != 0
    reloj.esperar(120)
    segunda = Abrir(reloj)
    assert _correr(carpeta, segunda, reloj) == 0
    assert primera.textos()[0] not in segunda.textos()  # la ya grabada no se reenvía
    assert len(segunda.pedidos) == len(RUTAS) - 1
    tercera = Abrir(reloj)
    assert _correr(carpeta, tercera, reloj) == 0
    assert tercera.pedidos == []  # todo grabado: nada sale


# --- el informe -----------------------------------------------------------------------------------


def test_el_informe_dice_por_caso_si_respondio_el_motivo_el_esquema_y_el_uso(
    tmp_path: Path, capsys
):
    reloj = Reloj()
    mala = {"transcripcion": None, "lineas": [{"insumo": "sin el resto"}], "ilegibles": []}
    abrir = Abrir(reloj, {3: _respuesta(mala)})
    carpeta = tmp_path / "corrida"
    assert _correr(carpeta, abrir, reloj) == 0
    informe = (carpeta / "informe.md").read_text(encoding="utf-8")
    for ruta in RUTAS:
        assert ruta.stem in informe
    assert "STOP" in informe
    assert informe.count("Esquema estricto de A: pasa") == 2
    assert informe.count("Esquema estricto de A: no pasa") == 1
    for campo in ("promptTokenCount", "candidatesTokenCount", "thoughtsTokenCount"):
        assert campo in informe
    assert "1.500" in informe  # punto de miles
    pantalla = capsys.readouterr().out
    assert "informe.md" in pantalla
    for ruta in RUTAS:
        assert ruta.stem in pantalla


def test_el_informe_muestra_el_parametro_que_google_rechazo_y_su_mensaje(tmp_path: Path, capsys):
    rechazo = {
        "error": {
            "code": 400,
            "status": "INVALID_ARGUMENT",
            "message": (
                'Invalid JSON payload received. Unknown name "thinkingLevel" at '
                "'generation_config.thinking_config': Cannot find field."
            ),
        }
    }
    reloj = Reloj()
    abrir = Abrir(reloj, {1: _http(400, rechazo)})
    carpeta = tmp_path / "corrida"
    assert _correr(carpeta, abrir, reloj) != 0
    assert len(abrir.pedidos) == 1  # un 400 no se arregla reenviando
    informe = (carpeta / "informe.md").read_text(encoding="utf-8")
    assert 'Unknown name "thinkingLevel"' in informe
    assert "INVALID_ARGUMENT" in informe
    assert "thinkingLevel" in capsys.readouterr().out


# --- la clave no sale -----------------------------------------------------------------------------


def test_la_clave_no_sale_aunque_google_la_repita_en_su_error(tmp_path: Path, capsys):
    eco = {
        "error": {
            "code": 400,
            "status": "INVALID_ARGUMENT",
            "message": f"API key not valid: {CLAVE}. x-goog-api-key: {CLAVE}",
        }
    }
    reloj = Reloj()
    carpeta = tmp_path / "corrida"
    assert _correr(carpeta, Abrir(reloj, {1: _http(400, eco)}), reloj) != 0
    salida = capsys.readouterr()
    _sin_la_clave(salida.out + salida.err)
    _sin_la_clave(_archivos(carpeta))
    assert "API key not valid" in (carpeta / "informe.md").read_text(encoding="utf-8")


def test_la_clave_no_sale_en_la_traza_de_una_falla_inesperada(tmp_path: Path, capsys):
    reloj = Reloj()
    abrir = Abrir(reloj, {1: RuntimeError(f"algo raro con {CLAVE}")})
    carpeta = tmp_path / "corrida"
    assert _correr(carpeta, abrir, reloj) != 0
    salida = capsys.readouterr()
    assert "RuntimeError" in salida.out + salida.err  # la falla se ve, la clave no
    _sin_la_clave(salida.out + salida.err)
    _sin_la_clave(_archivos(carpeta))


def test_la_clave_no_sale_en_una_corrida_completa(tmp_path: Path, capsys):
    reloj = Reloj()
    abrir = Abrir(reloj)
    carpeta = tmp_path / "corrida"
    assert _correr(carpeta, abrir, reloj) == 0
    salida = capsys.readouterr()
    _sin_la_clave(salida.out + salida.err)
    _sin_la_clave(_archivos(carpeta))
    assert all(CLAVE not in p.full_url for p in abrir.pedidos)  # solo en la cabecera


# --- revisión de seguridad del peldaño 1 (2026-12-17) ---------------------------------------------

#: Una clave ficticia con el formato nuevo de Google; la cola «QZXW» delata una fuga.
CLAVE_AQ = "AQ.Ab8RN6FICTICIAzzzzzzzzzzzzQZXW"


def test_p2_una_clave_aq_pegada_a_una_palabra_no_sale_en_la_traza(tmp_path: Path, capsys):
    """Ataque S6 del revisor: «claveAQ.…» en el mensaje de una falla inesperada."""
    almacen = Almacen()
    almacen.set_password("silice-ia", "tesis-gemini-gratis", CLAVE_AQ)
    reloj = Reloj()
    abrir = Abrir(reloj, {1: RuntimeError(f"clave{CLAVE_AQ} y bytes {CLAVE.encode()!r}")})
    carpeta = tmp_path / "corrida"
    assert _correr(carpeta, abrir, reloj, almacen=almacen) != 0
    salida = capsys.readouterr()
    assert CLAVE_AQ not in salida.out + salida.err
    _sin_la_clave(salida.out + salida.err)
    _sin_la_clave(_archivos(carpeta))


def test_p2_google_repite_la_clave_en_varios_campos_y_no_sale(tmp_path: Path, capsys):
    """Ataque S4 del revisor: la clave en el mensaje, en la cabecera, pegada a una palabra y en
    una cuota; ninguna sale, y la cabecera no queda con «tapada] tapada]»."""
    cuerpo = {
        "error": {
            "code": 400,
            "status": "INVALID_ARGUMENT",
            "message": (
                f"Invalid value {CLAVE} / x-goog-api-key: {CLAVE} / {CLAVE_AQ} / "
                "keyAQ.Ab8RN6FICTICIAyyyyyyyyyyyyQZXW"
            ),
            "details": [
                {"violations": [{"quotaId": f"q-{CLAVE}"}]},
                {"retryDelay": "5s"},
                {"fieldViolations": [{"description": CLAVE}]},
            ],
        }
    }
    reloj = Reloj()
    carpeta = tmp_path / "corrida"
    assert _correr(carpeta, Abrir(reloj, {1: _http(400, cuerpo)}), reloj) != 0
    salida = capsys.readouterr()
    _sin_la_clave(salida.out + salida.err)
    _sin_la_clave(_archivos(carpeta))
    assert "tapada] tapada]" not in _archivos(carpeta)


def test_p1_una_carpeta_existente_ajena_no_se_toma_como_reanudacion(tmp_path: Path, capsys):
    """Ataque S1 del revisor: una carpeta con archivos de otra cosa se tomaba como una corrida que
    se reanuda y su informe.md se pisaba."""
    ajena = tmp_path / "ajena"
    ajena.mkdir()
    (ajena / "informe.md").write_text("MI INFORME DE OTRA COSA, NO BORRAR", encoding="utf-8")
    (ajena / "notas.txt").write_text("x", encoding="utf-8")
    reloj = Reloj()
    abrir = Abrir(reloj)
    assert _correr(ajena, abrir, reloj) != 0
    assert abrir.pedidos == []
    assert "NO BORRAR" in (ajena / "informe.md").read_text(encoding="utf-8")
    assert sorted(p.name for p in ajena.iterdir()) == ["informe.md", "notas.txt"]
    assert "otra carpeta" in capsys.readouterr().out.lower()


def test_p1_una_carpeta_existente_y_vacia_se_usa_y_queda_marcada(tmp_path: Path):
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    reloj = Reloj()
    assert _correr(vacia, Abrir(reloj), reloj) == 0
    assert (vacia / peldano_1.MARCA).is_file()


def test_p1_la_carpeta_nueva_queda_marcada_y_se_reanuda_por_su_marca(tmp_path: Path):
    carpeta = tmp_path / "nueva"
    reloj = Reloj()
    assert _correr(carpeta, Abrir(reloj, {2: _http(429, _cuota(por_dia=False))}), reloj) != 0
    assert peldano_1.MARCA == "peldano-1.marca"
    assert (carpeta / peldano_1.MARCA).is_file()
    reloj.esperar(120)
    assert _correr(carpeta, Abrir(reloj), reloj) == 0  # con la marca: se reanuda


def test_p3_un_ctrl_c_en_la_espera_no_deja_un_envio_fantasma(tmp_path: Path, capsys):
    """Ataque 2 del revisor: Ctrl+C durante la espera de 13 s. Antes quedaba un `enviando` de una
    petición que nunca salió y, al reanudar, el aviso falso de que «quedó en vuelo»."""

    class Corte(Reloj):
        def esperar(self, segundos: float) -> None:
            if 0 < segundos <= SEGUNDOS_ENTRE_ENVIOS:
                raise KeyboardInterrupt
            super().esperar(segundos)

    reloj = Corte()
    abrir = Abrir(reloj)
    carpeta = tmp_path / "corrida"
    with pytest.raises(KeyboardInterrupt):
        _correr(carpeta, abrir, reloj)
    eventos = [
        json.loads(x)["evento"]
        for x in (carpeta / "uno_por_uno.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert eventos.count("enviando") == len(abrir.pedidos) == 1
    assert not (carpeta / "corrida.lock").exists()
    capsys.readouterr()
    otro = Reloj(reloj.ahora + 600)
    segunda = Abrir(otro)
    assert _correr(carpeta, segunda, otro) == 0
    assert len(segunda.pedidos) == len(RUTAS) - 1
    assert "vuelo" not in capsys.readouterr().out


def test_p4_otra_corrida_abierta_no_escribe_el_informe_y_dice_que_hacer(tmp_path: Path, capsys):
    carpeta = tmp_path / "corrida"
    reloj = Reloj()
    assert _correr(carpeta, Abrir(reloj, {1: _http(429, _cuota(por_dia=False))}), reloj) != 0
    (carpeta / "informe.md").unlink()
    (carpeta / "corrida.lock").write_text('{"pid": 1}', encoding="utf-8")
    capsys.readouterr()
    abrir = Abrir(reloj)
    assert _correr(carpeta, abrir, reloj) != 0
    assert abrir.pedidos == []
    assert not (carpeta / "informe.md").exists()
    assert (carpeta / "corrida.lock").exists()  # el cerrojo ajeno no se quita solo
    salida = capsys.readouterr().out
    assert "corrida.lock" in salida
    assert "Cierre las otras ventanas de PowerShell" in salida
    assert "Cierre las otras ventanas de PowerShell" in GUIA.read_text(encoding="utf-8")


def test_p5_los_tres_casos_van_fijados_por_su_huella():
    from asistente.cotizaciones.huella import huella_de_caso

    assert set(peldano_1.HUELLAS) == {r.name for r in RUTAS}
    for ruta in RUTAS:
        assert peldano_1.HUELLAS[ruta.name] == huella_de_caso(ruta.read_bytes(), ruta.suffix)


def test_p5_un_caso_con_otra_huella_no_se_envia(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setitem(peldano_1.HUELLAS, "COT-002.txt", "0" * 64)
    with pytest.raises(CasoNoPermitido, match="huella"):
        peticiones_del_peldano(RUTAS)


def test_p6_el_peldano_no_importa_nombres_privados_de_otros_modulos():
    import ast

    arbol = ast.parse((RAIZ / "scripts" / "medicion_ia" / "peldano_1.py").read_text("utf-8"))
    privados = [
        f"{nodo.module}.{alias.name}"
        for nodo in ast.walk(arbol)
        if isinstance(nodo, ast.ImportFrom)
        for alias in nodo.names
        if alias.name.startswith("_") and alias.name != "annotations"
    ]
    assert privados == []


class _Keyring:
    """Un módulo `keyring` de mentira con el almacén `backend`."""

    def __init__(self, backend: object) -> None:
        self._backend = backend
        self.datos = Almacen()

    def get_keyring(self) -> object:
        return self._backend

    def get_password(self, servicio: str, usuario: str) -> str | None:
        return self.datos.get_password(servicio, usuario)

    def set_password(self, servicio: str, usuario: str, clave: str) -> None:
        self.datos.set_password(servicio, usuario, clave)

    def delete_password(self, servicio: str, usuario: str) -> None:
        self.datos.delete_password(servicio, usuario)


class WinVaultKeyring:
    pass


class PlaintextKeyring:
    pass


def test_p7a_sin_keyring_dice_que_se_instale_con_uv_sync(monkeypatch, capsys):
    def sin_keyring() -> object:
        raise ModuleNotFoundError("No module named 'keyring'", name="keyring")

    monkeypatch.setattr(peldano_1, "almacen_del_sistema", sin_keyring)
    assert main(["guardar-clave"], leer_clave=lambda _: CLAVE) == 2
    salida = capsys.readouterr()
    assert "uv sync --all-extras" in salida.out
    assert "--extra ia" not in salida.out  # quitaría lo demás, como el lector de PDF
    assert "Traceback" not in salida.out + salida.err
    assert "uv sync --all-extras" in GUIA.read_text(encoding="utf-8")


def test_p7b_en_windows_solo_se_guarda_en_el_administrador_de_credenciales(monkeypatch, capsys):
    llano = _Keyring(PlaintextKeyring())
    monkeypatch.setattr(peldano_1, "almacen_del_sistema", lambda: llano)
    monkeypatch.setattr(peldano_1.sys, "platform", "win32")
    assert main(["guardar-clave"], leer_clave=lambda _: CLAVE) == 2
    assert llano.datos.datos == {}
    salida = capsys.readouterr().out
    assert "PlaintextKeyring" in salida
    _sin_la_clave(salida)

    boveda = _Keyring(WinVaultKeyring())
    monkeypatch.setattr(peldano_1, "almacen_del_sistema", lambda: boveda)
    assert main(["guardar-clave"], leer_clave=lambda _: CLAVE) == 0
    assert boveda.datos.datos == {("silice-ia", "tesis-gemini-gratis"): CLAVE}


def test_p7b_fuera_de_windows_no_se_exige_ese_almacen():
    llano = _Keyring(PlaintextKeyring())
    assert peldano_1.almacen_del_equipo("linux", traer=lambda: llano) is llano
    with pytest.raises(peldano_1.AlmacenNoSeguro):
        peldano_1.almacen_del_equipo("win32", traer=lambda: llano)


def test_p7c_la_guia_dice_los_dos_formatos_y_que_hacer_si_se_pego_fuera():
    guia = GUIA.read_text(encoding="utf-8")
    assert "AIza" in guia
    assert "AQ." in guia
    assert "historial" in guia.lower()
    assert "portapapeles" in guia.lower()


def test_p8_el_error_http_original_se_cierra(tmp_path: Path):
    cuerpo = io.BytesIO(json.dumps({"error": {"status": "INVALID_ARGUMENT"}}).encode())
    error = urllib.error.HTTPError("https://x.invalido/", 400, "error", None, cuerpo)  # type: ignore[arg-type]
    reloj = Reloj()
    assert _correr(tmp_path / "corrida", Abrir(reloj, {1: error}), reloj) != 0
    assert cuerpo.closed
