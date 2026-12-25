// Vigila lo que jsdom no dibuja: reglas de CSS que, si se pierden, rompen la pantalla sin que ninguna otra prueba
// lo note (los halos tapados por el lienzo, la franja que crece, el triangulo amarillo ilegible). Compila el SCSS
// real y lee las reglas.
import { fileURLToPath } from "node:url";
import * as sass from "sass";
import { describe, expect, test } from "vitest";

const compilar = (ruta: string) => sass.compile(fileURLToPath(new URL(ruta, import.meta.url))).css;
const css = compilar("./visor.scss") + compilar("../indicadores/indicadores.scss");

// Cuerpo de la regla cuyo selector es exactamente `selector`.
function regla(selector: string): string {
  const escapado = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const m = new RegExp(`(?:^|\\})\\s*${escapado}\\s*\\{([^}]*)\\}`, "m").exec(css);
  if (!m) throw new Error(`No hay una regla para ${selector}`);
  return m[1];
}

// El lienzo de Univer (su capa de contenido) tiene z-index 8; verificado en el navegador (tarea 2.4b).
const Z_INDEX_LIENZO_DE_UNIVER = 8;
// Los menus y popups de Univer y de Carbon empiezan en 1000.
const Z_INDEX_DE_LOS_POPUPS = 1000;

describe("estilos del visor", () => {
  test("E4: lo que desplaza el apartado deja sitio a la cabecera fija, para que el foco no quede debajo de ella", () => {
    expect(regla(".lista-sentido")).toMatch(/scroll-padding-block-start:\s*\d/);
  });

  test("D7: la cabecera de «Revisión de sentido» queda fija arriba al desplazar sus avisos, con fondo opaco", () => {
    const cabecera = regla(".lista-sentido__cabecera");
    expect(cabecera).toMatch(/position:\s*sticky/);
    expect(cabecera).toMatch(/inset-block-start:\s*0/);
    expect(cabecera).toMatch(/background:\s*var\(--cds-background\)/);
    expect(cabecera).toMatch(/z-index:\s*\d+/);
  });

  test("la capa de halos queda por encima del lienzo de Univer y por debajo de los popups", () => {
    const z = Number(/z-index:\s*(\d+)/.exec(regla(".capa-halos"))?.[1]);
    expect(z).toBeGreaterThan(Z_INDEX_LIENZO_DE_UNIVER);
    expect(z).toBeLessThan(Z_INDEX_DE_LOS_POPUPS);
  });

  test("el lienzo de Univer es un solo plano apilado (isolation), para que la capa de halos lo compare entero", () => {
    expect(regla(".hoja-lienzo")).toMatch(/isolation:\s*isolate/);
  });

  test("la capa de halos no recibe el puntero (la hoja sigue siendo clicable) y recorta a su zona", () => {
    expect(regla(".capa-halos")).toMatch(/pointer-events:\s*none/);
    expect(regla(".capa-halos")).toMatch(/overflow:\s*hidden/);
  });

  test("la franja de indicadores mide 64 px, no envuelve y no crece", () => {
    const franja = regla(".franja-indicadores");
    expect(franja).toMatch(/block-size:\s*4rem/);
    expect(franja).toMatch(/flex-wrap:\s*nowrap/);
    // Dentro de la columna de la pantalla no debe encogerse (la franja se comia sus 64 px).
    expect(franja).toMatch(/flex:\s*none/);
  });

  test("nada de la franja recorta: el tooltip de las cifras exactas se abre por debajo de ella (B1)", () => {
    for (const selector of [".franja-indicadores", ".franja-indicadores__lista", ".fiori-kpi", ".visor"]) {
      expect(regla(selector), selector).not.toMatch(/overflow(-x|-y)?:\s*(hidden|clip|auto|scroll)/);
    }
  });

  test("el contenedor del tooltip tampoco recorta, aunque comparta la clase de los textos con elipsis", () => {
    expect(regla(".fiori-kpi__tooltip")).toMatch(/overflow:\s*visible/);
  });

  test("las dos cifras exactas del tooltip van una debajo de la otra, no corridas en una sola linea", () => {
    expect(regla(".fiori-kpi__exacto")).toMatch(/display:\s*grid/);
  });

  test("la cabecera de la lista (una sola columna) solo queda para lectores de pantalla y no deja una banda gris", () => {
    const r = regla(".lista-hallazgos__tabla thead");
    expect(r).toMatch(/position:\s*absolute/);
    expect(r).toMatch(/clip-path:\s*inset\(50%\)/);
  });

  test("el valor con cifras exactas no se pinta como boton nativo y senala que revela algo (B2)", () => {
    const valor = regla(".fiori-kpi__valor");
    expect(valor).toMatch(/appearance:\s*none/);
    expect(valor).toMatch(/background:\s*transparent/);
    expect(valor).toMatch(/border:\s*0/);
    expect(valor).toMatch(/padding:\s*0/);
    expect(valor).toMatch(/margin:\s*0/);
    expect(valor).toMatch(/font:\s*inherit/);
    expect(valor).toMatch(/color:\s*inherit/);
    expect(valor).toMatch(/text-align:\s*start/);
    expect(valor).toMatch(/text-decoration:\s*underline dotted/);
    expect(valor).toMatch(/cursor:\s*help/);
    const foco = regla(".fiori-kpi__valor:focus-visible");
    expect(foco).toMatch(/outline:\s*2px solid var\(--cds-focus\)/);
    expect(foco).toMatch(/outline-offset:\s*2px/);
  });

  test("los indicadores recortan con elipsis cada texto", () => {
    expect(regla(".fiori-kpi")).toMatch(/min-inline-size:\s*0/);
    const textos = regla(".fiori-kpi__titulo,\n.fiori-kpi__meta,\n.fiori-kpi__actual,\n.fiori-kpi__delta");
    expect(textos).toMatch(/text-overflow:\s*ellipsis/);
  });

  // Recorrido de medición del 2026-11-28 (1366 px): el texto de ayuda de «Fecha de la revisión» quedaba en una columna de
  // 142 px (la del campo en línea de Carbon), salía de la barra de 48 px y se montaba sobre la explicación del PDF; además
  // la explicación del PDF tenía renglón propio y la lista de hallazgos bajaba a mitad de la ventana.
  test("la barra de fecha y archivo mide 48 px como mínimo y parte en renglones (no recorta ni se monta sobre lo de arriba)", () => {
    const barra = regla(".visor__barra");
    expect(barra).toMatch(/min-block-size:\s*3rem/);
    expect(barra).not.toMatch(/(^|[\s;])block-size:\s*3rem/);
    expect(barra).toMatch(/flex-wrap:\s*wrap/);
    expect(barra).toMatch(/align-items:\s*center/);
  });

  test("el texto de ayuda de la fecha ocupa el hueco que queda al lado del campo, no una columna de 142 px", () => {
    const fecha = regla(".visor__fecha");
    expect(fecha).toMatch(/inline-size:\s*auto/);
    expect(fecha).toMatch(/min-inline-size:\s*0/);
    const ayuda = regla(".visor__fecha .cds--text-input__label-helper-wrapper:last-of-type");
    expect(ayuda).toMatch(/max-inline-size:\s*none/);
    expect(ayuda).toMatch(/min-inline-size:\s*0/);
  });

  test("«Descargar PDF» y su explicación comparten renglón: la explicación a la izquierda del botón", () => {
    expect(regla(".visor__descarga")).toMatch(/flex-direction:\s*row/);
    expect(regla(".visor__descarga-nota")).toMatch(/order:\s*-1/);
  });

  test("el título, la explicación y la barra del Libro de la empresa llevan el margen lateral de las demás pantallas (1,75 rem)", () => {
    expect(regla(".silice-pagina-libro > h1")).toMatch(/padding:\s*0\.5rem 1\.75rem 0\.75rem/);
    expect(regla(".silice-pagina-libro > p")).toMatch(/padding-inline:\s*1\.75rem/);
    expect(regla(".silice-pagina-libro .visor__barra")).toMatch(/margin-inline:\s*1\.75rem/);
  });

  test("solo el cuerpo de la lista desplaza: el encabezado y los filtros quedan fijos", () => {
    expect(regla(".visor__lista")).toMatch(/overflow:\s*hidden/);
    expect(regla(".lista-hallazgos__cuerpo")).toMatch(/overflow-y:\s*auto/);
    expect(regla(".lista-hallazgos__cabecera")).toMatch(/flex:\s*none/);
  });

  test("el halo amarillo lleva un segundo contorno oscuro de 1 px (m1)", () => {
    const r = regla(".halo--advertencia");
    expect(r).toMatch(/box-shadow:\s*inset 0 0 0 3px var\(--cds-text-primary\)/);
    expect(regla(".halo--advertencia.halo--elegido")).toMatch(/box-shadow:\s*inset 0 0 0 4px var\(--cds-text-primary\)/);
  });

  test("la descripcion de la lista se recorta a 3 lineas y solo la fila elegida la muestra completa (M5)", () => {
    expect(regla(".hallazgo__descripcion")).toMatch(/-webkit-line-clamp:\s*3/);
    expect(regla(".lista-hallazgos__fila--elegida .hallazgo__descripcion")).toMatch(/-webkit-line-clamp:\s*unset/);
  });

  test("el esqueleto de carga no hace desplazar la pagina: recorta lo suyo, no lo de la franja (B1 sin overflow en .visor)", () => {
    expect(regla(".visor__esqueleto")).toMatch(/overflow:\s*hidden/);
    expect(regla(".visor__esqueleto-hoja")).toMatch(/overflow:\s*hidden/);
  });

  test("las pestanas con conteo, el cargando y la ranura de la cabecera tienen estilo (M2, m4, M3)", () => {
    expect(regla(".pestana__conteo")).toMatch(/display:\s*inline-flex/);
    expect(regla(".visor__esqueleto-lienzo")).toMatch(/background:\s*var\(--cds-skeleton-background\)/);
    expect(regla(".silice-cabecera__libro")).toMatch(/flex:\s*1 1 0/);
  });

  test("el signo del triangulo amarillo va con la tinta principal", () => {
    const r = regla('.icono-sev[data-icono=WarningAltFilled] [data-icon-path=inner-path]');
    expect(r).toMatch(/fill:\s*var\(--cds-text-primary\)/);
    expect(r).toMatch(/opacity:\s*1/);
  });
});

describe("zoom de la hoja (estilos)", () => {
  test("la fila de pestanas y zoom no crece ni desborda: las pestanas ceden y el control no se encoge", () => {
    expect(regla(".visor__pestanas")).toMatch(/display:\s*flex/);
    expect(regla(".visor__pestanas")).toMatch(/flex:\s*none/);
    expect(regla(".visor__pestanas > .cds--tabs")).toMatch(/min-inline-size:\s*0/);
    expect(regla(".zoom-hoja")).toMatch(/flex:\s*none/);
  });

  test("el panel de la pestana elegida (D-5) ocupa el alto que queda y no hace crecer la hoja", () => {
    const panel = regla(".visor__panel");
    expect(panel).toMatch(/display:\s*flex/);
    expect(panel).toMatch(/flex-direction:\s*column/);
    expect(panel).toMatch(/flex:\s*1 1 auto/);
    expect(panel).toMatch(/min-block-size:\s*0/);
  });

  test("el valor del zoom no baila: cifras tabulares y ancho minimo", () => {
    const r = regla(".zoom-hoja__valor");
    expect(r).toMatch(/font-variant-numeric:\s*tabular-nums/);
    expect(r).toMatch(/min-inline-size:\s*3\.5rem/);
  });

  test("lo dibujado cuando no es el zoom propio va visible, en secundario y sin partirse", () => {
    const r = regla(".zoom-hoja__dibujado");
    expect(r).toMatch(/color:\s*var\(--silice-texto-secundario\)/);
    expect(r).toMatch(/white-space:\s*nowrap/);
    expect(regla(".zoom-hoja__valor")).toMatch(/flex-direction:\s*column/);
  });

  test("el boton en su tope se ve inactivo con tokens, sin perder el foco", () => {
    const r = regla(".zoom-hoja__boton[aria-disabled=true]");
    expect(r).toMatch(/var\(--cds-/);
    expect(r).toMatch(/cursor:\s*not-allowed/);
  });

  test("el control no usa colores a mano ni animacion propia (el movimiento reducido ya es global)", () => {
    const desde = css.indexOf(".visor__pestanas");
    const hasta = css.indexOf(".zoom-hoja__boton[aria-disabled");
    const propio = css.slice(desde, hasta + 200);
    expect(propio).not.toMatch(/#[0-9a-fA-F]{3,8}\b/);
    expect(propio).not.toMatch(/transition|animation/);
  });
});

// Contraste WCAG 2.1 entre dos colores #rrggbb.
function luminancia(hex: string): number {
  const canales = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * canales[0] + 0.7152 * canales[1] + 0.0722 * canales[2];
}
function contraste(a: string, b: string): number {
  const [claro, oscuro] = [luminancia(a), luminancia(b)].sort((x, y) => y - x);
  return (claro + 0.05) / (oscuro + 0.05);
}

describe("contraste del triangulo amarillo (DESIGN.md)", () => {
  // yellow-30 de Carbon (#f1c21b) y gray-100 (#161616), los valores que fija DESIGN.md.
  test("el signo oscuro sobre el amarillo pasa 4,5:1 y el amarillo solo sobre blanco no pasa ni 3:1", () => {
    expect(contraste("#161616", "#f1c21b")).toBeGreaterThan(4.5);
    expect(contraste("#f1c21b", "#ffffff")).toBeLessThan(3);
    expect(contraste("#f1c21b", "#f4f4f4")).toBeLessThan(3);
  });
});
