"""La capa del recorrido que MIDE: la pantalla cargada (medidas, axe, captura, barras, controles),
la oferta del marco, los umbrales de las barras por lugar y el visor de la hoja (partida de
`recorrido_ux_playwright.py` el 2026-12-09, lote 11 de validacion, sin cambiar conducta).
`recorrido_ux_playwright.py` la reexporta."""

from __future__ import annotations

import contextlib
import re
import time
from pathlib import Path
from typing import Any

from scripts.recorrido_carga import (
    CONTROLES_JS,
    anotar_carga,
    sin_nombre,
)
from scripts.recorrido_funcional import (
    LIMITE_ESPERA_MS,
    ir_por_hash,
)
from scripts.recorrido_marco import (
    PAGINA_DE_LA_VISTA_GENERAL,
    es_de_la_obra,
    hash_de,
    obra_de_la_direccion,
    pagina_de_la_ruta,
    patron_de_hash,
    ruta_de_entrada,
    umbral_medido,
)
from scripts.recorrido_navegador import (
    ALTO,
    BARRAS_JS,
    COLUMNA_JS,
    LIMITE_CARGA_MS,
    MEDIR_JS,
    _escuchar,
    _ir_y_esperar,
    api_del_contexto,
    entrar,
    fijar_letra,
)


def _medir_cargada(pagina: Any, fila: dict[str, Any], axe: str | None, captura: Path) -> None:
    """Medidas, axe, captura, barras y controles de una pantalla ya cargada."""
    fila.update(pagina.evaluate(MEDIR_JS))
    if axe:
        try:
            pagina.evaluate(axe)
            fila["axe"] = pagina.evaluate(
                "async () => (await axe.run(document, "
                "{runOnly: ['wcag2a','wcag2aa','wcag21a','wcag21aa']}))"
                ".violations.map(v => ({id: v.id, impacto: v.impact, nodos: v.nodes.length,"
                " objetivos: v.nodes.slice(0, 3).map(n => n.target.join(' '))}))"
            )
        except Exception as error:
            fila["axe_error"] = str(error)[:150]
    pagina.screenshot(path=str(captura), full_page=True)
    fila["captura"] = captura.name
    fila["barras"] = pagina.evaluate(BARRAS_JS)
    fila["controles"] = pagina.evaluate(CONTROLES_JS)
    fila["sin_nombre"] = sin_nombre(fila["controles"])


def oferta_del_marco(contexto: Any, base: str, obra: tuple[str | None, int] | None) -> set[str]:
    """Las pantallas que el marco ofrece a la sesión de este contexto, leídas como las encuentra
    una persona: los enlaces de la barra lateral y de la barra de arriba; dentro de la obra, sus
    secciones y las vistas de cada una; en cada espacio y en la Cuenta, sus pestañas."""
    pagina = contexto.new_page()
    pagina.set_viewport_size({"width": 1920, "height": ALTO})
    ids: set[str] = set()

    def leer(hash_: str) -> list[str]:
        pagina.goto(f"{base}/app/{hash_}", wait_until="domcontentloaded")
        with contextlib.suppress(Exception):
            pagina.wait_for_selector("main h1", timeout=LIMITE_CARGA_MS)
        # La barra de la obra (C4) va en `div.silice-barra-obra`: sus herramientas y opciones.
        hrefs = pagina.eval_on_selector_all(
            "aside.silice-marco-lateral a[href], header.silice-marco-barra a[href],"
            " nav.silice-barra-espacio a[href], div.silice-barra-obra a[href]",
            "els => els.map(a => a.getAttribute('href') || '')",
        )
        return [h for h in hrefs if h]

    vistos: set[str] = set()
    pendientes = [hash_de(PAGINA_DE_LA_VISTA_GENERAL)]
    if obra is not None:
        pendientes.append(ruta_de_entrada(obra))
    pendientes.append("#/cuenta/preferencias")
    pendientes += ["#/produccion", "#/auditoria", "#/precios"]
    try:
        while pendientes:
            hash_ = pendientes.pop(0)
            if hash_ in vistos:
                continue
            vistos.add(hash_)
            for href in leer(hash_):
                id_ = pagina_de_la_ruta(href)
                if id_ is None:
                    continue
                ids.add(id_)
                # Las secciones de la obra elegida se abren para leer sus vistas.
                destino = href if href.startswith("#") else "#" + href.split("#", 1)[-1]
                if obra is not None and obra_de_la_direccion(destino) == obra:
                    pendientes.append(destino.split("?", 1)[0])
    finally:
        pagina.close()
    return ids


def obras_de_la_siembra(contexto: Any, base: str) -> list[dict[str, Any]]:
    """`GET /v1/obras/todas` con la sesión de este contexto (vacía si la cuenta no lee obras)."""
    r = api_del_contexto(contexto, base, "GET", "/v1/obras/todas")
    if r["estado"] != 200 or not isinstance(r["datos"], dict):
        return []
    return list(r["datos"].get("obras", []))


def obra_del_recorrido(obras: list[dict[str, Any]]) -> tuple[str | None, int] | None:
    """La obra con que se miden las pantallas de la obra: la de nombre más largo (la que más
    aprieta la cabecera de la obra y la barra lateral)."""
    if not obras:
        return None
    larga = max(obras, key=lambda o: len(str(o.get("obra", ""))))
    return (larga.get("carpeta"), int(larga["obra_id"]))


def medir_pantalla(
    contexto: Any,
    base: str,
    ruta: dict[str, Any],
    ancho: int,
    rol: str,
    capturas: Path,
    axe: str | None,
    oferta: set[str],
    letra: str,
    obra: tuple[str | None, int] | None,
    medir_carga: bool = False,
) -> dict[str, Any]:
    pagina = contexto.new_page()
    pagina.set_viewport_size({"width": ancho, "height": ALTO})
    fijar_letra(pagina, letra)
    consola: list[str] = []
    red: list[str] = []
    _escuchar(pagina, consola, red)
    fila: dict[str, Any] = {
        "rol": rol,
        "ancho": ancho,
        "letra": letra,
        "id": ruta["id"],
        "titulo": ruta["titulo"],
        "accion": ruta["accion"],
        "modulo": ruta.get("modulo"),
        "ofrecida": ruta["id"] in oferta,
        "obra": list(obra) if obra and es_de_la_obra(ruta["id"]) else None,
    }
    if medir_carga:
        fila["carga"] = None  # pedida; queda en None si la pantalla no llega a medirse
    try:
        inicio = time.monotonic()
        destino = hash_de(ruta["id"], obra if es_de_la_obra(ruta["id"]) else None)
        pagina.goto(f"{base}/app/{destino}", wait_until="domcontentloaded")
        try:
            # Una pantalla que el marco no ofrece al rol se espera poco: no es un error de carga.
            espera = LIMITE_CARGA_MS if fila["ofrecida"] else 3000
            pagina.wait_for_selector("main h1:not([data-esqueleto])", timeout=espera)
            fila["ms_hasta_h1"] = round((time.monotonic() - inicio) * 1000)
        except Exception:
            fila["ms_hasta_h1"] = None
        with contextlib.suppress(Exception):
            pagina.wait_for_load_state("networkidle", timeout=3000)
        fila["ms_hasta_reposo"] = round((time.monotonic() - inicio) * 1000)
        anotar_carga(pagina, fila)
        captura = capturas / f"{rol}_{ancho}_{letra}_{ruta['id']}.png"
        _medir_cargada(pagina, fila, axe, captura)
    except Exception as error:
        fila["error"] = str(error)[:300]
    fila["consola"] = consola[:8]
    fila["red"] = red[:8]
    pagina.close()
    return fila


def medir_con_recorrido(
    contexto: Any,
    base: str,
    libro: Path,
    ancho: int,
    rol: str,
    capturas: Path,
    axe: str | None,
    letra: str,
) -> list[dict[str, Any]]:
    """Auditoría → libro → «Más opciones» › «Auditar con recorrido guiado»: mide Libro con el
    recorrido en curso y vuelve al inicio sin recargar (vive en la memoria de la interfaz)."""
    pagina = contexto.new_page()
    pagina.set_viewport_size({"width": ancho, "height": ALTO})
    fijar_letra(pagina, letra)
    consola: list[str] = []
    red: list[str] = []
    _escuchar(pagina, consola, red)
    filas: list[dict[str, Any]] = []
    base_fila = {"rol": rol, "ancho": ancho, "letra": letra, "recorrido": True, "ofrecida": True}
    try:
        pagina.goto(f"{base}/app/{hash_de('auditoria')}", wait_until="domcontentloaded")
        pagina.wait_for_selector("main h1", timeout=LIMITE_CARGA_MS)
        pagina.locator("main input[type=file]").first.set_input_files(str(libro))
        pagina.locator("main details summary", has_text="Más opciones").click()
        pagina.get_by_role("button", name="Auditar con recorrido guiado").click()
        pagina.wait_for_function(
            "p => new RegExp(p).test(location.hash) && document.querySelector('main h1') !== null",
            arg=patron_de_hash("libros"),
            timeout=LIMITE_CARGA_MS,
        )
        for _ in range(80):
            if pagina.locator("[role=alert]").count() or pagina.locator(".visor__cuerpo").count():
                break
            pagina.wait_for_timeout(500)
        for id_ in ("libros", "auditoria"):
            if id_ == "auditoria":
                ir_por_hash(pagina, "auditoria")
            pagina.wait_for_timeout(500)
            antes_consola, antes_red = len(consola), len(red)
            fila: dict[str, Any] = {**base_fila, "id": id_}
            try:
                captura = capturas / f"{rol}_{ancho}_{letra}_recorrido_{id_}.png"
                _medir_cargada(pagina, fila, axe, captura)
                fila.update(pagina.evaluate(COLUMNA_JS))
            except Exception as error:
                fila["error"] = str(error)[:300]
            fila["consola"] = consola[antes_consola:][:8]
            fila["red"] = red[antes_red:][:8]
            filas.append(fila)
    except Exception as error:
        filas.append(
            {**base_fila, "id": "libros", "error": str(error)[:300], "consola": consola[:8]}
            | {"red": red[:8]}
        )
    pagina.close()
    return filas


# --------------------------- umbrales de las barras ----------------------------------------------

# Un nombre de cuenta ficticio más largo que el tope de `.silice-cuenta__nombre`: el umbral cuenta
# con la cuenta de nombre más largo posible, no con «Ana».
CUENTA_LARGA_JS = """() => document.querySelectorAll('.silice-cuenta__nombre').forEach(e => {
  e.textContent = 'Persona Ficticia de Nombre Muy Largo para Medir'; })"""
# Por qué las barras no caben (vacío si caben): las de `BARRAS_JS`, después de dos cuadros.
CABE_JS = (
    """async () => {
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  const barras = ("""
    + BARRAS_JS
    + """)();
  const motivos = [];
  for (const b of barras) {
    if (b.desborda) motivos.push('barra «' + b.barra + '» desborda');
    for (const f of b.fuera) motivos.push('barra «' + b.barra + '»: ' + f + ' fuera de la ventana');
    for (const r of b.recortes) motivos.push(r);
  }
  return motivos;
}"""
)
# El marco se diseña desde 1056 px (DESIGN.md): por debajo no se mide ni se fija umbral.
UMBRAL_MINIMO = 1055.98


def motivos_por_espacio(motivos: list[str], de_fondo: list[str]) -> list[str]:
    """Los motivos de corte que se deben a la falta de ancho: un texto que sale recortado también
    en la ventana más ancha no lo arregla ningún umbral (es un defecto de su componente) y no
    cuenta para medirlo."""

    def clave(motivo: str) -> str:
        return motivo.split("»", 1)[0] if motivo.startswith("«") else motivo

    fijos = {clave(m) for m in de_fondo}
    return [m for m in motivos if clave(m) not in fijos]


# Anchos donde cambian las consultas de la interfaz (texto de la obra y la cuenta, navegación de
# Carbon): se miden siempre, para que un hueco entre dos pasos del barrido no se pierda.
BORDES_DE_CONSULTA = (1366, 1365, 1056, 1055)


def barrido(cabe: Any, desde: int, hasta: int, paso: int) -> dict[int, bool]:
    """Si la barra cabe, medido de `hasta` hacia abajo de `paso` en `paso` px hasta el primer ancho
    en que no cabe; entre ese y el anterior se afina de 1 en 1 (el mayor que no cabe es el que
    fija el umbral; lo de debajo no lo cambia). Se miden también `desde` y los bordes de las
    consultas por encima del corte."""
    caben: dict[int, bool] = {}
    ancho = hasta
    while True:
        caben[ancho] = cabe(ancho)
        if not caben[ancho]:
            for fino in range(min(ancho + paso - 1, hasta), ancho, -1):
                if fino not in caben:
                    caben[fino] = cabe(fino)
                if not caben[fino]:
                    break
            break
        if ancho == desde:
            break
        ancho = max(ancho - paso, desde)
    corte = max((a for a, si in caben.items() if not si), default=desde - 1)
    for borde in BORDES_DE_CONSULTA:
        if corte < borde <= hasta and borde >= desde and borde not in caben:
            caben[borde] = cabe(borde)
    # Si un borde no cabe, se afina también por encima de él, hasta el ancho medido siguiente.
    nuevo = max((a for a, si in caben.items() if not si), default=desde - 1)
    if nuevo > corte:
        siguiente = min((a for a in caben if a > nuevo), default=nuevo + 1)
        for fino in range(siguiente - 1, nuevo, -1):
            caben[fino] = cabe(fino)
            if not caben[fino]:
                break
    return caben


def medir_umbral(pagina: Any, desde: int = 1000, hasta: int = 3000) -> dict[str, Any]:
    """El menor ancho desde el que las barras caben en todos los anchos (`barrido` de 8 en 8 px y
    afinado de 1 en 1). Lo que sale cortado ya en `hasta` se anota aparte y no cuenta."""
    pagina.set_viewport_size({"width": hasta, "height": ALTO})
    de_fondo = pagina.evaluate(CABE_JS)
    motivos: dict[int, list[str]] = {}

    def cabe(ancho: int) -> bool:
        pagina.set_viewport_size({"width": ancho, "height": ALTO})
        motivos[ancho] = motivos_por_espacio(pagina.evaluate(CABE_JS), de_fondo)
        return not motivos[ancho]

    umbral = umbral_medido(barrido(cabe, desde, hasta, 8))
    cabe_desde = None if umbral is None else round(umbral + 0.02)
    no_cabe = (
        None if cabe_desde is None else max((a for a in motivos if a < cabe_desde), default=None)
    )
    return {
        "umbral": umbral,
        "cabe_desde": cabe_desde,
        "motivos_justo_debajo": motivos.get(no_cabe, []) if no_cabe else [],
        "cortado_a_cualquier_ancho": de_fondo,
    }


# Dónde se mide el umbral: la obra en una subvista de Control de obra (cabecera de la obra, nueve
# secciones y tres vistas), cada espacio de la empresa y la Cuenta (seis secciones).
LUGARES_DE_UMBRAL = ("obra", "produccion", "auditoria", "precios", "cuenta")


def _hash_del_lugar(lugar: str, obra: tuple[str | None, int] | None) -> str | None:
    if lugar == "obra":
        return None if obra is None else hash_de("reajuste", obra)
    if lugar == "cuenta":
        return "#/cuenta/preferencias"
    return f"#/{lugar}"


def medir_umbrales(
    navegador: Any,
    base: str,
    claves: dict[str, str],
    roles: list[str],
    letras: list[str],
    capturas: Path,
) -> dict[str, Any]:
    """Por rol, lugar y letra: el menor ancho en que la barra de arriba y las barras de pestañas
    caben, con la obra de nombre más largo de la siembra y la cuenta de nombre más largo."""
    medidas: list[dict[str, Any]] = []
    for rol in roles:
        contexto = navegador.new_context(viewport={"width": 1366, "height": ALTO})
        pagina = contexto.new_page()
        entrar(pagina, base, rol, claves[rol])
        pagina.close()
        obra = obra_del_recorrido(obras_de_la_siembra(contexto, base))
        for lugar in LUGARES_DE_UMBRAL:
            hash_ = _hash_del_lugar(lugar, obra)
            if hash_ is None:
                continue
            for letra in letras:
                pagina = contexto.new_page()
                fijar_letra(pagina, letra)
                pagina.set_viewport_size({"width": 3000, "height": ALTO})
                fila: dict[str, Any] = {"rol": rol, "lugar": lugar, "letra": letra, "hash": hash_}
                try:
                    pagina.goto(f"{base}/app/{hash_}", wait_until="domcontentloaded")
                    pagina.wait_for_selector(
                        "main h1:not([data-esqueleto])", timeout=LIMITE_CARGA_MS
                    )
                    with contextlib.suppress(Exception):
                        pagina.wait_for_load_state("networkidle", timeout=4000)
                    fila["tal_cual"] = medir_umbral(pagina)
                    pagina.evaluate(CUENTA_LARGA_JS)
                    fila["cuenta_larga"] = medir_umbral(pagina)
                    fila["umbral"] = umbral_de_la_fila(
                        [fila[m]["umbral"] for m in ("tal_cual", "cuenta_larga")]
                    )
                    fila["cabe_desde"] = (
                        None if fila["umbral"] is None else round(fila["umbral"] + 0.02)
                    )
                    if fila["cabe_desde"]:
                        pagina.set_viewport_size({"width": fila["cabe_desde"], "height": ALTO})
                        pagina.screenshot(path=str(capturas / f"umbral_{rol}_{lugar}_{letra}.png"))
                except Exception as error:
                    fila["error"] = str(error)[:300]
                pagina.close()
                medidas.append(fila)
                print(
                    f"umbral {rol:5} {lugar:10} {letra:10} cabe desde {fila.get('cabe_desde')} "
                    f"{fila.get('error', '')}"
                )
        contexto.close()
    return {
        "medidas": medidas,
        "umbrales": umbrales_por_lugar(medidas),
        "sin_medir": umbrales_sin_medir(medidas),
    }


def umbrales_por_lugar(medidas: list[dict[str, Any]]) -> dict[str, dict[str, float | None]]:
    """Por lugar y letra, el umbral más exigente de los medidos (roles), nunca por debajo de
    1055,98 px. Una medida sin umbral o con error deja la casilla en `None` (sin umbral): no se
    descarta en silencio (`umbrales_sin_medir` dice cuál y por qué)."""
    grupos: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for m in medidas:
        grupos.setdefault((m["lugar"], m["letra"]), []).append(m)
    salida: dict[str, dict[str, float | None]] = {}
    for (lugar, letra), grupo in grupos.items():
        umbral = umbral_de_la_fila([None if "error" in m else m.get("umbral") for m in grupo])
        salida.setdefault(lugar, {})[letra] = None if umbral is None else max(umbral, UMBRAL_MINIMO)
    return salida


def umbrales_sin_medir(medidas: list[dict[str, Any]]) -> list[str]:
    """Las medidas que dejan su casilla sin umbral, con su causa."""
    salida = []
    for m in medidas:
        cabeza = f"{m['lugar']} {m['letra']} ({m['rol']})"
        if "error" in m:
            salida.append(f"{cabeza}: error {m['error']}")
        elif m.get("umbral") is None:
            salida.append(f"{cabeza}: no cabe ni en la ventana más ancha")
    return salida


def umbral_de_la_fila(umbrales: list[float | None]) -> float | None:
    """El más exigente de las medidas de una misma pantalla; si una no tiene umbral (no cabe ni
    en la ventana más ancha), la fila tampoco."""
    if not umbrales or any(u is None for u in umbrales):
        return None
    return max(u for u in umbrales if u is not None)


LIENZO_JS = """() => {
  const de = document.documentElement;
  const lienzos = [...document.querySelectorAll('.visor__hoja canvas')]
    .map(c => c.getBoundingClientRect()).filter(r => r.width > 0 && r.height > 0);
  const mayor = lienzos.sort((a, b) => b.width * b.height - a.width * a.height)[0];
  const hoja = document.querySelector('.visor__hoja');
  const rh = hoja ? hoja.getBoundingClientRect() : null;
  return {
    lienzo: mayor ? { ancho: Math.round(mayor.width), alto: Math.round(mayor.height),
      caja: [mayor.left, mayor.top, mayor.right, mayor.bottom].map(Math.round) } : null,
    hoja: rh ? [rh.left, rh.top, rh.right, rh.bottom].map(Math.round) : null,
    scroll_x: de.scrollWidth > de.clientWidth,
    scroll_y: de.scrollHeight > de.clientHeight,
    alto_documento: de.scrollHeight,
  };
}"""


def _axe_ids(pagina: Any, axe: str | None) -> list[str] | None:
    if not axe:
        return None
    pagina.evaluate(axe)
    return pagina.evaluate(
        "async () => (await axe.run(document, "
        "{runOnly: ['wcag2a','wcag2aa','wcag21a','wcag21aa']})).violations.map(v => v.id)"
    )


def _esperar_visor(pagina: Any) -> None:
    pagina.locator(".visor__cuerpo").wait_for(timeout=LIMITE_ESPERA_MS)
    pagina.locator(".visor__hoja canvas").first.wait_for(timeout=LIMITE_ESPERA_MS)
    pagina.wait_for_timeout(1200)


def medir_visor(
    contexto: Any,
    base: str,
    libro: Path,
    ancho: int,
    letra: str,
    rol: str,
    capturas: Path,
    axe: str | None,
) -> dict[str, Any]:
    pagina = contexto.new_page()
    pagina.set_viewport_size({"width": ancho, "height": ALTO})
    fijar_letra(pagina, letra)
    errores: list[str] = []
    avisos: list[str] = []
    # En qué momento del recorrido llega cada error o aviso (abrir, otra hoja, salir 1, volver 1…).
    fase = ["abrir"]
    pagina.on("pageerror", lambda e: errores.append(f"[{fase[0]}] pageerror: {str(e)[:200]}"))
    pagina.on(
        "console",
        lambda m: (
            errores.append(f"[{fase[0]}] {m.text[:200]}")
            if m.type == "error"
            else avisos.append(f"[{fase[0]}] {m.text[:200]}")
            if m.type == "warning"
            else None
        ),
    )
    fila: dict[str, Any] = {"rol": rol, "ancho": ancho, "letra": letra, "vueltas": 0}
    prefijo = capturas / f"visor_{rol}_{ancho}_{letra}"
    try:
        _ir_y_esperar(pagina, base, "libros")
        pagina.locator("main input[type=file]").first.set_input_files(str(libro))
        _esperar_visor(pagina)
        fila.update(pagina.evaluate(LIENZO_JS))
        fila["axe_libro"] = _axe_ids(pagina, axe)
        pagina.screenshot(path=f"{prefijo}_hoja1.png")
        pestanas = pagina.get_by_role("tablist", name="Hojas del libro").get_by_role("tab")
        fila["hojas"] = pestanas.count()
        if fila["hojas"] > 1:
            fase[0] = "otra hoja"
            pestanas.nth(1).click()
            pagina.wait_for_timeout(1200)
            fila["axe_segunda_hoja"] = _axe_ids(pagina, axe)
            fila["segunda_hoja"] = pagina.evaluate(LIENZO_JS)
            pagina.screenshot(path=f"{prefijo}_hoja2.png")
        for vuelta in (1, 2):
            fase[0] = f"salir {vuelta}"
            ir_por_hash(pagina, "auditoria")
            pagina.wait_for_timeout(1500)
            fase[0] = f"volver {vuelta}"
            ir_por_hash(pagina, "libros")
            _esperar_visor(pagina)
            fila["vueltas"] += 1
        fase[0] = "salir 3"
        ir_por_hash(pagina, "auditoria")
        pagina.wait_for_timeout(1500)
    except Exception as error:
        fila["error"] = str(error)[:300]
    # Cuántos hay por fase, sin tope; de texto, una muestra de 12.
    fila["errores_por_fase"] = contar_por_fase(errores)
    fila["avisos_por_fase"] = contar_por_fase(avisos)
    fila["errores"] = errores[:12]
    fila["avisos"] = avisos[:12]
    pagina.close()
    return fila


def contar_por_fase(textos: list[str]) -> dict[str, int]:
    """Cuántos errores o avisos llegaron en cada fase («[abrir] …» → «abrir»), sin tope."""
    cuenta: dict[str, int] = {}
    for texto in textos:
        fase = texto[1:].split("]", 1)[0] if texto.startswith("[") and "]" in texto else "sin fase"
        cuenta[fase] = cuenta.get(fase, 0) + 1
    return cuenta


def fallos_visor(m: dict[str, Any]) -> list[str]:
    """Lo que la medida del visor deja en rojo (vacío si todo está bien)."""
    fallos: list[str] = []
    if "error" in m:
        fallos.append(f"error {m['error']}")
    for clave in ("axe_libro", "axe_segunda_hoja"):
        if "aria-valid-attr-value" in (m.get(clave) or []):
            fallos.append(f"{clave}: aria-valid-attr-value")
    if m.get("errores_por_fase"):
        fallos.append(
            "errores por fase: "
            + ", ".join(f"{fase} {n}" for fase, n in m["errores_por_fase"].items())
        )
    fallos += [f"error en la página: {e}" for e in m.get("errores", [])]
    fallos += [
        f"aviso de consola: {a}" for a in m.get("avisos", []) if re.search(r"Univer lanz", a)
    ]
    lienzo = m.get("lienzo")
    if not lienzo or not lienzo.get("ancho") or not lienzo.get("alto"):
        fallos.append(f"sin lienzo de la hoja: {lienzo}")
    # El alto del documento se anota (`scroll_y`, `alto_documento`); a lo ancho no debe desplazarse.
    if m.get("scroll_x"):
        fallos.append("desplazamiento horizontal de la página con el libro abierto")
    if m.get("vueltas", 0) < 2:
        fallos.append(f"solo {m.get('vueltas', 0)} vueltas de salir y volver a «libros»")
    return fallos
