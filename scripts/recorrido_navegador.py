"""La capa del recorrido que maneja el navegador y el servidor: las constantes, el servidor local
con su base sembrada, el lanzamiento de Chromium, la descarga de axe, la entrada con una cuenta,
los scripts JS de medida y de la API y la escucha de la consola y la red (partida de
`recorrido_ux_playwright.py` el 2026-12-09, lote 11 de validacion, sin cambiar conducta). No mide
ninguna pantalla. `recorrido_ux_playwright.py` la reexporta."""

from __future__ import annotations

import contextlib
import json
import os
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from scripts.recorrido_marco import (
    hash_de,
)

RAIZ = Path(__file__).resolve().parents[1]

AXE_URL = "https://cdn.jsdelivr.net/npm/axe-core@4.10.2/axe.min.js"
ALTO = 768
ROLES = {"admin": "administra", "ana": "arma", "rita": "revisa"}
LIMITE_CARGA_MS = 20_000
# Los anchos de la pasada en navegador del cierre del rediseño (plan de la tanda, F8 C3): el menor
# para el que se diseña el marco (DESIGN.md), el portátil de la empresa y una pantalla grande.
ANCHOS = (1056, 1366, 1920)
# Los tamaños de letra de `frontend-desktop/src/comun/preferenciaDeLetra.ts` y su clave de
# localStorage.
LETRAS = ("normal", "grande", "muy-grande")
CLAVE_LETRA = "silice.tamano-letra"
# Violaciones axe de la corrida de referencia (bitácora 2026-10-25-recorrido-ux-playwright.md,
# H-10): cualquier otra (ruta, regla) es nueva. El Inicio de entonces ya no existe: su bloque
# «Últimas auditorías» (la región desplazable de rita a 1056 px) vive hoy en el inicio de Auditoría.
# Desde F6 (T8) el id «inicio» es la Vista general, que vuelve a mostrar «Últimas auditorías»; su
# fila de la referencia no se volvió a medir con ella.
AXE_DE_REFERENCIA = {
    ("administracion", "color-contrast"),
    ("inicio", "scrollable-region-focusable"),
    ("auditoria", "scrollable-region-focusable"),
}


def puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def sembrar_datos(datos: Path) -> dict[str, str]:
    """Carpeta temporal con instalación (admin, ana, rita) y los casos de demostración."""
    os.environ.update(SILICE_DATOS=str(datos), SILICE_USUARIO=str(datos / "usuario"))
    os.environ.pop("SILICE_INSTALACION", None)
    datos.mkdir(parents=True, exist_ok=True)
    from start import preparar_demo, preparar_empresa
    from tests.fixtures.instalacion import CONTRASENA
    from tests.fixtures.sesion_web import NUEVA, plantilla_con_cuentas

    plantilla_con_cuentas(datos)
    preparar_empresa()  # como el lanzador y `start.py`: antes de servir (T6)
    preparar_demo()
    return {"admin": CONTRASENA, "ana": NUEVA, "rita": NUEVA}


class Servidor:
    def __init__(self, datos: Path, puerto: int) -> None:
        entorno = dict(os.environ)
        entorno["SILICE_DATOS"] = str(datos)
        entorno["SILICE_USUARIO"] = str(datos / "usuario")
        entorno.pop("SILICE_INSTALACION", None)
        self.puerto = puerto
        self.proceso = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "api.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(puerto),
                "--no-access-log",
            ],
            cwd=RAIZ,
            env=entorno,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.url = f"http://127.0.0.1:{puerto}"

    def esperar(self, segundos: float = 90) -> None:
        limite = time.monotonic() + segundos
        while time.monotonic() < limite:
            if self.proceso.poll() is not None:
                raise RuntimeError("el servidor salió al arrancar")
            with contextlib.suppress(OSError):
                with urllib.request.urlopen(f"{self.url}/salud", timeout=1) as r:
                    if r.status == 200:
                        return
            time.sleep(0.5)
        raise RuntimeError("el servidor no respondió a tiempo")

    def cerrar(self) -> None:
        """Por su PID (nunca por nombre de programa)."""
        if self.proceso.poll() is None:
            self.proceso.terminate()
            try:
                self.proceso.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.proceso.kill()


def lanzar_navegador(p: Any) -> Any:
    """Chromium de Playwright; si la versión pedida no está, cualquiera de ms-playwright."""
    try:
        return p.chromium.launch(headless=True)
    except Exception:
        base = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
        candidatos = sorted(base.glob("chromium-*/chrome-win*/chrome.exe"), reverse=True)
        if not candidatos:
            raise
        return p.chromium.launch(headless=True, executable_path=str(candidatos[0]))


def bajar_axe(carpeta: Path) -> str | None:
    destino = carpeta / "axe.min.js"
    try:
        if not destino.exists():
            with urllib.request.urlopen(AXE_URL, timeout=20) as r:
                destino.write_bytes(r.read())
        return destino.read_text(encoding="utf-8")
    except Exception as error:
        print(f"axe-core no disponible ({error}); se omite la revisión de accesibilidad")
        return None


def entrar(pagina: Any, base: str, login: str, contrasena: str) -> None:
    pagina.goto(f"{base}/app/", wait_until="load")
    pagina.wait_for_selector("#entrar-usuario", timeout=30_000)
    pagina.fill("#entrar-usuario", login)
    pagina.fill("#entrar-contrasena", contrasena)
    pagina.click("button[type=submit]")
    pagina.wait_for_selector("#entrar-usuario", state="detached", timeout=30_000)


MEDIR_JS = """() => {
  const de = document.documentElement, ancho = de.clientWidth;
  const fuera = [];
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && r.height > 0 && r.right > ancho + 1 && fuera.length < 4) {
      let anc = el, oculto = false;
      while ((anc = anc.parentElement)) {
        const o = getComputedStyle(anc).overflowX;
        if (o === 'auto' || o === 'scroll' || o === 'hidden') { oculto = true; break; }
      }
      const cl = typeof el.className === 'string' && el.className
        ? '.' + el.className.split(' ').slice(0, 2).join('.') : '';
      if (!oculto) fuera.push(el.tagName.toLowerCase() + cl);
    }
  }
  const h1 = [...document.querySelectorAll('h1')];
  return {
    h1: h1.length, h1_texto: h1.map(h => h.textContent.trim()).slice(0, 3),
    scroll_x: de.scrollWidth > de.clientWidth,
    scroll_width: de.scrollWidth, client_width: de.clientWidth,
    alto: de.scrollHeight, desbordan: fuera,
    letra_aplicada: de.dataset.siliceLetra || null,
    hash: location.hash,
    texto: (document.body.innerText || '').slice(0, 200),
  };
}"""


# Las barras del marco de F6 (barra de arriba, lateral y cada `nav.silice-barra-espacio`): si
# desbordan, qué pestañas salen de la ventana y qué nombres se repiten. Un texto con puntos
# suspensivos cuenta como recortado si queda más corto que su tope (`max-inline-size`); Chromium
# mide en 1/64 px, así que las dos comparaciones del recorte toleran esa diferencia.
TOLERANCIA_SUBPIXEL = 0.05
BARRAS_JS = """() => {
  const de = document.documentElement, ancho = de.clientWidth;
  const limpio = t => (t || '').replace(/\\s+/g, ' ').trim();
  const visible = el => { if (!el) return false; const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden'; };
  const caja = r => [r.left, r.top, r.right, r.bottom].map(Math.round);
  // Ancho del texto que se ve: un hijo «solo para lectores» (1 px o clip-path) no suma.
  const oculto = (n, tope) => { for (let p = n.parentElement; p && p !== tope;
    p = p.parentElement) { const s = getComputedStyle(p), w = p.getBoundingClientRect().width;
    if ((s.clipPath && s.clipPath !== 'none') || w <= 1) return true; } return false; };
  const anchoDelTextoVisible = el => { let izq = Infinity, der = -Infinity;
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) { if (!n.textContent.trim()) continue;
      if (oculto(n, el)) continue; const r = document.createRange(); r.selectNodeContents(n);
      const c = r.getBoundingClientRect(); if (c.width) { izq = Math.min(izq, c.left);
        der = Math.max(der, c.right); } } return der > izq ? der - izq : 0; };
  const recortes = raiz => {
    const salida = [];
    for (const el of raiz.querySelectorAll('*')) {
      if (!visible(el)) continue;
      const cs = getComputedStyle(el);
      if (cs.textOverflow !== 'ellipsis') continue;
      const texto = anchoDelTextoVisible(el);
      const caja = el.getBoundingClientRect().width;
      // Un texto solo para lectores de pantalla (1 px, con clip-path) no se ve: no cuenta.
      if (caja <= 1 || (cs.clipPath && cs.clipPath !== 'none')) continue;
      const relleno = parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight)
        + parseFloat(cs.borderLeftWidth) + parseFloat(cs.borderRightWidth);
      if (texto <= caja - relleno + __TOL__) continue;
      const tope = cs.maxWidth.endsWith('px') ? parseFloat(cs.maxWidth) : Infinity;
      const medida = cs.boxSizing === 'border-box' ? caja : caja - relleno;
      if (medida >= tope - __TOL__) continue;
      salida.push('«' + limpio(el.textContent).slice(0, 30) + '» recortado a '
        + (caja - relleno).toFixed(1) + ' de ' + texto.toFixed(1) + ' px');
    }
    return salida;
  };
  const medir = (el, nombre) => {
    const enlaces = [...el.querySelectorAll('a, button')].filter(visible);
    const nombres = enlaces.map(a => limpio(a.textContent)).filter(Boolean);
    const cuenta = {};
    for (const n of nombres) cuenta[n] = (cuenta[n] || 0) + 1;
    return {
      barra: nombre,
      desborda: el.scrollWidth > el.clientWidth + 1,
      fuera: enlaces.filter(a => { const r = a.getBoundingClientRect();
        return r.right > ancho + 1 || r.left < -1; }).map(a => limpio(a.textContent).slice(0, 40)),
      repetidas: Object.entries(cuenta).filter(([, k]) => k > 1).map(([n, k]) => n + ' x' + k),
      recortes: recortes(el),
      caja: caja(el.getBoundingClientRect()),
    };
  };
  const barras = [];
  const arriba = document.querySelector('header.silice-marco-barra');
  if (arriba) barras.push(medir(arriba, 'Barra de arriba'));
  const lateral = document.querySelector('aside.silice-marco-lateral');
  if (lateral) {
    const m = medir(lateral, 'Barra lateral');
    // La barra lateral lista las obras: sus nombres pueden repetirse (homónimas en dos carpetas).
    m.repetidas = [];
    barras.push(m);
  }
  for (const nav of document.querySelectorAll('nav.silice-barra-espacio'))
    if (visible(nav)) barras.push(medir(nav, nav.getAttribute('aria-label') || 'barra sin nombre'));
  return barras;
}""".replace("__TOL__", str(TOLERANCIA_SUBPIXEL))


def _ir_y_esperar(pagina: Any, base: str, ruta: str) -> None:
    """`ruta` es el id de la pantalla; se abre su ruta canónica."""
    pagina.goto(f"{base}/app/{hash_de(ruta)}", wait_until="domcontentloaded")
    pagina.wait_for_selector("main h1:not([data-esqueleto])", timeout=LIMITE_CARGA_MS)
    with contextlib.suppress(Exception):
        pagina.wait_for_load_state("networkidle", timeout=4000)


API_JS = """async ([metodo, ruta, cuerpo]) => {
  const s = await (await fetch('/v1/sesion', {credentials: 'same-origin'})).json();
  const cabeceras = {'X-Silice-CSRF': s.csrf || ''};
  if (cuerpo !== null) cabeceras['Content-Type'] = 'application/json';
  const r = await fetch(ruta, {method: metodo, credentials: 'same-origin', headers: cabeceras,
    body: cuerpo === null ? undefined : JSON.stringify(cuerpo)});
  let datos = null;
  try { datos = await r.json(); } catch (e) { datos = null; }
  return {estado: r.status, datos};
}"""


def api(pagina: Any, metodo: str, ruta: str, cuerpo: Any = None) -> dict[str, Any]:
    """Una llamada a la API con la sesión de la página (cookie y anti-CSRF de `GET /v1/sesion`).
    Solo prepara el escenario de una medida (preferencias, carpeta, obra); lo que se juzga se
    hace con clics."""
    return pagina.evaluate(API_JS, [metodo, ruta, cuerpo])


def api_del_contexto(contexto: Any, base: str, metodo: str, ruta: str, cuerpo: Any = None) -> Any:
    pagina = contexto.new_page()
    try:
        pagina.goto(f"{base}/app/", wait_until="domcontentloaded")
        return api(pagina, metodo, ruta, cuerpo)
    finally:
        pagina.close()


# La columna «Recorrido» con un recorrido guiado en curso: a la vista, dentro de la ventana y sin
# tapar el contenido (columna fija a la derecha, o franja bajo la barra por debajo del umbral).
COLUMNA_JS = """() => {
  const col = document.querySelector('aside[aria-label="Recorrido"]');
  const main = document.querySelector('main#contenido');
  if (!col || !main) return { recorrido_visible: false };
  const ancho = document.documentElement.clientWidth;
  const r = col.getBoundingClientRect(), m = main.getBoundingClientRect();
  const fija = getComputedStyle(col).position === 'fixed';
  return {
    recorrido_visible: r.width > 0 && r.height > 0 && r.left >= -1 && r.right <= ancho + 1,
    recorrido_modo: fija ? 'columna' : 'franja',
    recorrido_solapa: fija ? m.right > r.left + 1 : m.top < r.bottom - 1,
    recorrido_caja: [r.left, r.top, r.right, r.bottom].map(Math.round),
  };
}"""


def fijar_letra(pagina: Any, letra: str) -> None:
    """El tamaño de letra guardado, antes de que cargue la interfaz (`main.tsx` lo aplica al
    arrancar y pone `<html data-silice-letra>`, como `TamanoLetra`)."""
    clave, valor = json.dumps(CLAVE_LETRA), json.dumps(letra)
    pagina.add_init_script(f"try {{ localStorage.setItem({clave}, {valor}); }} catch (e) {{}}")


def _escuchar(pagina: Any, consola: list[str], red: list[str]) -> None:
    # Chromium avisa `net::ERR_ABORTED` de una petición que ya tuvo respuesta (el 204 de
    # `PUT /v1/sesion/preferencias`, cuyo cuerpo vacío nadie lee): eso no es un fallo de red.
    # Se guarda la petición misma, no su `id()`: una petición nueva podría heredar la dirección
    # de una ya liberada y su fallo se perdería.
    respondidas: list[Any] = []

    def al_responder(r: Any) -> None:
        respondidas.append(r.request)
        if r.status >= 400:
            red.append(f"{r.status} {r.request.method} {r.url[:120]}")

    def al_fallar(r: Any) -> None:
        if not any(r is q for q in respondidas):
            red.append(f"FALLA {r.method} {r.url[:120]} {r.failure}")

    pagina.on("console", lambda m: consola.append(m.text[:200]) if m.type == "error" else None)
    pagina.on("pageerror", lambda e: consola.append(f"pageerror: {str(e)[:200]}"))
    pagina.on("response", al_responder)
    pagina.on("requestfailed", al_fallar)
