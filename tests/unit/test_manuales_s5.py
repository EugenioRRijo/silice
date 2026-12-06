"""Los manuales dicen lo que S5 promete (spec S5 §10.5; RF-97, RF-98; T19).

Desviaciones registradas (bitácora 2026-10-silice-100, `inc/100-s5-4-humo`): la huella de la clave
del proyecto lleva la marca `PENDIENTE H1` mientras T3 no exista (`operacion/clave_proyecto.pub`);
las secciones nuevas del manual técnico son la 14 a la 16 (el plan decía 12 a 14, ya ocupadas).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CLAVE_PUBLICA = RAIZ / "operacion" / "clave_proyecto.pub"


def _leer(ruta: str) -> str:
    return (RAIZ / ruta).read_text(encoding="utf-8").replace("‑", "-")


SECCIONES = (
    "Requisitos",
    "Comprobar la huella y la firma",
    "Instalar",
    "Primer arranque",
    "Casos",
    "Red local",
    "API y claves",
    "Actualizar",
    "Respaldos",
    "Restaurar",
    "Desinstalar",
    "SmartScreen",
    "Problemas frecuentes",
)


def test_el_manual_de_instalacion_tiene_las_secciones_del_spec_en_orden() -> None:
    titulos = re.findall(r"^## (.+?)\s*$", _leer("docs/manual_instalacion.md"), re.M)
    assert titulos == list(SECCIONES)


def test_el_manual_dice_lo_que_el_spec_manda_decir() -> None:
    minusculas = _leer("docs/manual_instalacion.md").lower()
    faltan = [
        frase
        for frase in (
            "red de confianza",
            "WPA2",
            "cloudflared",
            "ngrok",
            "sin cifrar",
            "keyring",
            "no viaja en los respaldos",
            "%LOCALAPPDATA%\\Silice",
            "Windows protegió su PC",
            "SHA256SUMS",
            "SHA256SUMS.ed25519",
            "verificar_sumas.py",
            "operacion verificar-instalador",
            "base no adoptable",
            "versión más nueva",
            "puerto ocupado",
            "IP de la red local",
        )
        if frase.lower() not in minusculas
    ]
    assert faltan == []


def test_el_manual_trae_la_huella_de_la_clave_o_la_marca_de_pendiente() -> None:
    """Con la clave de T3 en el repositorio, su huella SHA-256 tiene que estar en el manual; sin
    ella (H1 pendiente de Eugenio), el manual lo dice con la marca `PENDIENTE H1`."""
    manual = _leer("docs/manual_instalacion.md")
    if CLAVE_PUBLICA.is_file():
        publica = bytes.fromhex(CLAVE_PUBLICA.read_text(encoding="utf-8").strip())
        assert hashlib.sha256(publica).hexdigest() in "".join(manual.split())
        assert "PENDIENTE H1" not in manual
    else:
        seccion = manual.split("## Comprobar la huella y la firma", 1)[1].split("\n## ", 1)[0]
        assert "PENDIENTE H1" in seccion


def test_el_manual_nombra_el_instalador_con_el_nombre_que_construye_construir() -> None:
    from instalador.construir import nombre_instalador

    manual = _leer("docs/manual_instalacion.md")
    basico = nombre_instalador("X.Y.Z", "basico").replace("X.Y.Z", "")
    completo = nombre_instalador("X.Y.Z", "completo").replace("X.Y.Z", "")
    assert basico.split(".exe")[0] in manual  # «Silice-»
    assert "-completo.exe" in manual and completo.endswith("-completo.exe")


def test_el_manual_de_usuario_empieza_por_el_instalador() -> None:
    manual = _leer("docs/manual_usuario.md")
    seccion1 = manual.split("## 2.", 1)[0]
    assert "Silice-" in seccion1 and "manual_instalacion.md" in seccion1
    assert "uv sync" not in seccion1  # el camino de desarrollo pasó al manual técnico


def test_el_manual_tecnico_explica_construir_la_cli_y_publicar() -> None:
    manual = _leer("docs/manual_tecnico.md")
    titulos = re.findall(r"^## (\d+)\. (.+?)\s*$", manual, re.M)
    por_titulo = {titulo: int(numero) for numero, titulo in titulos}
    for titulo in ("Construir el instalador", "La orden `operacion`", "Publicar una versión"):
        assert titulo in por_titulo, titulo
    assert [
        por_titulo[t]
        for t in ("Construir el instalador", "La orden `operacion`", "Publicar una versión")
    ] == [14, 15, 16]
    numeros = [int(n) for n, _ in titulos]
    assert numeros == sorted(numeros) and len(numeros) == len(set(numeros))  # sin repetir
    faltan = [
        dato
        for dato in (
            "instalador/construir.py",
            "SHA256SUMS",
            "firmar-sumas",
            "v1.0-tesis",
            "CHANGELOG.md",
        )
        if dato not in manual
    ]
    assert faltan == []


def test_el_camino_de_desarrollo_esta_en_el_manual_tecnico() -> None:
    entorno = _leer("docs/manual_tecnico.md").split("## 2.", 1)[1].split("\n## 3.", 1)[0]
    assert "### Instalación para desarrollo" in entorno and "uv sync" in entorno


def test_el_readme_tiene_los_dos_caminos_y_la_direccion_explicita() -> None:
    readme = _leer("README.md")
    assert "Silice-" in readme and "uv sync" in readme and "--host 127.0.0.1" in readme


def test_calidad_declara_rnf_19_y_la_ers_el_camino_del_instalador() -> None:
    calidad = _leer("docs/calidad_iso25010.md")
    assert "RNF-19" in calidad
    assert "cdnjs" not in calidad.split("## 7.", 1)[1].split("## 8.", 1)[0]


def test_el_indice_de_docs_enlaza_el_manual_de_instalacion() -> None:
    assert "manual_instalacion.md" in _leer("docs/README.md")


# --- La ventana de Sílice (F5 ventana; V2 del árbitro único del 2026-11-07) -------------------


def _seccion(manual: str, titulo: str) -> str:
    return manual.split(f"## {titulo}\n", 1)[1].split("\n## ", 1)[0]


def test_el_aviso_sin_webview2_remite_a_una_seccion_que_existe_en_el_manual() -> None:
    """El AVISO de la consola nombra entre comillas la sección del manual de instalación que
    explica cómo instalar WebView2; esa sección tiene que existir con ese título exacto y decir
    qué instalar y de dónde."""
    from operacion import ventana

    motivo = ventana.motivo_sin_ventana(
        plataforma="win32", leer=lambda raiz, clave: None, importar=lambda nombre: object()
    )
    assert motivo is not None and "manual de instalación" in motivo
    (titulo,) = re.findall(r"«([^»]+)»", motivo)
    manual = _leer("docs/manual_instalacion.md")
    subtitulos = re.findall(r"^### (.+?)\s*$", manual, re.M)
    assert titulo in subtitulos
    seccion = manual.split(f"### {titulo}\n", 1)[1].split("\n#", 1)[0]
    for dato in (
        "Microsoft Edge WebView2 Runtime",
        "developer.microsoft.com/microsoft-edge/webview2",
        "Evergreen Standalone Installer",
        "x64",
        "AVISO",
    ):
        assert dato in seccion, dato


def test_el_primer_arranque_dice_que_silice_abre_en_su_ventana() -> None:
    primer = _seccion(_leer("docs/manual_instalacion.md"), "Primer arranque")
    assert "Se abre una ventana minimizada (es el servidor" not in primer  # el texto de antes
    assert "y el navegador entra a" not in primer
    for dato in (
        "ventana de Sílice",
        "consola minimizada",
        "cerrar la ventana",
        "detiene Sílice",
        "WebView2",
        "navegador",
        "http://127.0.0.1:8501/app/",
        "trae al frente",
    ):
        assert dato in primer, dato


def test_el_manual_de_instalacion_explica_elegir_el_navegador() -> None:
    manual = _leer("docs/manual_instalacion.md")
    problemas = _seccion(manual, "Problemas frecuentes")
    for dato in (
        "[interfaz]",
        'abrir_en = "navegador"',
        r"%LOCALAPPDATA%\Silice\config\silice.toml",
        "AVISO",
    ):
        assert dato in problemas, dato
    assert "perfil_ventana" in manual  # dónde guarda la ventana el tamaño de letra y el zoom


def test_el_manual_tecnico_explica_sin_ventana_y_el_perfil() -> None:
    quince = _leer("docs/manual_tecnico.md").split("## 15.", 1)[1].split("\n## 16.", 1)[0]
    for dato in (
        "--sin-ventana",
        "--sin-navegador",
        "abrir_en",
        "operacion/ventana.py",
        "perfil_ventana",
        "private_mode",
        "PuenteCerrado",
        "traer_al_frente",
    ):
        assert dato in quince, dato


def test_los_manuales_no_tienen_retornos_de_carro_sueltos_ni_rutas_partidas() -> None:
    """Un retorno de carro escrito dentro de una ruta de Windows partió la ruta de los registros
    en dos líneas (árbitro, N4). Un CR que no precede a LF es un defecto; la ruta va entera."""
    for ruta in sorted((RAIZ / "docs").glob("manual_*.md")):
        crudo = ruta.read_bytes()
        assert re.findall(rb"\r(?!\n)", crudo) == [], ruta.name
        texto = crudo.decode("utf-8").replace("\r\n", "\n")
        assert not re.search(r"%[A-Z]+%\\[A-Za-z\\]*\n[a-z]", texto), ruta.name
    instalacion = _leer("docs/manual_instalacion.md")
    assert "%LOCALAPPDATA%\\Silice\\registros" in instalacion


def _trozo(texto: str, desde: str, hasta: str) -> str:
    """El trozo de `texto` entre el título `desde` y el título `hasta` (que no se incluye)."""
    return texto.split(desde, 1)[1].split(hasta, 1)[0]


def test_el_manual_de_usuario_no_dice_que_guardar_el_desglose_crea_version() -> None:
    """Anexo A.6: solo el desglose del desperdicio se guarda sin versión; el manual lo dice en las
    secciones que hablan de guardar (4.8, 6 y 6.2), no en cualquier parte."""
    manual = _leer("docs/manual_usuario.md")
    assert "Cada vez que guarda, nace una versión nueva." not in manual
    assert "y, si la edita y guarda, nace una versión nueva" not in manual
    guardar = _trozo(manual, "### 4.8 Guardar la versión", "### 4.9 ")
    assert "«Guardar ajuste de desperdicio…»" in guardar and "no crea versión" in guardar
    versiones = _trozo(manual, "## 6. Versiones y aprobación", "### 6.1 ")
    assert "sin crear versión" in versiones
    abrir = _trozo(manual, "### 6.2 ", "### 6.3 ")
    assert "sin versión nueva" in abrir
