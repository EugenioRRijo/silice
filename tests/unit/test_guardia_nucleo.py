"""Pruebas de `scripts/guardia_nucleo.py` (integracion continua).

La regla ya la prueba `test_meta_alpha.py` (`estado_nucleo_intacto`); aqui se prueba lo que la
guardia agrega: el codigo de salida y que una base inexistente nunca pase como rango vacio. Como en
`test_meta_alpha.py`, ninguna prueba ejecuta git: `veredicto` recibe los datos ya leidos.
"""

import pytest

from scripts import guardia_nucleo


def test_base_inexistente_sale_con_2_aunque_no_haya_commits():
    """Sin la validacion, un rango invalido daria cero commits, PENDIENTE y un verde falso."""
    codigo, mensaje = guardia_nucleo.veredicto(
        "rama-inexistente", base_existe=False, commits=[], ramas=[]
    )

    assert codigo == 2
    assert "rama-inexistente" in mensaje


def test_commit_que_mezcla_core_y_adapters_sale_con_1():
    commits = [("a" * 40, ["core/costing/motor.py", "adapters/telecom/adaptador.py"])]

    codigo, mensaje = guardia_nucleo.veredicto("main", base_existe=True, commits=commits, ramas=[])

    assert codigo == 1
    assert "FALLA" in mensaje


def test_commits_que_solo_tocan_adapters_salen_con_0():
    commits = [("b" * 40, ["adapters/telecom/adaptador.py", "tests/unit/test_adapter_telecom.py"])]

    codigo, mensaje = guardia_nucleo.veredicto("main", base_existe=True, commits=commits, ramas=[])

    assert codigo == 0
    assert "OK" in mensaje


def test_rango_sin_commits_de_dominio_sale_con_0():
    """PENDIENTE: no hay commits de adapters/ ni ml/ que puedan violar la regla."""
    codigo, mensaje = guardia_nucleo.veredicto("main", base_existe=True, commits=[], ramas=[])

    assert codigo == 0
    assert "PENDIENTE" in mensaje


def _git_en(repo, *argumentos):
    import subprocess

    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *argumentos],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )


def _escribir(repo, ruta, texto):
    destino = repo / ruta
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8")


def test_traer_main_a_una_rama_de_adaptador_no_cuenta_como_cambio_de_nucleo(tmp_path, monkeypatch):
    """Una rama que agrega adapters/ y trae main (con cambios de core/) no viola la regla.

    La fusion de main hacia dentro de la rama no es lo que la rama introdujo: su segundo padre ya
    esta en la base. Sin esta distincion la CI falla en cuanto un adaptador se pone al dia.
    """
    from scripts import meta_alpha

    monkeypatch.setattr(meta_alpha, "RAIZ", tmp_path)
    _git_en(tmp_path, "init", "-q", "-b", "main")
    _escribir(tmp_path, "core/a.py", "x = 1\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "base")
    _git_en(tmp_path, "switch", "-q", "-c", "rama")
    _escribir(tmp_path, "adapters/nuevo/a.py", "y = 1\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "adaptador")
    _git_en(tmp_path, "switch", "-q", "main")
    _escribir(tmp_path, "core/a.py", "x = 2\n")
    _escribir(tmp_path, "adapters/otro/b.py", "z = 1\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "nucleo y otro adaptador en main")
    _git_en(tmp_path, "switch", "-q", "rama")
    _git_en(tmp_path, "merge", "-q", "--no-ff", "-m", "merge main en rama", "main")

    assert meta_alpha._ramas_adaptador("main") == []


def test_una_rama_de_adaptador_fusionada_a_main_con_core_sigue_fallando(tmp_path, monkeypatch):
    """La regla real se conserva: la rama que agrega un adaptador y cambia core/ viola."""
    from scripts import meta_alpha

    monkeypatch.setattr(meta_alpha, "RAIZ", tmp_path)
    _git_en(tmp_path, "init", "-q", "-b", "main")
    _escribir(tmp_path, "core/a.py", "x = 1\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "base")
    _git_en(tmp_path, "branch", "linea-base")
    _git_en(tmp_path, "switch", "-q", "-c", "rama")
    _escribir(tmp_path, "adapters/nuevo/a.py", "y = 1\n")
    _escribir(tmp_path, "core/a.py", "x = 3\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "adaptador y core")
    _git_en(tmp_path, "switch", "-q", "main")
    _git_en(tmp_path, "merge", "-q", "--no-ff", "-m", "fusion de rama", "rama")

    ramas = meta_alpha._ramas_adaptador("linea-base")

    assert len(ramas) == 1
    assert ramas[0][1] == ["core/a.py"]


# --- Incorporar un dominio = crear su directorio de primer nivel (NORMAS:44 y :168; 2026-12-07) ---


def _repo_con_rama_fusionada(repo, monkeypatch, base, cambios):
    """Repo con `base` en main; la rama aplica `cambios` (lista de commits) y se fusiona en main.

    `base` y cada commit de `cambios` son diccionarios {ruta: texto}. Devuelve `linea-base`.
    """
    from scripts import meta_alpha

    monkeypatch.setattr(meta_alpha, "RAIZ", repo)
    _git_en(repo, "init", "-q", "-b", "main")
    for ruta, texto in base.items():
        _escribir(repo, ruta, texto)
    _git_en(repo, "add", "-A")
    _git_en(repo, "commit", "-q", "-m", "base")
    _git_en(repo, "branch", "linea-base")
    _git_en(repo, "switch", "-q", "-c", "rama")
    for i, commit in enumerate(cambios):
        for ruta, texto in commit.items():
            if texto is None:
                _git_en(repo, "rm", "-q", ruta)
            elif isinstance(texto, tuple):  # ("mv", destino): renombre que git detecta como R
                (repo / texto[1]).parent.mkdir(parents=True, exist_ok=True)
                _git_en(repo, "mv", ruta, texto[1])
            else:
                _escribir(repo, ruta, texto)
        _git_en(repo, "add", "-A")
        _git_en(repo, "commit", "-q", "-m", f"commit {i}")
    _git_en(repo, "switch", "-q", "main")
    _git_en(repo, "merge", "-q", "--no-ff", "-m", "fusion de rama", "rama")
    return "linea-base"


def test_partir_un_adaptador_existente_y_cambiar_core_en_otro_commit_no_es_un_dominio_nuevo(
    tmp_path, monkeypatch
):
    """adapters/dom/a.py -> adapters/dom/a/{__init__,x,y}.py agrega archivos en un dominio que
    ya existia; con core/ cambiado en otro commit la guardia debe aceptarla (NORMAS:44, :168).
    """
    from scripts import meta_alpha

    base = _repo_con_rama_fusionada(
        tmp_path,
        monkeypatch,
        {"core/a.py": "x = 1\n", "adapters/dom/a.py": "a = 1\n"},
        [
            {
                "adapters/dom/a.py": None,
                "adapters/dom/a/__init__.py": "a = 1\n",
                "adapters/dom/a/x.py": "x = 1\n",
                "adapters/dom/a/y.py": "y = 1\n",
            },
            {"core/a.py": "x = 2\n"},
        ],
    )

    assert meta_alpha._ramas_adaptador(base) == []


@pytest.mark.parametrize(
    "nuevo",
    ["adapters/nuevo/a.py", "ml/nuevo/a.py", "adapters/suelto.py", "ml/suelto.py"],
)
def test_crear_un_directorio_o_archivo_de_primer_nivel_y_cambiar_core_sigue_fallando(
    tmp_path, monkeypatch, nuevo
):
    from scripts import meta_alpha

    base = _repo_con_rama_fusionada(
        tmp_path,
        monkeypatch,
        {"core/a.py": "x = 1\n", "adapters/dom/a.py": "a = 1\n", "ml/viejo/m.py": "m = 1\n"},
        [{nuevo: "n = 1\n"}, {"core/a.py": "x = 2\n"}],
    )

    ramas = meta_alpha._ramas_adaptador(base)

    assert len(ramas) == 1
    assert ramas[0][1] == ["core/a.py"]


def test_crear_un_dominio_nuevo_sin_tocar_core_es_correcto(tmp_path, monkeypatch):
    from scripts import meta_alpha

    base = _repo_con_rama_fusionada(
        tmp_path,
        monkeypatch,
        {"core/a.py": "x = 1\n"},
        [{"adapters/nuevo/a.py": "n = 1\n"}],
    )

    ramas = meta_alpha._ramas_adaptador(base)

    assert len(ramas) == 1
    assert ramas[0][1] == []
    estado, _ = meta_alpha.estado_nucleo_intacto([], ramas)
    assert estado == meta_alpha.Estado.OK


def test_un_commit_que_toca_adapters_y_core_a_la_vez_sigue_fallando(tmp_path, monkeypatch):
    """La regla por commit no cambia, aunque el adaptador ya existiera."""
    from scripts import meta_alpha

    base = _repo_con_rama_fusionada(
        tmp_path,
        monkeypatch,
        {"core/a.py": "x = 1\n", "adapters/dom/a.py": "a = 1\n"},
        [{"adapters/dom/a.py": "a = 2\n", "core/a.py": "x = 2\n"}],
    )

    estado, _ = meta_alpha.estado_nucleo_intacto(meta_alpha._commits_nucleo_intacto(base), [])

    assert estado == meta_alpha.Estado.FALLA


# --- Endurecimientos de la revision de arquitectura (2026-12-07): en la duda, cuenta ---


@pytest.mark.parametrize(
    ("origen", "destino"),
    [("adapters/dom/a.py", "adapters/otro/a.py"), ("adapters/dom/b.py", "adapters/nuevo/b.py")],
)
def test_crear_un_dominio_moviendo_archivos_cuenta_y_el_cambio_de_core_falla(
    tmp_path, monkeypatch, origen, destino
):
    """git detecta el movimiento como R (no A): sin --no-renames el dominio nuevo no se veria."""
    from scripts import meta_alpha

    base = _repo_con_rama_fusionada(
        tmp_path,
        monkeypatch,
        {
            "core/a.py": "x = 1\n",
            "adapters/dom/a.py": "contenido suficiente para detectar el renombre\n" * 5,
            "adapters/dom/b.py": "otro contenido suficiente para el renombre\n" * 5,
        },
        [{origen: ("mv", destino)}, {"core/a.py": "x = 2\n"}],
    )

    ramas = meta_alpha._ramas_adaptador(base)

    assert len(ramas) == 1
    assert ramas[0][1] == ["core/a.py"]


def test_un_cambio_de_core_hecho_moviendo_un_archivo_fuera_de_core_se_ve(tmp_path, monkeypatch):
    from scripts import meta_alpha

    base = _repo_con_rama_fusionada(
        tmp_path,
        monkeypatch,
        {"core/a.py": "contenido suficiente para detectar el renombre\n" * 5},
        [{"adapters/nuevo/a.py": "n = 1\n"}, {"core/a.py": ("mv", "otro/a.py")}],
    )

    ramas = meta_alpha._ramas_adaptador(base)

    assert [archivos for _, archivos in ramas] == [["core/a.py"]]


def test_un_dominio_que_main_creo_en_paralelo_cuenta_si_la_rama_nacio_sin_el(tmp_path, monkeypatch):
    """Dos PR sobre el mismo dominio: el primer padre ya lo tiene, la base comun no."""
    from scripts import meta_alpha

    monkeypatch.setattr(meta_alpha, "RAIZ", tmp_path)
    _git_en(tmp_path, "init", "-q", "-b", "main")
    _escribir(tmp_path, "core/a.py", "x = 1\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "base")
    _git_en(tmp_path, "branch", "linea-base")
    _git_en(tmp_path, "switch", "-q", "-c", "rama")
    _escribir(tmp_path, "adapters/nuevo/x.py", "x = 1\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "x")
    _escribir(tmp_path, "core/a.py", "x = 2\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "core")
    _git_en(tmp_path, "switch", "-q", "main")
    _escribir(tmp_path, "adapters/nuevo/__init__.py", "")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "primer PR: solo __init__")
    _git_en(tmp_path, "merge", "-q", "--no-ff", "-m", "fusion de rama", "rama")

    ramas = meta_alpha._ramas_adaptador("linea-base")

    assert len(ramas) == 1
    assert ramas[0][1] == ["core/a.py"]


def test_fusion_de_pulpo_evalua_cada_padre_desde_el_segundo(tmp_path, monkeypatch):
    from scripts import meta_alpha

    monkeypatch.setattr(meta_alpha, "RAIZ", tmp_path)
    _git_en(tmp_path, "init", "-q", "-b", "main")
    _escribir(tmp_path, "core/a.py", "x = 1\n")
    _escribir(tmp_path, "docs/d.md", "d\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "base")
    _git_en(tmp_path, "branch", "linea-base")
    _git_en(tmp_path, "switch", "-q", "-c", "rama1")
    _escribir(tmp_path, "docs/d.md", "e\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "docs")
    _git_en(tmp_path, "switch", "-q", "main")
    _git_en(tmp_path, "switch", "-q", "-c", "rama2")
    _escribir(tmp_path, "adapters/nuevo/a.py", "n = 1\n")
    _escribir(tmp_path, "core/a.py", "x = 2\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "dominio y core")
    _git_en(tmp_path, "switch", "-q", "main")
    _git_en(tmp_path, "merge", "-q", "--no-ff", "-m", "pulpo", "rama1", "rama2")

    ramas = meta_alpha._ramas_adaptador("linea-base")

    assert [archivos for _, archivos in ramas] == [["core/a.py"]]


def test_un_dominio_troceado_cuya_rama_nacio_antes_y_trajo_main_adentro_cuenta(
    tmp_path, monkeypatch
):
    """Escenario 2c: el PR2 nace antes de fusionar el PR1 (que creo solo `__init__`) y trae
    `main` adentro («Update branch») antes de fusionarse: la base comun ya tiene el dominio,
    pero el punto de partida original de la rama no.
    """
    from scripts import meta_alpha

    monkeypatch.setattr(meta_alpha, "RAIZ", tmp_path)
    _git_en(tmp_path, "init", "-q", "-b", "main")
    _escribir(tmp_path, "core/a.py", "x = 1\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "base")
    _git_en(tmp_path, "branch", "linea-base")
    _git_en(tmp_path, "switch", "-q", "-c", "rama")
    _escribir(tmp_path, "adapters/nuevo/impl.py", "x = 1\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "impl")
    _git_en(tmp_path, "switch", "-q", "main")
    _escribir(tmp_path, "adapters/nuevo/__init__.py", "")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "primer PR: solo __init__")
    _git_en(tmp_path, "switch", "-q", "rama")
    _git_en(tmp_path, "merge", "-q", "--no-ff", "-m", "Update branch", "main")
    _escribir(tmp_path, "core/a.py", "x = 2\n")
    _git_en(tmp_path, "add", "-A")
    _git_en(tmp_path, "commit", "-q", "-m", "core")
    _git_en(tmp_path, "switch", "-q", "main")
    _git_en(tmp_path, "merge", "-q", "--no-ff", "-m", "fusion de rama", "rama")

    ramas = meta_alpha._ramas_adaptador("linea-base")

    assert len(ramas) == 1
    assert ramas[0][1] == ["core/a.py"]
