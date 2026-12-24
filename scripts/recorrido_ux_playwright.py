"""Recorrido de UX/UI de la interfaz de Sílice con Playwright (repetible tras cada cambio).

Arranca un servidor de Sílice en 127.0.0.1 con una carpeta de datos TEMPORAL sembrada con la
demostración ficticia (cuentas de `tests/fixtures/sesion_web.py` y los casos de `start.py`), entra
con cuentas ficticias y mide TODAS las pantallas de `frontend-desktop/src/shell/rutas.ts` en los
espacios del marco de F6 (contrato de rutas 2026-11-04): Inicio, la obra (secciones y subvistas),
Producción, Auditoría, Precios y la Cuenta. Cada pantalla se abre por su ruta canónica
(`ruta_canonica`, espejo de `rutaCanonica` de `marco/espacios.ts`) con una obra de la siembra, a
cada ancho y con cada tamaño de letra, como cada rol. Por pantalla anota: captura, número de h1,
desplazamiento horizontal, errores de consola y de red, tiempo hasta el primer h1, si el marco se la
ofrece al rol (enlaces de la barra lateral y de las barras de cada espacio), las barras de pestañas
que desbordan, que salen de la ventana o repiten un nombre, los botones y enlaces sin nombre
accesible (sin contar lo que está dentro de un `aria-hidden="true"`, como axe) y, si se puede bajar
axe-core de un CDN, la revisión de accesibilidad. Además repite Libro y el inicio de Auditoría con
el recorrido guiado en curso y recorre el flujo de la empresa de hoy (subir un presupuesto y
auditarlo) contando clics, pantallas y decisiones.

    uv run --no-sync --with playwright python scripts/recorrido_ux_playwright.py \\
        --salida <carpeta> [--roles admin ana rita] [--anchos 1056,1366,1920]
        [--letras normal,grande,muy-grande] [--rutas hoja riesgo ...] [--sin-axe] [--sin-flujo]
        [--sin-recorrido] [--sin-pantallas] [--visor] [--umbrales] [--url http://127.0.0.1:8501]

Modo `--umbrales`: por rol y letra, el menor ancho en que caben la barra de arriba y las barras de
pestañas de cada lugar (la obra en Control de obra, que tiene sección y subvistas; los espacios de
Producción, Auditoría y Precios; la Cuenta), con la obra de nombre más largo de la siembra.

Modo `--funcional` (BS-F, «que todas las herramientas funcionen»): en vez de medir, ejecuta la
acción principal de cada pantalla con la cuenta que la puede usar y comprueba el resultado visible.
Las filas viven en `scripts/recorrido_funcional.toml` (una por pantalla) y cada una entra como una
persona, por el marco y no por dirección: la obra en la barra lateral (que fija también su carpeta),
la sección y la subvista en las barras de la obra; un espacio de la empresa en «Costos y
producción» y su herramienta en su barra; la Cuenta con el botón de la persona. Una fila con
carpeta y sin obra entra en una obra de esa carpeta para abrirla (quien no ve obras la abre en
Cuenta › Carpetas):

    uv run --no-sync --with playwright python scripts/recorrido_ux_playwright.py --funcional \\
        --salida <carpeta> [--acciones scripts/recorrido_funcional.toml] [--solo componer,catalogo]
        [--alto 768]

No usa `data/` del árbol ni datos reales; solo libros ficticios (`tests/fixtures/`). Cierra el
servidor por su PID y el navegador que lanzó; nunca cierra Chrome/Edge por nombre.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

# CARGA_JS, UMBRAL_DE_DECISIONES e informe_de_carga se reexportan: las pruebas los toman de aquí.
from scripts.recorrido_carga import (  # noqa: E402, F401
    ANCHO_DE_CARGA,
    CARGA_JS,
    CONTROLES_JS,
    LETRA_DE_CARGA,
    UMBRAL_DE_DECISIONES,
    anotar_carga,
    escribir_informes_de_carga,
    informe_de_carga,
    sin_nombre,
    toca_medir_carga,
    veredicto_de_carga,
)
from scripts.recorrido_funcional import (  # noqa: E402, F401
    ACCIONES_ADMITIDAS,
    ACCIONES_TOML,
    DIALOGOS_JS,
    LIMITE_ESPERA_MS,
    LIMITE_PASO_MS,
    MARCO_JS,
    Contador,
    ServidorCongelado,
    _abrir_costos,
    _enlace_de_la_obra,
    _principal,
    _rellenable,
    _texto_principal,
    archivos_de_entrada,
    aviso_visible,
    cargar_filas_funcionales,
    carpeta_mostrada_y_real,
    caso_de_la_sesion,
    comprobar_espera,
    congelar_interfaz,
    desborde_del_marco,
    ejecutar_fila,
    ejecutar_paso,
    elegir_contexto,
    elegir_opcion,
    esperar_ausentes,
    esperar_ruta,
    esperar_textos,
    flujo_libros,
    flujo_revisar_excel,
    ir_por_el_marco,
    ir_por_hash,
    libros_ficticios,
    main_funcional,
    reponer_pagina,
    seleccionar_pantallas,
)

# La capa que conoce el marco vive en recorrido_marco.py (2026-11-27) y se reexporta:
# las pruebas la toman de aquí.
from scripts.recorrido_marco import (  # noqa: E402, F401
    _ENTRADA_DEL_MARCO,
    BARRA_DE_HERRAMIENTAS,
    ESPACIOS_TS,
    HERRAMIENTAS_TS,
    MENU_DE_VERSION,
    NOMBRE_DE_INICIO,
    OPCION_VERSIONES,
    OPCIONES_DE,
    OPCIONES_DE_LA_PORTADA,
    PAGINA_DE_LA_VISTA_GENERAL,
    PORTADA_DE_LA_OBRA,
    ROTULOS_DEL_MARCO,
    RUTAS_TS,
    SECCION_DEL_MENU_DE_VERSION,
    SECCIONES_DE_LA_CUENTA,
    SECCIONES_TS,
    SEGMENTO_DE_LA_EMPRESA,
    VISTAS_DE,
    _bloque_ts,
    _camino_en_la_obra,
    _grupo_de_la_seccion,
    _segmento_de_carpeta,
    camino_por_el_marco,
    es_de_la_obra,
    hash_de,
    mapa_del_marco,
    obra_de_la_direccion,
    obra_para,
    pagina_de_entrada_de_la_obra,
    pagina_de_la_ruta,
    patron_de_hash,
    ruta_canonica,
    ruta_de_entrada,
    rutas_de_la_interfaz,
    umbral_medido,
)
from scripts.recorrido_medicion import (  # noqa: E402, F401
    BORDES_DE_CONSULTA,
    CABE_JS,
    CUENTA_LARGA_JS,
    LIENZO_JS,
    LUGARES_DE_UMBRAL,
    UMBRAL_MINIMO,
    _axe_ids,
    _esperar_visor,
    _hash_del_lugar,
    _medir_cargada,
    barrido,
    contar_por_fase,
    fallos_visor,
    medir_con_recorrido,
    medir_pantalla,
    medir_umbral,
    medir_umbrales,
    medir_visor,
    motivos_por_espacio,
    obra_del_recorrido,
    obras_de_la_siembra,
    oferta_del_marco,
    umbral_de_la_fila,
    umbrales_por_lugar,
    umbrales_sin_medir,
)

# Las capas partidas el 2026-12-09 viven en los modulos hermanos y se reexportan: las pruebas y
# quien importe este archivo toman los nombres de aqui.
from scripts.recorrido_navegador import (  # noqa: E402, F401
    ALTO,
    ANCHOS,
    API_JS,
    AXE_DE_REFERENCIA,
    AXE_URL,
    BARRAS_JS,
    CLAVE_LETRA,
    COLUMNA_JS,
    LETRAS,
    LIMITE_CARGA_MS,
    MEDIR_JS,
    ROLES,
    TOLERANCIA_SUBPIXEL,
    Servidor,
    _escuchar,
    _ir_y_esperar,
    api,
    api_del_contexto,
    bajar_axe,
    entrar,
    fijar_letra,
    lanzar_navegador,
    puerto_libre,
    sembrar_datos,
)

# --------------------------- orquestación -------------------------------------------------------


def axe_nuevas(fila: dict[str, Any]) -> list[str]:
    """Las reglas axe violadas en esta pantalla que no estaban en la corrida de referencia."""
    return [v["id"] for v in fila.get("axe", []) if (fila["id"], v["id"]) not in AXE_DE_REFERENCIA]


def fallos_de_la_fila(fila: dict[str, Any]) -> list[str]:
    """Lo que está mal en una medición, en el orden en que se revisa. Una pantalla que el marco no
    ofrece al rol (escrita a mano) puede quedar sin h1 propio: no cuenta como fallo de diseño."""
    if "error" in fila:
        return [f"error: {fila['error']}"]
    fallos: list[str] = []
    if fila.get("ofrecida") and fila.get("h1") != 1:
        fallos.append("sin un h1" if not fila.get("h1") else f"{fila['h1']} h1")
    if fila.get("scroll_x"):
        fallos.append("desplazamiento horizontal")
    if fila.get("letra_aplicada") != fila.get("letra"):
        fallos.append(f"letra no aplicada ({fila.get('letra_aplicada')} en vez de {fila['letra']})")
    for b in fila.get("barras", []):
        if b.get("desborda"):
            fallos.append(f"barra «{b['barra']}» desborda")
        if b.get("fuera"):
            fallos.append(f"barra «{b['barra']}»: fuera de la ventana {', '.join(b['fuera'])}")
        if b.get("repetidas"):
            fallos.append(f"barra «{b['barra']}»: repetidas {', '.join(b['repetidas'])}")
        for recorte in b.get("recortes", []):
            fallos.append(f"barra «{b['barra']}»: {recorte}")
    nombres = sin_nombre(fila.get("controles", []))
    if nombres:
        fallos.append("sin nombre: " + "; ".join(nombres[:4]))
    nuevas = axe_nuevas(fila)
    if nuevas:
        fallos.append("axe nuevas: " + ", ".join(nuevas))
    if fila.get("consola"):
        fallos.append(f"consola: {len(fila['consola'])}")
    if fila.get("red"):
        fallos.append(f"red: {len(fila['red'])}")
    return fallos


def resumir(filas: list[dict[str, Any]]) -> dict[str, Any]:
    """Cuántas mediciones y cuántas con fallos, por letra y por ancho; las filas con el recorrido
    guiado en curso se cuentan aparte (columna visible y sin tapar el contenido)."""
    medidas = [f for f in filas if not f.get("recorrido")]
    con_recorrido = [f for f in filas if f.get("recorrido")]

    def cuenta(grupo: list[dict[str, Any]]) -> dict[str, int]:
        return {
            "mediciones": len(grupo),
            "con_fallos": sum(1 for f in grupo if fallos_de_la_fila(f)),
        }

    por_letra: dict[str, list[dict[str, Any]]] = {}
    por_ancho: dict[str, list[dict[str, Any]]] = {}
    for f in medidas:
        por_letra.setdefault(f["letra"], []).append(f)
        por_ancho.setdefault(str(f["ancho"]), []).append(f)
    return {
        **cuenta(medidas),
        "no_ofrecidas": sum(1 for f in medidas if not f.get("ofrecida")),
        "por_letra": {k: cuenta(v) for k, v in por_letra.items()},
        "por_ancho": {k: cuenta(v) for k, v in por_ancho.items()},
        "con_recorrido": {
            "mediciones": len(con_recorrido),
            "columna_no_visible": sum(1 for f in con_recorrido if not f.get("recorrido_visible")),
            "columna_solapa": sum(1 for f in con_recorrido if f.get("recorrido_solapa")),
        },
        "fallos": [
            f"{f['rol']} {f['ancho']} {f['letra']} {f['id']}: {'; '.join(fallos)}"
            for f in medidas
            if (fallos := fallos_de_la_fila(f))
        ],
    }


def letras_pedidas(valores: list[str]) -> list[str]:
    """`--letras normal,grande` o `--letras normal grande`; en el orden de `LETRAS`."""
    pedidas = {v.strip() for parte in valores for v in parte.split(",") if v.strip()}
    desconocidas = pedidas - set(LETRAS)
    if desconocidas or not pedidas:
        raise SystemExit(
            f"--letras: use {', '.join(LETRAS)} (no {', '.join(sorted(desconocidas))})"
        )
    return [letra for letra in LETRAS if letra in pedidas]


def anchos_pedidos(valores: list[str]) -> list[int]:
    """`--anchos 1056,1366` o `--anchos 1056 1366`: enteros positivos, ordenados y sin repetir."""
    partes = [v.strip() for parte in valores for v in str(parte).split(",") if v.strip()]
    if not partes or not all(p.isdigit() and int(p) > 0 for p in partes):
        raise SystemExit(f"--anchos: use enteros positivos en píxeles (no {', '.join(partes)!r})")
    return sorted({int(p) for p in partes})


def recorrer_rol(
    contexto: Any,
    base: str,
    rol: str,
    rutas: list[dict[str, Any]],
    args: argparse.Namespace,
    letras: list[str],
    anchos: list[int],
    capturas: Path,
    axe: str | None,
    libros: dict[str, Path],
    resultado: dict[str, Any],
) -> None:
    """Todas las medidas de un rol: por letra, ancho y pantalla, en la obra de nombre más largo."""
    obra = obra_del_recorrido(obras_de_la_siembra(contexto, base))
    oferta = oferta_del_marco(contexto, base, obra)
    resultado.setdefault("oferta_por_rol", {})[rol] = sorted(oferta)
    resultado.setdefault("obra_por_rol", {})[rol] = list(obra) if obra else None
    for letra in letras:
        for ancho in anchos:
            carga = toca_medir_carga(args.medir_carga, ancho, letra)
            for ruta in rutas:
                fila = medir_pantalla(
                    contexto, base, ruta, ancho, rol, capturas, axe, oferta, letra, obra, carga
                )
                resultado["pantallas"].append(fila)
                fallos = fallos_de_la_fila(fila)
                print(
                    f"{rol:5} {letra:10} {ancho} {ruta['id']:15} h1={fila.get('h1')} "
                    f"{fila.get('ms_hasta_h1')}ms {'; '.join(fallos) or 'ok'}"
                )
                if fila.get("carga"):
                    print(f"      carga: {veredicto_de_carga(fila['carga'])} {fila['carga']}")
            # El recorrido empieza al auditar desde el inicio de Auditoría: solo quien audita.
            if not args.sin_recorrido and "libros" in oferta:
                for fila in medir_con_recorrido(
                    contexto, base, libros["limpio"], ancho, rol, capturas, axe, letra
                ):
                    resultado["pantallas"].append(fila)
                    print(
                        f"{rol:5} {letra:10} {ancho} recorrido/{fila['id']:9} "
                        f"h1={fila.get('h1')} columna={fila.get('recorrido_modo')} "
                        f"visible={fila.get('recorrido_visible')} "
                        f"solapa={fila.get('recorrido_solapa')} {fila.get('error', '')}"
                    )
    if args.sin_flujo or rol not in ("ana", "rita"):
        return
    if rol == "ana":
        for clave in ("limpio", "ajeno_control", "csv"):
            if clave not in libros:
                continue
            for desde in ("libros", "inicio"):
                resultado["flujos"].append(
                    flujo_libros(
                        contexto, base, libros[clave], capturas, f"ana_{desde}_{clave}", desde
                    )
                )
        return
    for clave in ("limpio", "ajeno_control"):
        if clave in libros:
            resultado["flujos"].append(
                flujo_revisar_excel(contexto, base, libros[clave], capturas, f"rita_{clave}")
            )


def analizador() -> argparse.ArgumentParser:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--salida", type=Path, required=True)
    a.add_argument("--roles", nargs="+", default=list(ROLES), choices=list(ROLES))
    a.add_argument(
        "--anchos",
        nargs="+",
        default=[",".join(str(x) for x in ANCHOS)],
        help="anchos de la ventana en píxeles (con comas o espacios)",
    )
    a.add_argument(
        "--letras",
        nargs="+",
        default=[",".join(LETRAS)],
        help="tamaños de letra (con comas o espacios): normal, grande, muy-grande",
    )
    a.add_argument("--rutas", nargs="*", help="ids de página; por omisión todas las de rutas.ts")
    a.add_argument("--sin-axe", action="store_true")
    a.add_argument("--sin-flujo", action="store_true")
    a.add_argument(
        "--sin-recorrido",
        action="store_true",
        help="no repite Libro y el inicio de Auditoría con el recorrido",
    )
    a.add_argument("--sin-pantallas", action="store_true", help="solo las medidas aparte")
    a.add_argument(
        "--umbrales", action="store_true", help="mide el umbral de las barras de cada lugar"
    )
    a.add_argument(
        "--visor", action="store_true", help="el visor del libro: axe, lienzo, salir y volver"
    )
    a.add_argument(
        "--medir-carga",
        action="store_true",
        help="cuenta los controles a la vista y mira la primera pantalla (a 1366 con letra "
        "normal, que se añaden si faltan); deja carga_<rol>.md para revisión humana",
    )
    a.add_argument("--url", help="servidor ya en marcha (usa las cuentas ficticias por omisión)")
    a.add_argument(
        "--funcional", action="store_true", help="ejecuta la acción principal de cada pantalla"
    )
    a.add_argument("--acciones", type=Path, default=ACCIONES_TOML, help="filas del modo funcional")
    a.add_argument(
        "--solo",
        nargs="*",
        help="modo funcional: solo estas rutas (con espacios o comas), las que requieren y la "
        "siembra; un nombre desconocido o ninguna ruta sale con 1",
    )
    a.add_argument(
        "--alto",
        type=_alto_positivo,
        default=ALTO,
        help=f"modo funcional: alto de la ventana en px (por omisión {ALTO}, el del portátil); "
        "otro alto sirve para mirar detrás de un defecto de ventanas bajas",
    )
    return a


def _alto_positivo(valor: str) -> int:
    if not valor.isdigit() or int(valor) <= 0:
        raise argparse.ArgumentTypeError(f"el alto debe ser un entero positivo: {valor!r}")
    return int(valor)


def main(argv: list[str] | None = None) -> int:
    args = analizador().parse_args(argv)
    if args.funcional:
        return main_funcional(args.salida, args.acciones, args.solo, args.alto)

    letras = letras_pedidas(args.letras + ([LETRA_DE_CARGA] if args.medir_carga else []))
    anchos = anchos_pedidos(args.anchos + ([str(ANCHO_DE_CARGA)] if args.medir_carga else []))
    salida: Path = args.salida
    capturas = salida / "capturas"
    capturas.mkdir(parents=True, exist_ok=True)
    rutas = [r for r in rutas_de_la_interfaz() if not args.rutas or r["id"] in args.rutas]
    axe = None if args.sin_axe or args.sin_pantallas else bajar_axe(salida)

    temporal = Path(tempfile.mkdtemp(prefix="datos_ux_", dir=salida))  # se borra al final
    claves = sembrar_datos(temporal)
    servidor: Servidor | None = None
    base = args.url.rstrip("/") if args.url else ""
    compilado: dict[str, str] = {}
    if not args.url:
        compilado = congelar_interfaz(temporal / "dist")
        servidor = ServidorCongelado(temporal, puerto_libre(), temporal / "dist")
        base = servidor.url
    resultado: dict[str, Any] = {
        "base": base,
        **compilado,
        "rutas": len(rutas),
        "letras": letras,
        "anchos": anchos,
        "axe": bool(axe),
        "pantallas": [],
        "flujos": [],
    }
    libros = libros_ficticios(salida / "libros_ficticios")
    try:
        if servidor:
            servidor.esperar()
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            navegador = lanzar_navegador(p)
            try:
                if args.umbrales:
                    resultado["umbrales"] = medir_umbrales(
                        navegador, base, claves, args.roles, letras, capturas
                    )
                    print(json.dumps(resultado["umbrales"]["umbrales"], indent=2))
                for rol in [] if args.sin_pantallas else args.roles:
                    contexto = navegador.new_context(viewport={"width": 1366, "height": ALTO})
                    pagina = contexto.new_page()
                    entrar(pagina, base, rol, claves[rol])
                    pagina.close()
                    recorrer_rol(
                        contexto,
                        base,
                        rol,
                        rutas,
                        args,
                        letras,
                        anchos,
                        capturas,
                        axe,
                        libros,
                        resultado,
                    )
                    contexto.close()
                if args.visor:
                    resultado["visor"] = []
                    for rol in [r for r in args.roles if r in ("ana", "rita")]:
                        contexto = navegador.new_context(viewport={"width": 1366, "height": ALTO})
                        pagina = contexto.new_page()
                        entrar(pagina, base, rol, claves[rol])
                        pagina.close()
                        for letra in letras:
                            for ancho in anchos:
                                m = medir_visor(
                                    contexto,
                                    base,
                                    libros["limpio"],
                                    ancho,
                                    letra,
                                    rol,
                                    capturas,
                                    axe or bajar_axe(salida),
                                )
                                m["fallos"] = fallos_visor(m)
                                resultado["visor"].append(m)
                                print(
                                    f"visor {rol:5} {letra:10} {ancho} lienzo={m.get('lienzo')} "
                                    f"{'; '.join(m['fallos']) or 'ok'}"
                                )
                        contexto.close()
            finally:
                navegador.close()
    finally:
        if servidor:
            servidor.cerrar()
        for _ in range(10):  # Windows suelta las bases un momento después de cerrar el servidor
            shutil.rmtree(temporal, ignore_errors=True)
            if not temporal.exists():
                break
            time.sleep(1)
    resultado["resumen"] = resumir(resultado["pantallas"]) if resultado["pantallas"] else {}
    (salida / "recorrido.json").write_text(
        json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(resultado["resumen"], indent=2, ensure_ascii=False))
    if args.medir_carga:
        escribir_informes_de_carga(salida, args.roles, resultado["pantallas"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
