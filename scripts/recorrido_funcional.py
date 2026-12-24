"""La capa del recorrido que HACE: el flujo de la empresa de hoy (libros ficticios, Revisar Excel) y
el modo funcional (BS-F): el servidor congelado, las filas de `recorrido_funcional.toml`, los pasos
y las esperas de cada pantalla (partida de `recorrido_ux_playwright.py` el 2026-12-09, lote 11 de
validacion, sin cambiar conducta). `recorrido_ux_playwright.py` la reexporta."""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from scripts.recorrido_marco import (
    NOMBRE_DE_INICIO,
    PAGINA_DE_LA_VISTA_GENERAL,
    _segmento_de_carpeta,
    camino_por_el_marco,
    hash_de,
    mapa_del_marco,
    obra_de_la_direccion,
    obra_para,
    pagina_de_entrada_de_la_obra,
    patron_de_hash,
    ruta_de_entrada,
    rutas_de_la_interfaz,
)
from scripts.recorrido_navegador import (
    ALTO,
    LIMITE_CARGA_MS,
    ROLES,
    Servidor,
    entrar,
    lanzar_navegador,
    puerto_libre,
    sembrar_datos,
)

RAIZ = Path(__file__).resolve().parents[1]

# --------------------------- flujo de la empresa de hoy ----------------------------------------


class Contador:
    """Cuenta lo que el flujo le exige a la persona."""

    def __init__(self) -> None:
        self.pasos: list[dict[str, Any]] = []

    def anotar(self, tipo: str, texto: str, **extra: Any) -> None:
        self.pasos.append({"n": len(self.pasos) + 1, "tipo": tipo, "texto": texto, **extra})

    def resumen(self) -> dict[str, Any]:
        tipos = [p["tipo"] for p in self.pasos]
        return {
            "clics": tipos.count("clic"),
            "archivos_elegidos": tipos.count("archivo"),
            "campos": tipos.count("campo"),
            "decisiones": tipos.count("decision"),
            "pantallas": len({p.get("pantalla") for p in self.pasos if p.get("pantalla")}),
            "pasos": self.pasos,
        }


def libros_ficticios(carpeta: Path) -> dict[str, Path]:
    from tests.fixtures.libros_empresa import libro_limpio

    carpeta.mkdir(parents=True, exist_ok=True)
    limpio = carpeta / "libro_plantilla_empresa_ficticio.xlsx"
    limpio.write_bytes(libro_limpio().datos)
    otros: dict[str, Path] = {"limpio": limpio}
    ajeno = RAIZ / "tests" / "fixtures" / "control" / "ob_s2.xlsx"
    if ajeno.exists():
        otros["ajeno_control"] = ajeno
    csv = carpeta / "presupuesto.csv"
    csv.write_text("codigo,descripcion,cantidad,precio\nP-1,Friso,10,5\n", encoding="utf-8")
    otros["csv"] = csv
    return otros


def aviso_visible(pagina: Any) -> str:
    textos = pagina.eval_on_selector_all(
        "[role=alert], .cds--inline-notification, .cds--actionable-notification",
        "els => els.map(e => e.innerText.replace(/\\s+/g, ' ').trim().slice(0, 300))",
    )
    return " | ".join(textos)


def flujo_libros(
    contexto: Any, base: str, libro: Path, capturas: Path, etiqueta: str, desde: str = "libros"
) -> dict[str, Any]:
    """Subir un libro y esperar la auditoría (desde el inicio de Auditoría o desde «Libro de la
    empresa»; `desde="inicio"` es el inicio del módulo)."""
    c = Contador()
    pagina = contexto.new_page()
    pagina.set_viewport_size({"width": 1366, "height": ALTO})
    red: list[str] = []
    pagina.on(
        "response",
        lambda r: (
            red.append(f"{r.status} {r.request.method} {r.url[:110]}") if r.status >= 400 else None
        ),
    )
    inicio = time.monotonic()
    pagina.goto(f"{base}/app/{hash_de('auditoria')}", wait_until="domcontentloaded")
    pagina.wait_for_selector("h1", timeout=LIMITE_CARGA_MS)
    c.anotar("pantalla", "Inicio de auditoría", pantalla="auditoria")
    c.anotar("decision", "soltar el Excel aquí o ir al área «Auditar» de la barra")
    if desde == "libros":
        enlace = pagina.locator(f"a[href$='{hash_de('libros')}']").first
        enlace.click()
        c.anotar("clic", "ir a «Libro de la empresa»", pantalla="libros")
        pagina.wait_for_selector("h1:has-text('Libro de la empresa')", timeout=LIMITE_CARGA_MS)
        pagina.wait_for_timeout(800)
        c.anotar("decision", "fecha de devolución (campo con valor por omisión)")
    entrada = pagina.locator("input[type=file]").first
    entrada.set_input_files(str(libro))
    c.anotar("archivo", f"elegir el libro ({libro.name})")
    if desde == "inicio":
        boton = pagina.get_by_role("button", name="Auditar por mi cuenta")
        if boton.count():
            c.anotar("decision", "«Auditar con recorrido guiado» o «Auditar por mi cuenta»")
            boton.click()
            c.anotar("clic", "«Auditar por mi cuenta»", pantalla="libros")
    t0 = time.monotonic()
    resultado = "sin resultado"
    for _ in range(80):
        pagina.wait_for_timeout(500)
        if pagina.locator("[role=alert]").count() or pagina.locator(".visor__cuerpo").count():
            break
    aviso = aviso_visible(pagina)
    if pagina.locator(".visor__cuerpo").count():
        resultado = "visor con hoja y hallazgos"
    elif aviso:
        resultado = "error: " + aviso
    pagina.wait_for_timeout(1500)
    nombre = capturas / f"flujo_{etiqueta}_libros.png"
    pagina.screenshot(path=str(nombre), full_page=True)
    if "visor con hoja" in resultado:
        c.anotar("clic", "leer hallazgos en la lista/hoja (sin informe accionable ni exportación)")
    salida = c.resumen()
    salida.update(
        {
            "etiqueta": etiqueta,
            "archivo": libro.name,
            "resultado": resultado,
            "hash_final": pagina.evaluate("location.hash"),
            "h1_final": pagina.locator("h1").all_inner_texts()[:2],
            "segundos_hasta_resultado": round(time.monotonic() - t0, 1),
            "segundos_totales": round(time.monotonic() - inicio, 1),
            "red": red[:6],
            "captura": nombre.name,
        }
    )
    pagina.close()
    return salida


def flujo_revisar_excel(
    contexto: Any, base: str, libro: Path, capturas: Path, etiqueta: str
) -> dict[str, Any]:
    """«Revisar un paquete» -> pestaña «Presupuesto en Excel» -> subir."""
    c = Contador()
    pagina = contexto.new_page()
    pagina.set_viewport_size({"width": 1366, "height": ALTO})
    inicio = time.monotonic()
    pagina.goto(f"{base}/app/{hash_de('revisar')}", wait_until="domcontentloaded")
    pagina.wait_for_selector("h1", timeout=LIMITE_CARGA_MS)
    c.anotar("pantalla", "Revisar un paquete", pantalla="revisar")
    c.anotar("decision", "entre «Paquete .silice» y «Presupuesto en Excel»")
    pagina.get_by_role("tab", name="Presupuesto en Excel").click()
    c.anotar("clic", "pestaña «Presupuesto en Excel»")
    pagina.wait_for_timeout(500)
    pagina.locator("#revisar-excel, input[type=file]").last.set_input_files(str(libro))
    c.anotar("archivo", f"elegir el presupuesto ({libro.name})")
    t0 = time.monotonic()
    for _ in range(60):
        pagina.wait_for_timeout(500)
        if pagina.locator("[role=alert]").count() or pagina.locator("table").count():
            break
    pagina.wait_for_timeout(800)
    aviso = aviso_visible(pagina)
    filas = pagina.locator("table tbody tr").count()
    resultado = ("error: " + aviso) if aviso else f"tabla de hallazgos con {filas} filas"
    nombre = capturas / f"flujo_{etiqueta}_revisar_excel.png"
    pagina.screenshot(path=str(nombre), full_page=True)
    salida = c.resumen()
    salida.update(
        {
            "etiqueta": etiqueta,
            "archivo": libro.name,
            "resultado": resultado,
            "segundos_hasta_resultado": round(time.monotonic() - t0, 1),
            "segundos_totales": round(time.monotonic() - inicio, 1),
            "captura": nombre.name,
        }
    )
    pagina.close()
    return salida


# --------------------------- modo funcional (BS-F) ----------------------------------------------
#
# Cada fila de `recorrido_funcional.toml` dice: la ruta, la cuenta que la usa, la carpeta de trabajo
# y el proyecto (si hacen falta), los pasos y lo que debe verse al final. Las filas se ejecutan en
# el orden del archivo, con UNA página por cuenta (el proyecto elegido vive en la memoria de la
# interfaz, RT-9): se navega cambiando `location.hash`, sin recargar.

ACCIONES_TOML = Path(__file__).with_name("recorrido_funcional.toml")
ACCIONES_ADMITIDAS = {"llenar", "elegir", "pulsar", "marcar", "subir", "ir", "esperar", "tecla"}
LIMITE_PASO_MS = 15_000
LIMITE_ESPERA_MS = 30_000


class ServidorCongelado(Servidor):
    """El mismo servidor, pero sirviendo una COPIA de `frontend-desktop/dist`: si otro proceso
    recompila la interfaz a mitad del recorrido, los trozos perezosos no desaparecen (404)."""

    def __init__(self, datos: Path, puerto: int, dist: Path) -> None:
        entorno = dict(os.environ)
        entorno["SILICE_DATOS"] = str(datos)
        entorno["SILICE_USUARIO"] = str(datos / "usuario")
        entorno.pop("SILICE_INSTALACION", None)
        arranque = (
            "import sys; from pathlib import Path; import api.interfaz as i; "
            "i.DIST = Path(sys.argv[1]); import uvicorn; "
            "uvicorn.run('api.main:app', host='127.0.0.1', port=int(sys.argv[2]), "
            "access_log=False)"
        )
        self.puerto = puerto
        self.proceso = subprocess.Popen(
            [sys.executable, "-c", arranque, str(dist), str(puerto)],
            cwd=RAIZ,
            env=entorno,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.url = f"http://127.0.0.1:{puerto}"


def congelar_interfaz(destino: Path) -> dict[str, str]:
    """Copia el `dist` compilado y devuelve de cuándo es (para la bitácora)."""
    origen = RAIZ / "frontend-desktop" / "dist"
    if not (origen / "index.html").exists():
        raise SystemExit("falta frontend-desktop/dist: corra «npm run build» en frontend-desktop")
    shutil.rmtree(destino, ignore_errors=True)
    shutil.copytree(origen, destino)
    momento = time.localtime((origen / "index.html").stat().st_mtime)
    return {"dist_compilado": time.strftime("%Y-%m-%d %H:%M:%S", momento)}


def cargar_filas_funcionales(ruta: Path) -> dict[str, list[dict[str, Any]]]:
    """Las filas de siembra y de pantalla, con una validación mínima del formato."""
    import tomllib

    datos = tomllib.loads(ruta.read_text(encoding="utf-8"))
    filas = {"siembra": datos.get("siembra", []), "pantalla": datos.get("pantalla", [])}
    for tipo, lista in filas.items():
        for n, fila in enumerate(lista, 1):
            for clave in ("ruta", "cuenta", "espera"):
                if clave not in fila:
                    raise ValueError(f"{tipo} {n}: falta «{clave}»")
            if fila["cuenta"] not in ROLES:
                raise ValueError(f"{tipo} {n}: cuenta desconocida «{fila['cuenta']}»")
            for paso in fila.get("pasos", []):
                if paso.get("accion") not in ACCIONES_ADMITIDAS:
                    raise ValueError(f"{tipo} {n}: acción no admitida {paso!r}")
    rutas = [f["ruta"] for f in filas["pantalla"]]
    for fila in filas["pantalla"]:
        for previa in fila.get("requiere", []):
            if previa not in rutas or rutas.index(previa) >= rutas.index(fila["ruta"]):
                raise ValueError(f"{fila['ruta']}: «requiere» {previa!r} no es una fila anterior")
    return filas


def seleccionar_pantallas(
    filas: list[dict[str, Any]], solo: list[str] | None
) -> tuple[list[dict[str, Any]], list[str]]:
    """Las filas de `--solo` (con espacios o con comas) más las que ellas `requiere`, en el orden
    del archivo. Un nombre que no es una fila, o quedarse sin filas, es un error (no un verde)."""
    if solo is None:
        return list(filas), []
    pedidas = [n.strip() for parte in solo for n in parte.split(",") if n.strip()]
    rutas = [f["ruta"] for f in filas]
    desconocidas = [n for n in pedidas if n not in rutas]
    if desconocidas:
        raise ValueError(
            f"--solo: no hay fila para {', '.join(desconocidas)}; las filas son: {', '.join(rutas)}"
        )
    if not pedidas:
        raise ValueError("--solo sin rutas: no quedaría ninguna fila que ejecutar")
    elegidas = set(pedidas)
    for fila in reversed(filas):  # las dependencias siempre son filas anteriores
        if fila["ruta"] in elegidas:
            elegidas.update(fila.get("requiere", []))
    agregadas = [r for r in rutas if r in elegidas and r not in pedidas]
    return [f for f in filas if f["ruta"] in elegidas], agregadas


def archivos_de_entrada(carpeta: Path) -> dict[str, Path]:
    """Los archivos ficticios que suben las filas (`archivo = "<clave>"`), todos de fixtures."""
    carpeta.mkdir(parents=True, exist_ok=True)
    archivos = {k: v for k, v in libros_ficticios(carpeta).items() if k == "limpio"}
    archivos["libro_limpio"] = archivos.pop("limpio")
    fijos = {
        # Tasa de referencia del BCV (archivo público de fixture; tests/fixtures/bcv/FUENTE.md)
        "bcv_tasa": RAIZ / "tests" / "fixtures" / "bcv" / "2_1_2c26_smc.xls",
        # Lista ficticia de la empresa del caso S1 (tests/fixtures/precios_empresa_s1.py)
        "precios_empresa_s1": RAIZ / "tests" / "fixtures" / "precios_empresa_s1.csv",
        # Muestras ficticias de las pruebas (tests/fixtures/actualizacion_uc02.py, caso_ti001.py)
        "lista_precios": RAIZ / "data" / "samples" / "precios" / "lista_2026-06-01.csv",
        "topologia_ti001": RAIZ / "data" / "samples" / "telecom" / "topologia_ti001.csv",
    }
    for clave, ruta in fijos.items():
        if ruta.exists():
            archivos[clave] = ruta
    return archivos


def _principal(pagina: Any) -> Any:
    """El contenido de la pantalla (sin la cabecera, que también tiene «Proyecto»)."""
    return pagina.locator("main").first


def _rellenable(donde: Any, rotulo: str) -> Any:
    """El campo con esa etiqueta exacta que se puede escribir (no su envoltorio de búsqueda)."""
    return donde.get_by_label(rotulo, exact=True).and_(
        donde.locator("input:not([type=file]), textarea, [contenteditable=true]")
    )


def elegir_opcion(campo: Any, opcion: str) -> str:
    """Elige en un `select` la opción cuyo valor o texto es `opcion` o, si no, la primera cuyo texto
    la contiene. Espera a que la opción exista (las listas llegan de la API)."""
    fin = time.monotonic() + LIMITE_PASO_MS / 1000
    while True:
        opciones = campo.evaluate(
            "s => [...s.options].map(o => ({v: o.value, t: o.textContent.trim(), d: o.disabled}))"
        )
        exacta = [o for o in opciones if not o["d"] and opcion in (o["v"], o["t"])]
        parcial = [o for o in opciones if not o["d"] and opcion.lower() in o["t"].lower()]
        elegida = (exacta or parcial or [None])[0]
        if elegida is not None:
            campo.select_option(value=elegida["v"], timeout=LIMITE_PASO_MS)
            return elegida["t"]
        if time.monotonic() > fin:
            raise RuntimeError(f"no hay opción «{opcion}» en {[o['t'] for o in opciones]}")
        time.sleep(0.3)


def ir_por_hash(pagina: Any, ruta: str) -> None:
    """A la pantalla `ruta` (su id) por su ruta canónica, sin recargar; espera a que la dirección
    sea la suya (la de la obra, si redirige) y a su h1."""
    pagina.evaluate("h => { location.hash = h; }", hash_de(ruta))
    pagina.wait_for_function(
        "p => new RegExp(p).test(location.hash) && document.querySelector('main h1') !== null",
        arg=patron_de_hash(ruta),
        timeout=LIMITE_CARGA_MS,
    )
    with contextlib.suppress(Exception):
        pagina.wait_for_load_state("networkidle", timeout=3000)


def esperar_ruta(pagina: Any, ruta: str) -> None:
    """Hasta que la dirección es la de la pantalla y su h1 (no el del esqueleto) está a la vista."""
    pagina.wait_for_function(
        "p => new RegExp(p).test(location.hash)"
        " && document.querySelector('main h1:not([data-esqueleto])') !== null",
        arg=patron_de_hash(ruta),
        timeout=LIMITE_CARGA_MS,
    )
    with contextlib.suppress(Exception):
        pagina.wait_for_load_state("networkidle", timeout=3000)


def _abrir_costos(lateral: Any) -> None:
    """«Costos y producción» de la barra lateral es plegable: se despliega si hace falta."""
    grupo = lateral.locator("nav.silice-marco-lateral__costos")
    boton = grupo.locator("button[aria-expanded]")
    if boton.count() and boton.first.get_attribute("aria-expanded") != "true":
        boton.first.click(timeout=LIMITE_PASO_MS)


def _enlace_de_la_obra(pagina: Any, obra: tuple[str | None, int]) -> Any:
    """La fila de la obra en la barra lateral (su enlace lleva a su sección de entrada)."""
    return pagina.locator(f'aside.silice-marco-lateral a[href="{ruta_de_entrada(obra)}"]').first


def ir_por_el_marco(pagina: Any, ruta: str, obra: tuple[str | None, int] | None = None) -> str:
    """Como una persona, por el marco de F6 (`camino_por_el_marco`): la obra en la barra lateral
    (la dada o, sin ella, la de la dirección actual), un espacio en «Costos y producción», la
    Cuenta con el botón de la persona y, después, cada pestaña en su barra. Devuelve el camino."""
    lateral = pagina.locator("aside.silice-marco-lateral")
    pasos: list[str] = []
    for paso in camino_por_el_marco(ruta):
        if paso["donde"] == "lateral" and paso["nombre"] == "obra":
            obra = obra or obra_de_la_direccion(pagina.evaluate("() => location.hash"))
            if obra is None:
                raise RuntimeError(f"«{ruta}» es de una obra y no hay obra elegida")
            enlace = _enlace_de_la_obra(pagina, obra)
            pasos.append(f"barra lateral › {enlace.inner_text(timeout=LIMITE_PASO_MS).strip()}")
            enlace.click(timeout=LIMITE_PASO_MS)
            pagina.wait_for_function(
                "p => location.hash.startsWith(p)",
                arg=f"#/obra/{_segmento_de_carpeta(obra[0])}/{obra[1]}/",
                timeout=LIMITE_CARGA_MS,
            )
        elif paso["donde"] == "lateral" and paso["nombre"] == NOMBRE_DE_INICIO:
            # Por su dirección: su nombre accesible suma lo pendiente («Inicio, 4 por hacer»).
            vista = "#" + mapa_del_marco()["vista_general"]
            lateral.locator(f'a[href="{vista}"]').first.click(timeout=LIMITE_PASO_MS)
            pasos.append(f"barra lateral › {paso['nombre']}")
        elif paso["donde"] == "lateral":
            _abrir_costos(lateral)
            lateral.get_by_role("link", name=paso["nombre"], exact=False).first.click(
                timeout=LIMITE_PASO_MS
            )
            pasos.append(f"barra lateral › {paso['nombre']}")
        elif paso["donde"] == "cuenta":
            pagina.locator("header.silice-marco-barra a.silice-cuenta__boton").click(
                timeout=LIMITE_PASO_MS
            )
            pasos.append("Cuenta")
        elif paso["donde"] == "portada":
            # El nombre de la obra en su barra: su nombre accesible es «<obra> Portada de la obra».
            _principal(pagina).get_by_role("link", name=paso["nombre"], exact=False).first.click(
                timeout=LIMITE_PASO_MS
            )
            pasos.append(f"barra de la obra › {paso['nombre']}")
        elif paso["donde"] == "menu":
            zona = _principal(pagina)
            zona.get_by_role("button", name=paso["menu"], exact=True).first.click(
                timeout=LIMITE_PASO_MS
            )
            pagina.get_by_role("menuitem", name=paso["nombre"], exact=True).first.click(
                timeout=LIMITE_PASO_MS
            )
            pasos.append(f"{paso['menu']} › {paso['nombre']}")
        else:
            barra = pagina.get_by_role("navigation", name=paso["barra"], exact=True)
            barra.get_by_role("link", name=paso["nombre"], exact=True).click(timeout=LIMITE_PASO_MS)
            pasos.append(f"{paso['barra']} › {paso['nombre']}")
        with contextlib.suppress(Exception):
            pagina.wait_for_load_state("networkidle", timeout=3000)
    esperar_ruta(pagina, ruta)
    return " / ".join(pasos)


def reponer_pagina(pagina: Any) -> None:
    """Recarga la página en su dirección (la sesión sigue: es una cookie) tras una fila fallida."""
    with contextlib.suppress(Exception):
        pagina.keyboard.press("Escape")
        pagina.reload(wait_until="domcontentloaded", timeout=LIMITE_CARGA_MS)
        pagina.wait_for_selector("main h1:not([data-esqueleto])", timeout=LIMITE_CARGA_MS)


def caso_de_la_sesion(pagina: Any) -> str | None:
    """La carpeta que la API tiene para esta sesión (no la que muestra la barra de arriba)."""
    return pagina.evaluate(
        "async () => { const r = await fetch('/v1/casos', {credentials: 'same-origin'});"
        " if (!r.ok) return null; const d = await r.json();"
        " return d && d.actual ? d.actual.nombre : null; }"
    )


def carpeta_mostrada_y_real(pagina: Any) -> dict[str, Any]:
    """Control del marco en cada fila: la carpeta que la barra de arriba MUESTRA («Carpeta activa:
    …», con el título que da el servidor) frente al título de la carpeta de la sesión
    (`GET /v1/obras/todas`, `carpeta_actual_titulo`). Sin lectura de obras no se compara."""
    texto = pagina.locator("header.silice-marco-barra .silice-marco-barra__carpeta").first
    mostrada = texto.inner_text(timeout=4000).removeprefix("Carpeta activa:").strip() or None
    real = pagina.evaluate(
        "async () => { const r = await fetch('/v1/obras/todas', {credentials: 'same-origin'});"
        " if (!r.ok) return null; const d = await r.json();"
        " return d ? d.carpeta_actual_titulo : null; }"
    )
    return {
        "carpeta_mostrada": mostrada,
        "carpeta_api": real,
        "carpeta_coincide": None if mostrada is None or real is None else mostrada == real,
    }


def elegir_contexto(
    pagina: Any, carpeta: str | None, proyecto: str | None
) -> tuple[str | None, int] | None:
    """La carpeta y la obra de la fila, por el marco: se entra en la obra desde la barra lateral
    (con `proyecto`, esa; sin él, la primera de la carpeta), lo que fija también su carpeta en la
    sesión. Quien no lee obras (el administrador) abre la carpeta en Cuenta › Carpetas. Devuelve la
    obra elegida (None si no hace falta ninguna). Se comprueba contra la API."""
    if not carpeta and not proyecto:
        return None
    # Por el canal de peticiones del contexto (la misma cookie): un 403 a quien no lee obras es
    # de la preparación, no de la pantalla, y no debe llegar a los escuchas de la fila.
    respuesta = pagina.request.get(pagina.url.split("/app/", 1)[0] + "/v1/obras/todas")
    obras = respuesta.json().get("obras", []) if respuesta.status == 200 else []
    elegida = obra_para(obras, carpeta, proyecto)
    if elegida is not None:
        obra = (elegida.get("carpeta"), int(elegida["obra_id"]))
        ir_por_hash(pagina, PAGINA_DE_LA_VISTA_GENERAL)
        _enlace_de_la_obra(pagina, obra).click(timeout=LIMITE_PASO_MS)
        esperar_ruta(pagina, pagina_de_entrada_de_la_obra())
    elif proyecto:
        raise RuntimeError(f"no hay obra «{proyecto}» en la carpeta «{carpeta}»")
    else:
        obra = None
        pagina.goto(pagina.url.split("#", 1)[0] + "#/cuenta/carpetas")
        nombre = (carpeta or "").removesuffix(".db")
        pagina.get_by_role("button", name=f"Abrir {nombre}", exact=True).click(
            timeout=LIMITE_PASO_MS
        )
    fin = time.monotonic() + LIMITE_PASO_MS / 1000
    while carpeta and caso_de_la_sesion(pagina) != carpeta:
        if time.monotonic() > fin:
            raise RuntimeError(f"la carpeta de la sesión no cambió a «{carpeta}»")
        pagina.wait_for_timeout(300)
    return obra


def _texto_principal(pagina: Any) -> str:
    try:
        return re.sub(r"\s+", " ", _principal(pagina).inner_text(timeout=2000))
    except Exception:
        return ""


def esperar_textos(pagina: Any, textos: list[str], limite_ms: int) -> list[str]:
    """Espera a que cada texto se vea en la pantalla; devuelve los que no aparecieron."""
    fin = time.monotonic() + limite_ms / 1000
    faltan = list(textos)
    while True:
        visible = _texto_principal(pagina)
        faltan = [t for t in textos if re.sub(r"\s+", " ", t) not in visible]
        if not faltan or time.monotonic() > fin:
            return faltan
        pagina.wait_for_timeout(400)


def esperar_ausentes(pagina: Any, textos: list[str], limite_ms: int) -> list[str]:
    """Espera a que ningún texto se vea (un filtro que sí filtra); devuelve los que siguen."""
    fin = time.monotonic() + limite_ms / 1000
    while True:
        visible = _texto_principal(pagina)
        siguen = [t for t in textos if re.sub(r"\s+", " ", t) in visible]
        if not siguen or time.monotonic() > fin:
            return siguen
        pagina.wait_for_timeout(400)


def ejecutar_paso(
    pagina: Any, paso: dict[str, Any], archivos: dict[str, Path], descargas: Path
) -> str:
    """Un paso de una fila; devuelve una línea para la bitácora. Falla con excepción."""
    accion = paso["accion"]
    zona = _principal(pagina)
    indice = int(paso.get("indice", 0))
    if accion == "ir":
        return "ir por el marco: " + ir_por_el_marco(pagina, paso["ruta"])
    if accion == "llenar":
        donde = pagina if paso.get("fuera") else zona
        valor = str(paso["valor"]).replace("{hoy}", time.strftime("%Y-%m-%d"))
        campo = _rellenable(donde, paso["rotulo"]).nth(indice)
        campo.fill(valor, timeout=LIMITE_PASO_MS)
        return f"llenar «{paso['rotulo']}» = {valor!r}"
    if accion == "elegir":
        donde = pagina if paso.get("fuera") else zona
        campo = donde.get_by_label(paso["rotulo"], exact=True).and_(donde.locator("select"))
        campo = campo.nth(indice)
        elegido = elegir_opcion(campo, str(paso["opcion"]))
        return f"elegir «{paso['rotulo']}» = {elegido!r}"
    if accion == "marcar":
        campo = zona.get_by_label(paso["rotulo"], exact=True).nth(indice)
        try:
            campo.check(timeout=4000)
        except Exception:
            zona.get_by_text(paso["rotulo"], exact=True).nth(indice).click(timeout=LIMITE_PASO_MS)
        return f"marcar «{paso['rotulo']}»"
    if accion == "pulsar":
        rol = paso.get("rol", "button")
        exacto = bool(paso.get("exacto", True))
        donde = pagina if paso.get("fuera") else zona
        boton = donde.get_by_role(rol, name=paso["nombre"], exact=exacto).nth(indice)
        if paso.get("descarga"):
            with pagina.expect_download(timeout=LIMITE_ESPERA_MS) as bajada:
                boton.click(timeout=LIMITE_PASO_MS)
            destino = descargas / bajada.value.suggested_filename
            bajada.value.save_as(str(destino))
            archivos[paso["descarga"]] = destino
            tamano = destino.stat().st_size
            return f"pulsar «{paso['nombre']}» -> descarga {destino.name} ({tamano} B)"
        boton.click(timeout=LIMITE_PASO_MS)
        return f"pulsar {rol} «{paso['nombre']}»"
    if accion == "subir":
        archivo = archivos.get(paso["archivo"])
        if archivo is None:
            raise RuntimeError(f"no hay «{paso['archivo']}» (¿falló la fila que lo genera?)")
        boton = zona.get_by_role("button", name=paso["zona"], exact=False).first
        with pagina.expect_file_chooser(timeout=LIMITE_PASO_MS) as elector:
            boton.click(timeout=LIMITE_PASO_MS)
        elector.value.set_files(str(archivo))
        return f"subir {archivo.name}"
    if accion == "esperar":
        faltan = esperar_textos(pagina, [paso["texto"]], int(paso.get("ms", LIMITE_ESPERA_MS)))
        if faltan:
            raise RuntimeError(f"no apareció «{paso['texto']}»")
        return f"esperar «{paso['texto']}»"
    if accion == "tecla":
        pagina.keyboard.press(paso["nombre"])
        return f"tecla {paso['nombre']}"
    raise ValueError(f"acción no admitida: {accion}")


def comprobar_espera(
    pagina: Any, espera: dict[str, Any], archivos: dict[str, Path]
) -> tuple[bool, str]:
    """El resultado visible de la fila: textos en pantalla y, si se pide, el archivo bajado."""
    textos = list(espera.get("textos", []))
    if "texto" in espera:
        textos.insert(0, espera["texto"])
    detalle: list[str] = []
    ok = True
    if textos:
        faltan = esperar_textos(pagina, textos, int(espera.get("ms", LIMITE_ESPERA_MS)))
        if faltan:
            ok = False
            detalle.append("no se ve: " + " | ".join(f"«{t}»" for t in faltan))
        else:
            detalle.append("se ve: " + " | ".join(f"«{t}»" for t in textos))
    ausentes = list(espera.get("ausentes", []))
    if ausentes:
        siguen = esperar_ausentes(pagina, ausentes, int(espera.get("ms_ausentes", 5000)))
        if siguen:
            ok = False
            detalle.append("todavía se ve: " + " | ".join(f"«{t}»" for t in siguen))
        else:
            detalle.append("ya no se ve: " + " | ".join(f"«{t}»" for t in ausentes))
    if espera.get("descarga"):
        archivo = archivos.get(espera["descarga"])
        if archivo is None or not archivo.exists() or archivo.stat().st_size == 0:
            ok = False
            detalle.append(f"no se descargó «{espera['descarga']}»")
        else:
            import hashlib

            huella = hashlib.sha256(archivo.read_bytes()).hexdigest()
            detalle.append(f"descargado {archivo.name} ({archivo.stat().st_size} B)")
            if espera.get("huella"):
                if huella in _texto_principal(pagina):
                    detalle.append(f"la huella en pantalla es la del archivo ({huella[:12]}…)")
                else:
                    ok = False
                    detalle.append(f"la huella del archivo ({huella[:12]}…) no está en pantalla")
    if not espera.get("admite_error"):
        errores = pagina.eval_on_selector_all(
            ".cds--inline-notification--error, .cds--actionable-notification--error,"
            " .cds--toast-notification--error",
            "els => els.filter(e => e.offsetParent !== null)"
            r".map(e => e.innerText.replace(/\s+/g, ' ').trim().slice(0, 300))",
        )
        if errores:
            ok = False
            detalle.append("aviso de error en pantalla: " + " | ".join(errores))
    return ok, "; ".join(detalle)


# Los diálogos del DOM al fallar una fila: dónde están y si se ven (un velo sin caja es un defecto).
DIALOGOS_JS = """() => [...document.querySelectorAll('[role=dialog], dialog')].map(d => {
  const r = d.getBoundingClientRect(), c = getComputedStyle(d);
  return {clase: d.className, caja: [r.x, r.y, r.width, r.height].map(Math.round),
          display: c.display, visibilidad: c.visibility, opacidad: c.opacity,
          ventana: [innerWidth, innerHeight]};
})"""


# El marco no desplaza la página: el documento mide la ventana y ni él ni el marco están desplazados
# (un marco movido por un `focus()` o un `scrollIntoView` esconde la barra lateral o el contenido
# arriba y deja una franja vacía abajo). `el_que_alarga` nombra lo más bajo que no es fijo.
MARCO_JS = """() => {
  const de = document.documentElement, marco = document.querySelector('.silice-marco');
  const caja = (s) => {
    const e = document.querySelector(s);
    return e ? Math.round(e.scrollTop) : null;
  };
  const masBajos = () => [...document.body.querySelectorAll('*')]
    .filter((e) => getComputedStyle(e).position !== 'fixed')
    .map((e) => ({e, abajo: Math.round(e.getBoundingClientRect().bottom + scrollY)}))
    .sort((a, b) => b.abajo - a.abajo).slice(0, 3)
    .map(({e, abajo}) => ({etiqueta: e.tagName, clase: String(e.className).slice(0, 80), abajo,
                           posicion: getComputedStyle(e).position}));
  return {documento_alto: de.scrollHeight, ventana_alto: innerHeight, scroll_y: Math.round(scrollY),
          marco_scroll: marco ? Math.round(marco.scrollTop) : null,
          lateral_scroll: caja('aside.silice-marco-lateral'), contenido_scroll: caja('#contenido'),
          el_que_alarga: de.scrollHeight <= innerHeight ? null : masBajos()};
}"""


def desborde_del_marco(marco: dict[str, Any] | None) -> str | None:
    """Dice si el marco se salió de la ventana (documento más alto que ella, o la página o el marco
    corridos), según `MARCO_JS`; `None` si está quieto o si no hay medida."""
    if not marco:
        return None
    alto, ventana = marco.get("documento_alto"), marco.get("ventana_alto")
    corridas = {
        "la página": marco.get("scroll_y"),
        "el marco": marco.get("marco_scroll"),
    }
    corrido = [f"{donde} {px} px" for donde, px in corridas.items() if px]
    if isinstance(alto, int) and isinstance(ventana, int) and alto > ventana + 1:
        corrido.insert(0, f"el documento mide {alto} px en una ventana de {ventana} px")
    if not corrido:
        return None
    return "el marco se salió de la ventana: " + "; ".join(corrido)


def ejecutar_fila(
    pagina: Any,
    fila: dict[str, Any],
    archivos: dict[str, Path],
    salida: Path,
    etiqueta: str,
) -> dict[str, Any]:
    consola: list[str] = []
    red: list[str] = []

    def al_consola(m: Any) -> None:
        if m.type == "error":
            consola.append(m.text[:200])

    def al_error(e: Any) -> None:
        consola.append(f"pageerror: {str(e)[:200]}")

    def al_responder(r: Any) -> None:
        if r.status >= 400:
            red.append(f"{r.status} {r.request.method} {r.url.split('127.0.0.1')[-1][:100]}")

    pagina.on("console", al_consola)
    pagina.on("pageerror", al_error)
    pagina.on("response", al_responder)
    resultado: dict[str, Any] = {
        "ruta": fila["ruta"],
        "cuenta": fila["cuenta"],
        "carpeta": fila.get("carpeta"),
        "proyecto": fila.get("proyecto"),
        "accion": fila.get("accion", ""),
        "pasos": [],
    }
    inicio = time.monotonic()
    try:
        obra = elegir_contexto(pagina, fila.get("carpeta"), fila.get("proyecto"))
        resultado["camino"] = ir_por_el_marco(pagina, fila["ruta"], obra)
        for paso in fila.get("pasos", []):
            resultado["pasos"].append(ejecutar_paso(pagina, paso, archivos, salida / "descargas"))
        ok, detalle = comprobar_espera(pagina, fila["espera"], archivos)
        resultado["paso"] = ok
        resultado["salida"] = detalle
    except Exception as error:
        resultado["paso"] = False
        resultado["salida"] = f"error en el paso {len(resultado['pasos']) + 1}: {str(error)[:1500]}"
    resultado["segundos"] = round(time.monotonic() - inicio, 1)
    # Lo que anotó la página antes del control de la carpeta: ese control pide `/v1/obras/todas`
    # por su cuenta (403 a quien no lee obras) y su fallo no es de la pantalla.
    resultado["consola"] = consola[:6]
    resultado["red"] = red[:6]
    with contextlib.suppress(Exception):
        resultado.update(carpeta_mostrada_y_real(pagina))
    resultado["avisos"] = aviso_visible(pagina)[:600]
    with contextlib.suppress(Exception):
        resultado["marco"] = pagina.evaluate(MARCO_JS)
    desborde = desborde_del_marco(resultado.get("marco"))
    if desborde:
        resultado["paso"] = False
        resultado["salida"] = f"{resultado['salida']} | {desborde}"
    if not resultado["paso"]:
        with contextlib.suppress(Exception):
            resultado["dialogos"] = pagina.evaluate(DIALOGOS_JS)
    captura = salida / "capturas" / f"{etiqueta}.png"
    with contextlib.suppress(Exception):
        pagina.screenshot(path=str(captura), full_page=True)
        resultado["captura"] = captura.name
    if not resultado["paso"]:
        with contextlib.suppress(Exception):
            (salida / "arbol" / f"{etiqueta}.txt").write_text(
                _principal(pagina).aria_snapshot(timeout=5000), encoding="utf-8"
            )
            resultado["arbol"] = f"{etiqueta}.txt"
    pagina.remove_listener("console", al_consola)
    pagina.remove_listener("pageerror", al_error)
    pagina.remove_listener("response", al_responder)
    return resultado


def main_funcional(salida: Path, acciones: Path, solo: list[str] | None, alto: int = ALTO) -> int:
    """Siembra, ejecuta las filas en orden y escribe `funcional.json`; 1 si alguna falla."""
    filas = cargar_filas_funcionales(acciones)
    try:
        pantallas, agregadas = seleccionar_pantallas(filas["pantalla"], solo)
    except ValueError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if agregadas:
        print(f"--solo: se agregan las filas que se requieren: {', '.join(agregadas)}")
    for sub in ("capturas", "arbol", "descargas"):
        (salida / sub).mkdir(parents=True, exist_ok=True)
    rutas = [r["id"] for r in rutas_de_la_interfaz()]
    sin_fila = [r for r in rutas if r not in {f["ruta"] for f in filas["pantalla"]}]
    archivos = archivos_de_entrada(salida / "entradas")
    temporal = Path(tempfile.mkdtemp(prefix="datos_funcional_", dir=salida))
    claves = sembrar_datos(temporal)
    compilado = congelar_interfaz(temporal / "dist")
    servidor = ServidorCongelado(temporal, puerto_libre(), temporal / "dist")
    informe: dict[str, Any] = {
        "base": servidor.url,
        **compilado,
        "rutas_de_la_interfaz": len(rutas),
        "sin_fila": sin_fila,
        "solo": solo,
        "alto": alto,
        "agregadas_por_requiere": agregadas,
        "siembra": [],
        "pantallas": [],
    }
    try:
        servidor.esperar()
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            navegador = lanzar_navegador(p)
            paginas: dict[str, Any] = {}
            try:

                def pagina_de(cuenta: str) -> Any:
                    if cuenta not in paginas:
                        contexto = navegador.new_context(
                            viewport={"width": 1366, "height": alto}, accept_downloads=True
                        )
                        pagina = contexto.new_page()
                        pagina.set_default_timeout(LIMITE_PASO_MS)
                        entrar(pagina, servidor.url, cuenta, claves[cuenta])
                        paginas[cuenta] = pagina
                    return paginas[cuenta]

                # Una fila que falla puede dejar su página a medias (un diálogo abierto, un velo
                # encima): antes de la siguiente fila de esa cuenta se recarga en su dirección, para
                # que un defecto no tumbe en cascada las filas que no tienen que ver con él.
                fallo_en: set[str] = set()

                def ejecutar(fila: dict[str, Any], etiqueta: str) -> dict[str, Any]:
                    pagina = pagina_de(fila["cuenta"])
                    if fila["cuenta"] in fallo_en:
                        reponer_pagina(pagina)
                    r = ejecutar_fila(pagina, fila, archivos, salida, etiqueta)
                    if r["paso"]:
                        fallo_en.discard(fila["cuenta"])
                    else:
                        fallo_en.add(fila["cuenta"])
                    return r

                for n, fila in enumerate(filas["siembra"], 1):
                    r = ejecutar(fila, f"siembra{n:02}")
                    informe["siembra"].append(r)
                    print(f"siembra {n:2} {fila['ruta']:15} {'ok' if r['paso'] else 'FALLA'}")
                for n, fila in enumerate(pantallas, 1):
                    etiqueta = f"{n:02}_{fila['ruta']}"
                    r = ejecutar(fila, etiqueta)
                    informe["pantallas"].append(r)
                    print(
                        f"{n:2} {fila['ruta']:15} {fila['cuenta']:5} "
                        f"{'PASA ' if r['paso'] else 'FALLA'} {r['salida'][:150]}"
                    )
            finally:
                for pagina in paginas.values():
                    with contextlib.suppress(Exception):
                        pagina.context.close()
                navegador.close()
    finally:
        servidor.cerrar()
        for _ in range(10):  # Windows suelta las bases un momento después de cerrar el servidor
            shutil.rmtree(temporal, ignore_errors=True)
            if not temporal.exists():
                break
            time.sleep(1)
    informe["resumen"] = {
        "filas": len(informe["pantallas"]),
        "pasan": sum(1 for r in informe["pantallas"] if r["paso"]),
        "fallan": [r["ruta"] for r in informe["pantallas"] if not r["paso"]],
        "siembra_fallida": [r["ruta"] for r in informe["siembra"] if not r["paso"]],
        "carpeta_mostrada_distinta": [
            f"{r['ruta']} ({r['cuenta']}): muestra {r.get('carpeta_mostrada')!r}, "
            f"la sesión usa {r.get('carpeta_api')!r}"
            for r in informe["pantallas"]
            if r.get("carpeta_coincide") is False
        ],
        "sin_fila": sin_fila,
    }
    (salida / "funcional.json").write_text(
        json.dumps(informe, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(informe["resumen"], indent=2, ensure_ascii=False))
    resumen = informe["resumen"]
    return 0 if not (resumen["fallan"] or resumen["siembra_fallida"] or sin_fila) else 1
