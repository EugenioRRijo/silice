"""El sello de la tanda de la corrida oficial (diseño del peldaño 3, archivo b; pruebas 2, 3 y 4).

`sellar_tanda` fija, antes de enviar nada, los dos manifiestos (A y B, sin grabaciones), el commit
de Sílice, las rutas de los bancos y las huellas crudas que dio Nicolaz, y se niega si algo no
cuadra. `diferencias` compara la tanda sellada con la de ahora y nombra lo que cambió;
`claves_ajenas` da las grabaciones que no son de ninguna petición del plan. Sin red: bancos de
mentira en `tmp_path` y el estado de git inyectado.
"""

from __future__ import annotations

import dataclasses
import json
import shutil
from pathlib import Path

import pytest

from asistente.proveedores.base import Uso
from asistente.proveedores.gemini import MODELO, RAZONAMIENTO, TEMPERATURA
from scripts.medicion_ia.banco_sentido import generar_banco
from scripts.medicion_ia.grabaciones import GRATIS, Grabacion
from scripts.medicion_ia.manifiesto import manifiesto_de_a, manifiesto_de_b
from scripts.medicion_ia.tanda import (
    TANDA,
    EstadoDeGit,
    Tanda,
    TandaNegada,
    claves_ajenas,
    diferencias,
    exigir_sellos,
    leer_huellas,
    leer_tanda,
    sellar_tanda,
    tanda_actual,
)
from tests.fixtures.tanda_de_evaluacion import (
    COTIZACIONES,
    banco_a_de_evaluacion,
    banco_b_de_evaluacion,
    escribir_huellas,
)

GIT = EstadoDeGit("a" * 40, ())


@pytest.fixture(scope="module")
def generado(tmp_path_factory: pytest.TempPathFactory) -> Path:
    carpeta = tmp_path_factory.mktemp("banco_b") / "banco"
    generar_banco(carpeta, libros=1, por_tipo=1)
    return carpeta


@pytest.fixture
def bancos(tmp_path: Path, generado: Path) -> tuple[Path, Path, Path, Path]:
    a = banco_a_de_evaluacion(tmp_path / "nicolaz" / "cotizaciones", cotizaciones=2)
    b = banco_b_de_evaluacion(generado, tmp_path / "nicolaz" / "sentido")
    return (
        a,
        b,
        escribir_huellas(a, tmp_path / "huellas-a.txt"),
        escribir_huellas(b, tmp_path / "huellas-b.txt"),
    )


def _sellar(tmp_path: Path, bancos, git: EstadoDeGit = GIT) -> Tanda:
    a, b, huellas_a, huellas_b = bancos
    return sellar_tanda(
        tmp_path / "corrida", a, b, leer_huellas(huellas_a), leer_huellas(huellas_b), git=git
    )


def test_sellar_escribe_la_tanda_con_los_dos_manifiestos_y_el_commit(tmp_path: Path, bancos):
    a, b, _, _ = bancos
    tanda = _sellar(tmp_path, bancos)
    assert leer_tanda(tmp_path / "corrida") == tanda
    assert tanda.commit == GIT.commit
    parametros = {"modelo": MODELO, "razonamiento": RAZONAMIENTO, "temperatura": TEMPERATURA}
    assert tanda.manifiesto_a == manifiesto_de_a(a, None, **parametros)
    assert tanda.manifiesto_b == manifiesto_de_b(b, None, **parametros)
    assert tanda.manifiesto_a["sha256_grabaciones"] is None
    assert set(tanda.huellas_b) == {"LIB-01.xlsx", "clave.json", "indice.json"}


def test_las_huellas_de_nicolaz_se_leen_tambien_en_mayusculas_y_con_asterisco(tmp_path: Path):
    archivo = tmp_path / "huellas.txt"
    archivo.write_text(
        "# huellas del banco\n\n" + "AB" * 32 + " *COT-001.txt\n" + "cd" * 32 + "  indice.json\n",
        encoding="utf-8",
    )
    assert leer_huellas(archivo) == {"COT-001.txt": "ab" * 32, "indice.json": "cd" * 32}


def test_una_linea_de_huellas_mal_escrita_se_niega_y_dice_cual(tmp_path: Path):
    archivo = tmp_path / "huellas.txt"
    archivo.write_text("ab" * 32 + "  COT-001.txt\nno es una huella\n", encoding="utf-8")
    with pytest.raises(TandaNegada, match="línea 2"):
        leer_huellas(archivo)


# --- prueba 2: sellar se niega ------------------------------------------------------------------


def test_sin_la_marca_de_evaluacion_no_se_sella(tmp_path: Path, bancos):
    a, _, huellas_a, _ = bancos
    indice = json.loads((a / "indice.json").read_text(encoding="utf-8"))
    del indice["banco"]
    indice["semilla"] = 1
    (a / "indice.json").write_text(json.dumps(indice), encoding="utf-8")
    escribir_huellas(a, huellas_a)
    with pytest.raises(TandaNegada, match="evaluación"):
        _sellar(tmp_path, bancos)
    assert not (tmp_path / "corrida" / TANDA).exists()


def test_una_huella_distinta_de_la_de_nicolaz_no_se_sella(tmp_path: Path, bancos):
    a, _, huellas_a, _ = bancos
    (a / "COT-001.txt").write_bytes((a / "COT-001.txt").read_bytes() + b" ")
    with pytest.raises(TandaNegada, match="COT-001.txt"):
        _sellar(tmp_path, bancos)


def test_un_archivo_de_mas_no_se_sella(tmp_path: Path, bancos):
    _, b, _, _ = bancos
    (b / "~$LIB-01.xlsx").write_bytes(b"bloqueo de Excel")
    with pytest.raises(TandaNegada, match=r"sobra.*~\$LIB-01.xlsx"):
        _sellar(tmp_path, bancos)


def test_un_archivo_de_menos_no_se_sella(tmp_path: Path, bancos):
    a, _, _, _ = bancos
    (a / "COT-002.json").unlink()
    with pytest.raises(TandaNegada, match="falta.*COT-002.json"):
        _sellar(tmp_path, bancos)


def test_un_archivo_que_el_indice_nombra_y_no_esta_no_se_sella(tmp_path: Path, bancos):
    a, _, huellas_a, _ = bancos
    indice = json.loads((a / "indice.json").read_text(encoding="utf-8"))
    indice["cotizaciones"].append(
        {"id": "COT-099", "formato": "pdf", "archivo": "COT-099.pdf", "verdad": "COT-001.json"}
    )
    (a / "indice.json").write_text(json.dumps(indice), encoding="utf-8")
    escribir_huellas(a, huellas_a)
    with pytest.raises(TandaNegada, match="COT-099.pdf"):
        _sellar(tmp_path, bancos)


def test_con_cambios_sin_commit_no_se_sella(tmp_path: Path, bancos):
    with pytest.raises(TandaNegada, match="cambios sin commit"):
        _sellar(tmp_path, bancos, EstadoDeGit("a" * 40, (" M asistente/proveedores/gemini.py",)))


def test_un_banco_dentro_del_repositorio_no_se_sella(tmp_path: Path, bancos):
    _, b, _, huellas_b = bancos
    huellas_a = escribir_huellas(COTIZACIONES, tmp_path / "otras.txt")
    with pytest.raises(TandaNegada, match="repositorio"):
        sellar_tanda(
            tmp_path / "corrida", COTIZACIONES, b, leer_huellas(huellas_a),
            leer_huellas(huellas_b), git=GIT,
        )  # fmt: skip


def test_un_segundo_sellar_se_niega_y_no_sobrescribe(tmp_path: Path, bancos):
    _sellar(tmp_path, bancos)
    antes = (tmp_path / "corrida" / TANDA).read_bytes()
    with pytest.raises(TandaNegada, match="ya está sellada"):
        _sellar(tmp_path, bancos, EstadoDeGit("b" * 40, ()))
    assert (tmp_path / "corrida" / TANDA).read_bytes() == antes


# --- prueba 3: diferencias -----------------------------------------------------------------------


def _ahora(tanda: Tanda, **extra) -> Tanda:
    return tanda_actual(Path(tanda.banco_a), Path(tanda.banco_b), extra.pop("commit", GIT.commit),
                        **extra)  # fmt: skip


def test_sin_cambios_no_hay_diferencias(tmp_path: Path, bancos):
    tanda = _sellar(tmp_path, bancos)
    assert diferencias(tanda, _ahora(tanda)) == []


def test_diferencias_nombra_las_instrucciones_y_el_adaptador(tmp_path: Path, bancos):
    tanda = _sellar(tmp_path, bancos)
    adaptador = dict(tanda.manifiesto_b["sha256_adaptador"])  # type: ignore[call-overload]
    adaptador["asistente/proveedores/gemini.py"] = "0" * 64
    ahora = dataclasses.replace(
        _ahora(tanda),
        manifiesto_a={**tanda.manifiesto_a, "sha256_instrucciones": "0" * 64},
        manifiesto_b={**tanda.manifiesto_b, "sha256_adaptador": adaptador},
    )
    assert diferencias(tanda, ahora) == [
        "Lectura de cotizaciones: las instrucciones al modelo",
        "Revisión de sentido: el adaptador (asistente/proveedores/gemini.py)",
    ]


def test_diferencias_nombra_la_temperatura(tmp_path: Path, bancos):
    tanda = _sellar(tmp_path, bancos)
    assert diferencias(tanda, _ahora(tanda, temperatura=0.5)) == [
        "Lectura de cotizaciones: la temperatura",
        "Revisión de sentido: la temperatura",
    ]


def test_diferencias_nombra_el_libro_cambiado(tmp_path: Path, bancos):
    _, b, _, _ = bancos
    tanda = _sellar(tmp_path, bancos)
    (b / "LIB-01.xlsx").write_bytes((b / "LIB-01.xlsx").read_bytes() + b"\0")
    assert diferencias(tanda, _ahora(tanda)) == [
        "Revisión de sentido: «LIB-01.xlsx» cambió",
        "Revisión de sentido: un caso del banco (LIB-01.xlsx)",
    ]


def test_diferencias_nombra_el_commit(tmp_path: Path, bancos):
    tanda = _sellar(tmp_path, bancos)
    assert diferencias(tanda, _ahora(tanda, commit="b" * 40)) == [
        f"el commit de Sílice (sellado {'a' * 12}, ahora {'b' * 12})"
    ]


# --- prueba 4: claves ajenas ----------------------------------------------------------------------


def _grabacion(n: int) -> Grabacion:
    return Grabacion(f"{n:064x}", 1, Uso(), MODELO, GRATIS, respuesta_cruda={"ok": True})


def test_claves_ajenas_son_las_grabadas_que_el_plan_no_tiene():
    plan = {f"{1:064x}", f"{2:064x}"}
    assert claves_ajenas(plan, [_grabacion(1), _grabacion(3), _grabacion(3)]) == [f"{3:064x}"]
    assert claves_ajenas(plan, [_grabacion(2)]) == []


# --- T6: las negativas, en las dos capacidades ----------------------------------------------------


def _banco(bancos, cual: str) -> tuple[Path, Path]:
    a, b, huellas_a, huellas_b = bancos
    return (a, huellas_a) if cual == "a" else (b, huellas_b)


def _reescribir_indice(banco: Path, huellas: Path, cambiar) -> None:
    indice = json.loads((banco / "indice.json").read_text(encoding="utf-8"))
    cambiar(indice)
    (banco / "indice.json").write_text(json.dumps(indice), encoding="utf-8")
    escribir_huellas(banco, huellas)


@pytest.mark.parametrize("cual", ["a", "b"])
def test_t6_sin_la_marca_de_evaluacion_no_se_sella(tmp_path: Path, bancos, cual: str):
    banco, huellas = _banco(bancos, cual)
    _reescribir_indice(banco, huellas, lambda i: (i.pop("banco"), i.update(semilla=1)))
    capacidad = "Lectura de cotizaciones" if cual == "a" else "Revisión de sentido"
    with pytest.raises(TandaNegada, match=f"{capacidad}: el índice .* no trae la marca"):
        _sellar(tmp_path, bancos)


@pytest.mark.parametrize("cual", ["a", "b"])
def test_t6_un_banco_dentro_del_repositorio_no_se_sella(tmp_path: Path, bancos, cual: str):
    a, b, huellas_a, huellas_b = bancos
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    banco, _ = _banco(bancos, cual)
    dentro = shutil.copytree(banco, repo / "bancos" / banco.name)
    a, b = (dentro, b) if cual == "a" else (a, dentro)
    with pytest.raises(TandaNegada, match="dentro del repositorio"):
        sellar_tanda(
            tmp_path / "corrida", a, b, leer_huellas(huellas_a), leer_huellas(huellas_b),
            git=GIT, raiz=repo,
        )  # fmt: skip


@pytest.mark.parametrize(
    ("cual", "falta"),
    [("a", "COT-099.pdf"), ("b", "LIB-09.xlsx")],
)
def test_t6_un_archivo_que_el_indice_nombra_y_no_esta_no_se_sella(
    tmp_path: Path, bancos, cual: str, falta: str
):
    banco, huellas = _banco(bancos, cual)
    if cual == "a":
        nuevo = {"id": "COT-099", "formato": "pdf", "archivo": falta, "verdad": "COT-001.json"}
        _reescribir_indice(banco, huellas, lambda i: i["cotizaciones"].append(nuevo))
    else:
        _reescribir_indice(banco, huellas, lambda i: i["libros"].append({"id": "LIB-09"}))
    with pytest.raises(TandaNegada, match=f"el índice nombra «{falta}» y no está"):
        _sellar(tmp_path, bancos)


# --- S1 y S5: una carpeta que ya envió, y la carpeta y los bancos por separado --------------------


@pytest.mark.parametrize("rastro", ["grabaciones.jsonl", "uno_por_uno.jsonl", "diario.jsonl"])
def test_s1_una_carpeta_que_ya_envio_no_se_vuelve_a_sellar(tmp_path: Path, bancos, rastro: str):
    carpeta = tmp_path / "corrida"
    carpeta.mkdir()
    (carpeta / rastro).write_text("{}\n", encoding="utf-8")
    with pytest.raises(TandaNegada, match="ya envió"):
        _sellar(tmp_path, bancos)
    assert not (carpeta / TANDA).exists()


def test_s5_el_ensayo_se_hace_antes_de_escribir(tmp_path: Path, bancos):
    vistos: list[Tanda] = []

    def ensayo(tanda: Tanda) -> None:
        vistos.append(tanda)
        raise TandaNegada("el ensayo no pasó")

    a, b, huellas_a, huellas_b = bancos
    with pytest.raises(TandaNegada, match="el ensayo no pasó"):
        sellar_tanda(
            tmp_path / "corrida", a, b, leer_huellas(huellas_a), leer_huellas(huellas_b),
            git=GIT, ensayo=ensayo,
        )  # fmt: skip
    assert len(vistos) == 1
    assert not (tmp_path / "corrida" / TANDA).exists()


# --- S1: los sellos del acta ----------------------------------------------------------------------


def test_s1_los_sellos_del_acta_abren_la_tanda_y_otros_no(tmp_path: Path, bancos):
    tanda = _sellar(tmp_path, bancos)
    sello_a, sello_b = str(tanda.manifiesto_a["sha256"]), str(tanda.manifiesto_b["sha256"])
    exigir_sellos(tanda, sello_a[:16], sello_b[:16])
    exigir_sellos(tanda, sello_a.upper(), sello_b)
    with pytest.raises(TandaNegada, match="sello de la lectura de cotizaciones no es el del acta"):
        exigir_sellos(tanda, "0" * 16, sello_b)
    with pytest.raises(TandaNegada, match="sello de la revisión de sentido no es el del acta"):
        exigir_sellos(tanda, sello_a, "0" * 16)
    with pytest.raises(TandaNegada, match="al menos 16"):
        exigir_sellos(tanda, sello_a[:15], sello_b)
