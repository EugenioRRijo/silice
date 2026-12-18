"""La orden del peldaño 3, la corrida oficial con Gemini en la capa gratuita (diseño del peldaño 3,
archivo c; pruebas 1 y 3 a 14): `scripts/medicion_ia/peldano_3.py`.

Lo corre Eugenio cada día, del 9 al 23 de enero, con su clave de la capa gratuita. Estas pruebas no
abren la red ni usan una clave real: el `abrir` de `TransporteHTTP` es falso (contesta como Gemini
a la lectura de cotizaciones y a la revisión de sentido), el almacén de claves es un diccionario,
el reloj es de mentira (la espera lo adelanta) y el estado de git se inyecta. Los bancos son de
mentira (`tests/fixtures/tanda_de_evaluacion.py`), en `tmp_path`.
"""

from __future__ import annotations

import io
import json
import urllib.error
from collections.abc import Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pytest

from asistente.proveedores.base import Uso
from asistente.proveedores.gemini import MODELO
from scripts.medicion_ia import capa_gratuita, peldano_1, peldano_3
from scripts.medicion_ia.banco_sentido import cargar_banco, generar_banco
from scripts.medicion_ia.grabaciones import GRATIS, Grabacion, anexar_grabacion
from scripts.medicion_ia.tanda import TANDA, EstadoDeGit
from tests.fixtures.tanda_de_evaluacion import (
    banco_a_de_evaluacion,
    banco_b_de_evaluacion,
    escribir_huellas,
)

RAIZ = Path(__file__).resolve().parents[2]
GIT = EstadoDeGit("c" * 40, ())
DIA = 24 * 60 * 60.0
#: Ficticia, con la forma de una clave de Google. La cola «QZXW» no aparece en ningún otro texto.
CLAVE = "AIzaFICTICIA-de-prueba_0123456789abcdeQZXW"
#: El 9 de enero de 2027 a mediodía (hora del equipo): el primer día de la corrida.
INICIO = datetime(2027, 1, 9, 12, 0).timestamp()
LECTURA = {
    "transcripcion": None,
    "lineas": [],
    "ilegibles": [],
}


class Reloj:
    def __init__(self, inicio: float = INICIO) -> None:
        self.ahora = inicio

    def __call__(self) -> float:
        return self.ahora

    def esperar(self, segundos: float) -> None:
        self.ahora += max(segundos, 0.0)


def _respuesta_a() -> dict[str, Any]:
    return {
        "candidates": [
            {
                "content": {"role": "model", "parts": [{"text": json.dumps(LECTURA)}]},
                "finishReason": "STOP",
            }
        ],
        "usageMetadata": {"promptTokenCount": 1500, "candidatesTokenCount": 120},
        "modelVersion": MODELO,
    }


def _respuesta_b(*llamadas: tuple[str, Mapping[str, Any]]) -> dict[str, Any]:
    partes: list[dict[str, Any]] = [
        {"functionCall": {"name": n, "args": dict(a), "id": f"c-{i}"}}
        for i, (n, a) in enumerate(llamadas, start=1)
    ]
    partes[0]["thoughtSignature"] = "ZmlybWE="
    return {
        "candidates": [{"content": {"role": "model", "parts": partes}, "finishReason": "STOP"}],
        "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 200},
        "modelVersion": MODELO,
    }


def _http(codigo: int, cuerpo: Mapping[str, Any] | None = None) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        "https://x.invalido/", codigo, "error", None,  # type: ignore[arg-type]
        io.BytesIO(json.dumps(cuerpo or {"error": {"code": codigo}}).encode()),
    )  # fmt: skip


class Google:
    """El `abrir` de `TransporteHTTP`, falso. A la lectura (A) contesta una lectura vacía; a la
    revisión (B), con `turno_2`, un aviso con una celda inventada en el turno 1 (el revisor pide
    el turno 2) y `terminar_revision` en el turno 2; sin él, `terminar_revision` de una vez.
    `plan` dice qué pasa en la llamada n (desde 1). Cada llamada tarda `tarda` segundos."""

    def __init__(
        self, reloj: Reloj, plan: Mapping[int, Any] | None = None, *, fila: int = 0,
        turno_2: bool = False, tarda: float = 2.5,
    ) -> None:  # fmt: skip
        self.reloj = reloj
        self.plan = dict(plan or {})
        self.fila = fila
        self.turno_2 = turno_2
        self.tarda = tarda
        self.pedidos: list[tuple[str, int]] = []  # (capacidad, turno)

    def __call__(self, pedido: Any, *, timeout: float) -> io.BytesIO:
        cuerpo = json.loads(pedido.data)
        capacidad = "B" if "tools" in cuerpo else "A"
        turno = 1 + sum(1 for c in cuerpo["contents"] if c.get("role") == "model")
        self.pedidos.append((capacidad, turno))
        self.reloj.ahora += self.tarda
        resultado = self.plan.get(len(self.pedidos))
        if isinstance(resultado, BaseException):
            raise resultado
        return io.BytesIO(json.dumps(resultado or self._contesta(capacidad, turno)).encode())

    def _contesta(self, capacidad: str, turno: int) -> dict[str, Any]:
        if capacidad == "A":
            return _respuesta_a()
        terminar = ("terminar_revision", {})
        if self.turno_2 and turno == 1:
            inventado = {"fila": self.fila, "tipo": "unidad_incorrecta",
                         "evidencia": "otra unidad", "celdas": ["PRESUPUESTO!Z999"]}  # fmt: skip
            return _respuesta_b(("avisar_sentido", inventado))
        return _respuesta_b(terminar)

    def de(self, capacidad: str) -> list[tuple[str, int]]:
        return [p for p in self.pedidos if p[0] == capacidad]


class Almacen:
    def __init__(self) -> None:
        self.datos: dict[tuple[str, str], str] = {("silice-ia", GRATIS): CLAVE}

    def get_password(self, servicio: str, usuario: str) -> str | None:
        return self.datos.get((servicio, usuario))

    def set_password(self, servicio: str, usuario: str, clave: str) -> None:
        self.datos[(servicio, usuario)] = clave

    def delete_password(self, servicio: str, usuario: str) -> None:
        self.datos.pop((servicio, usuario), None)


@pytest.fixture(scope="module")
def generado(tmp_path_factory: pytest.TempPathFactory) -> Path:
    carpeta = tmp_path_factory.mktemp("banco_b_peldano_3") / "banco"
    generar_banco(carpeta, libros=1, por_tipo=1)
    return carpeta


def _bancos(tmp_path: Path, generado: Path, cotizaciones: int) -> tuple[Path, Path]:
    a = banco_a_de_evaluacion(tmp_path / "nicolaz" / "cotizaciones", cotizaciones=cotizaciones)
    b = banco_b_de_evaluacion(generado, tmp_path / "nicolaz" / "sentido")
    return a, b


def _sellar(tmp_path: Path, generado: Path, *, cotizaciones: int = 1, **extra) -> Path:
    a, b = _bancos(tmp_path, generado, cotizaciones)
    carpeta = tmp_path / "corrida"
    codigo = peldano_3.main(
        [
            "sellar", "--carpeta", str(carpeta), "--banco-a", str(a), "--banco-b", str(b),
            "--huellas-a", str(escribir_huellas(a, tmp_path / "huellas-a.txt")),
            "--huellas-b", str(escribir_huellas(b, tmp_path / "huellas-b.txt")),
        ],
        git=lambda: GIT, entorno={}, **extra,
    )  # fmt: skip
    assert codigo == 0
    return carpeta


def _orden(orden: str, carpeta: Path, reloj: Reloj, google: Google | None = None, **extra) -> int:
    return peldano_3.main(
        [orden, "--carpeta", str(carpeta)],
        almacen=extra.pop("almacen", Almacen()),
        abrir=google or Google(reloj),
        reloj=reloj,
        esperar=reloj.esperar,
        git=extra.pop("git", lambda: GIT),
        entorno=extra.pop("entorno", {}),
    )


def _fila(generado: Path) -> int:
    return cargar_banco(generado).libros["LIB-01"][0].fila


def _archivos(carpeta: Path) -> str:
    return "".join(
        a.read_bytes().decode("utf-8", errors="replace") for a in carpeta.rglob("*") if a.is_file()
    )


def _sin_la_clave(texto: str) -> None:
    assert CLAVE not in texto
    assert "QZXW" not in texto


# --- prueba 1: las mismas piezas que el peldaño 1 ------------------------------------------------


@pytest.mark.parametrize(
    "nombre", ["guardar_clave", "borrar_clave", "carpeta_de_la_corrida", "otra_corrida_abierta"]
)
def test_los_peldanos_1_y_3_usan_la_misma_funcion(nombre: str):
    assert getattr(peldano_3, nombre) is getattr(capa_gratuita, nombre)
    if hasattr(peldano_1, nombre) and nombre != "carpeta_de_la_corrida":
        assert getattr(peldano_3, nombre) is getattr(peldano_1, nombre)


def test_guardar_y_borrar_la_clave_usan_el_identificador_gratis(capsys):
    almacen = Almacen()
    almacen.datos.clear()
    assert peldano_3.main(["guardar-clave"], leer_clave=lambda _: CLAVE, almacen=almacen) == 0
    assert almacen.datos == {("silice-ia", GRATIS): CLAVE}
    assert peldano_3.main(["borrar-clave"], almacen=almacen) == 0
    assert almacen.datos == {}
    _sin_la_clave(capsys.readouterr().out)


# --- sellar ---------------------------------------------------------------------------------------


def test_sellar_imprime_los_dos_sellos_y_el_commit(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    tanda = json.loads((carpeta / TANDA).read_text(encoding="utf-8"))
    salida = capsys.readouterr().out
    assert tanda["manifiesto_a"]["sha256"] in salida
    assert tanda["manifiesto_b"]["sha256"] in salida
    assert GIT.commit in salida
    assert (carpeta / peldano_3.MARCA).is_file()


def test_un_segundo_sellar_sale_con_2_y_no_toca_la_tanda(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    antes = (carpeta / TANDA).read_bytes()
    a, b = tmp_path / "nicolaz" / "cotizaciones", tmp_path / "nicolaz" / "sentido"
    codigo = peldano_3.main(
        ["sellar", "--carpeta", str(carpeta), "--banco-a", str(a), "--banco-b", str(b),
         "--huellas-a", str(tmp_path / "huellas-a.txt"),
         "--huellas-b", str(tmp_path / "huellas-b.txt")],
        git=lambda: EstadoDeGit("d" * 40, ()), entorno={},
    )  # fmt: skip
    assert codigo == 2
    assert "ya está sellada" in capsys.readouterr().out
    assert (carpeta / TANDA).read_bytes() == antes


# --- prueba 12: la carpeta ------------------------------------------------------------------------


def _sellar_en(carpeta: Path, tmp_path: Path, generado: Path, entorno: Mapping[str, str]) -> int:
    a, b = _bancos(tmp_path, generado, 1)
    return peldano_3.main(
        ["sellar", "--carpeta", str(carpeta), "--banco-a", str(a), "--banco-b", str(b),
         "--huellas-a", str(escribir_huellas(a, tmp_path / "huellas-a.txt")),
         "--huellas-b", str(escribir_huellas(b, tmp_path / "huellas-b.txt"))],
        git=lambda: GIT, entorno=entorno,
    )  # fmt: skip


def test_la_carpeta_dentro_del_repositorio_se_niega(tmp_path: Path, generado: Path, capsys):
    carpeta = RAIZ / "corrida-del-peldano-3-de-prueba"
    assert _sellar_en(carpeta, tmp_path, generado, {}) == 2
    assert not carpeta.exists()
    assert "fuera" in capsys.readouterr().out


def test_la_carpeta_dentro_de_onedrive_se_niega(tmp_path: Path, generado: Path, capsys):
    nube = tmp_path / "OneDrive"
    assert _sellar_en(nube / "corrida", tmp_path, generado, {"OneDrive": str(nube)}) == 2
    assert not (nube / "corrida").exists()
    assert "OneDrive" in capsys.readouterr().out


@pytest.mark.parametrize("ajeno", ["otra-cosa.txt", "peldano-1.marca"])
def test_una_carpeta_ajena_o_del_peldano_1_se_niega(
    tmp_path: Path, generado: Path, ajeno: str, capsys
):
    carpeta = tmp_path / "corrida"
    carpeta.mkdir()
    (carpeta / ajeno).write_text("de otra cosa\n", encoding="utf-8")
    assert _sellar_en(carpeta, tmp_path, generado, {}) == 2
    assert not (carpeta / TANDA).exists()
    assert "no son de esta prueba" in capsys.readouterr().out


def test_correr_sin_tanda_sellada_no_envia_y_dice_que_se_selle(tmp_path: Path, capsys):
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", tmp_path / "vacia", reloj, google) == 2
    assert google.pedidos == []
    assert "sellar" in capsys.readouterr().out


# --- prueba 3: algo cambió desde el sello ---------------------------------------------------------


def test_correr_con_un_libro_cambiado_sale_con_2_sin_llamar_a_google(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    libro = tmp_path / "nicolaz" / "sentido" / "LIB-01.xlsx"
    libro.write_bytes(libro.read_bytes() + b"\0")
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 2
    assert google.pedidos == []
    assert "LIB-01.xlsx" in capsys.readouterr().out


def test_correr_con_otro_commit_sale_con_2_sin_llamar_a_google(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj)
    codigo = _orden("correr", carpeta, reloj, google, git=lambda: EstadoDeGit("e" * 40, ()))
    assert codigo == 2
    assert google.pedidos == []
    assert "commit" in capsys.readouterr().out


# --- prueba 4: una clave ajena --------------------------------------------------------------------


def test_con_una_grabacion_ajena_correr_se_niega(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    ajena = Grabacion("f" * 64, 1, Uso(), MODELO, GRATIS, respuesta_cruda={"ok": True})
    anexar_grabacion(carpeta / "grabaciones.jsonl", ajena)
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 2
    assert google.pedidos == []
    assert "ffffffffffff" in capsys.readouterr().out


# --- pruebas 5, 6 y 7: el cupo diario, A antes que B, el turno 2 después del 1 --------------------


def test_dia_1_salen_20_y_queda_en_pausa_dia_2_termina_a_y_empieza_b(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado, cotizaciones=9)  # 27 peticiones de A
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 1
    assert len(google.pedidos) == 20 and google.de("B") == []
    salida = capsys.readouterr().out
    assert "EN PAUSA" in salida
    assert datetime.fromtimestamp(INICIO + DIA).strftime("%d/%m/%Y") in salida  # la hora

    reloj.ahora = INICIO + DIA + 3600  # día 2
    assert _orden("correr", carpeta, reloj, google) == 0
    del_dia_2 = google.pedidos[20:]
    assert [c for c, _ in del_dia_2] == ["A"] * 7 + ["B"] * 3  # B empieza el mismo día
    assert "completa" in capsys.readouterr().out
    assert (carpeta / peldano_3.PROGRESO).is_file()


def test_correr_dos_veces_el_mismo_dia_no_envia_nada_nuevo(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado, cotizaciones=9)
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora += 3600
    assert _orden("correr", carpeta, reloj, google) == 1
    assert len(google.pedidos) == 20


def test_completa_no_vuelve_a_enviar(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 0
    enviados = len(google.pedidos)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert len(google.pedidos) == enviados


def test_b_nunca_antes_que_a_y_el_turno_2_despues_del_turno_1(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)  # 3 de A y 3 libros-repetición de B
    reloj = Reloj()
    google = Google(reloj, fila=_fila(generado), turno_2=True)
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos == [("A", 1)] * 3 + [("B", 1)] * 3 + [("B", 2)] * 3


# --- prueba 8: 429, 503 y como máximo una falla por día -------------------------------------------


def test_un_429_deja_la_corrida_en_pausa(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    cuota = {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "quota"}}
    google = Google(reloj, {2: _http(429, cuota)})
    assert _orden("correr", carpeta, reloj, google) == 1
    salida = capsys.readouterr().out
    assert "EN PAUSA" in salida and "Google pidió esperar" in salida


def test_un_503_se_repite_al_dia_siguiente_y_no_el_mismo_dia(tmp_path: Path, generado: Path):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {2: _http(503)})
    assert _orden("correr", carpeta, reloj, google) == 1
    assert google.pedidos == [("A", 1)] * 3  # la que falló no se repite hoy, y B no empieza
    reloj.ahora += 3600
    assert _orden("correr", carpeta, reloj, google) == 1
    assert len(google.pedidos) == 3  # como máximo una falla por día
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 0
    assert google.pedidos[3:] == [("A", 1)] + [("B", 1)] * 3


def test_dos_dias_con_503_detienen_la_corrida(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {2: _http(503), 4: _http(503)})
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 1
    assert "se detuvo" in capsys.readouterr().out


# --- prueba 9: una petición más grande que el cupo por minuto -------------------------------------


def test_una_cota_mayor_que_el_tope_por_minuto_la_nombra_estado_y_correr_no_envia(
    tmp_path: Path, generado: Path, monkeypatch: pytest.MonkeyPatch, capsys
):
    carpeta = _sellar(tmp_path, generado)
    monkeypatch.setattr(peldano_3, "FICHAS_POR_MINUTO", 100)
    reloj = Reloj()
    assert _orden("estado", carpeta, reloj) == 2
    assert "pasa" in capsys.readouterr().out
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 2
    assert google.pedidos == []
    diario = carpeta / "diario.jsonl"
    assert not diario.exists() or "por_crear" not in diario.read_text(encoding="utf-8")
    assert "COT-001" in capsys.readouterr().out


# --- prueba 10: el estado ------------------------------------------------------------------------


def test_estado_da_conteos_y_dias_sin_el_contenido_de_los_casos(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado, cotizaciones=2)
    capsys.readouterr()
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("estado", carpeta, reloj, google) == 0
    assert google.pedidos == []
    salida = capsys.readouterr().out
    faltan = (date(2027, 1, 23) - datetime.fromtimestamp(INICIO).date()).days
    assert f"Faltan {faltan} días" in salida
    assert "6 peticiones" in salida  # 2 cotizaciones × 3
    texto = (tmp_path / "nicolaz" / "cotizaciones" / "COT-001.txt").read_text(encoding="utf-8")
    for renglon in (r for r in texto.splitlines() if len(r.strip()) > 12):
        assert renglon not in salida
    assert "250.000" in salida


# --- prueba 11: medir ----------------------------------------------------------------------------


def test_medir_se_niega_con_la_tanda_incompleta(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    assert _orden("medir", carpeta, Reloj()) == 2
    assert "no está completa" in capsys.readouterr().out
    assert not (carpeta / "salida").exists()


def test_medir_escribe_los_json_fuera_del_repositorio_y_lista_lo_repetido(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {2: _http(503)})
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 0
    capsys.readouterr()
    assert _orden("medir", carpeta, reloj) == 0
    (salida,) = (carpeta / "salida").iterdir()
    assert {p.name for p in salida.iterdir()} == {
        "medicion_cotizaciones_ia.json",
        "medicion_cotizaciones_reglas.json",
        "medicion_sentido_ia.json",
        "medicion_sentido_palabras_clave.json",
        "informe.md",
    }
    informe = (salida / "informe.md").read_text(encoding="utf-8")
    pantalla = capsys.readouterr().out
    assert "desarrollo" not in (informe + pantalla).lower()
    assert "COT-001" in informe.split("## Lo repetido por falla técnica")[1]
    assert "2,5 s" in informe  # la latencia de Google (F10), con coma decimal
    carga = json.loads((salida / "medicion_cotizaciones_ia.json").read_text(encoding="utf-8"))
    assert carga["k"] == 3
    assert carga["manifiesto"]["marca_del_banco"] == "evaluacion"


# --- prueba 13: la clave no sale ------------------------------------------------------------------


def test_la_clave_no_sale_en_pantalla_ni_en_los_archivos(tmp_path: Path, generado: Path, capsys):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    repetida = {"error": {"code": 503, "message": f"clave {CLAVE} sobrecargada"}}
    google = Google(reloj, {2: _http(503, repetida)})
    assert _orden("correr", carpeta, reloj, google) == 1
    reloj.ahora = INICIO + DIA + 600
    assert _orden("correr", carpeta, reloj, google) == 0
    assert _orden("medir", carpeta, reloj) == 0
    salida = capsys.readouterr()
    _sin_la_clave(salida.out + salida.err)
    _sin_la_clave(_archivos(carpeta))


def test_la_clave_no_sale_en_la_traza_de_una_falla_inesperada(
    tmp_path: Path, generado: Path, capsys
):
    carpeta = _sellar(tmp_path, generado)
    reloj = Reloj()
    google = Google(reloj, {1: RuntimeError(f"algo raro con {CLAVE}")})
    assert _orden("correr", carpeta, reloj, google) == 3
    salida = capsys.readouterr()
    assert "Falla inesperada" in salida.out
    _sin_la_clave(salida.out + salida.err)
    _sin_la_clave(_archivos(carpeta))


# --- prueba 14: un caso cambiado después de sellar ------------------------------------------------


def test_un_caso_cambiado_despues_de_sellar_no_se_envia(
    tmp_path: Path, generado: Path, monkeypatch: pytest.MonkeyPatch, capsys
):
    carpeta = _sellar(tmp_path, generado)
    caso = tmp_path / "nicolaz" / "cotizaciones" / "COT-001.txt"
    caso.write_bytes(caso.read_bytes() + b"\n")
    monkeypatch.setattr(peldano_3, "diferencias", lambda _t, _a: [])  # aunque se saltara el sello
    reloj = Reloj()
    google = Google(reloj)
    assert _orden("correr", carpeta, reloj, google) == 2
    assert google.pedidos == []
    assert "COT-001.txt" in capsys.readouterr().out
