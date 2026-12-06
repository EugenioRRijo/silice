import { describe, expect, test } from "vitest";

// Revisión visual de los gráficos en claro y oscuro (T3, 2026-11-28). Carbon Charts pone en `.cds--chart-holder` su propia
// tabla de tokens (`--cds-*` del tema white o g100, según la opción `theme`) y eso tapa la de Sílice, que vive en :root y en
// `.cds--g10` (tokens.scss): dentro del gráfico el fondo del área de trazado era blanco o #161616 sobre una hoja crema o
// #1C1A18, el título y los ejes salían en el gris frío de Carbon, la cuadrícula en #E0E0E0 o #393939, el globo en blanco o
// #393939 y el hueco de cada punto en #F4F4F4 o #262626. jsdom no calcula CSS: se lee la regla del fuente y el efecto se
// midió en navegador (1366 x 768, letra normal).
interface Fs {
  readFileSync(ruta: string, codificacion: string): string;
}
const nodo = (
  globalThis as unknown as { process: { cwd(): string; getBuiltinModule(nombre: "node:fs"): Fs } }
).process;
const fuente = nodo
  .getBuiltinModule("node:fs")
  .readFileSync(`${nodo.cwd()}/src/comun/comun.scss`, "utf-8")
  .replace(/\/\*[\s\S]*?\*\//g, "")
  .replace(/\/\/.*$/gm, "");

// El selector y el cuerpo de la regla cuyo selector contiene `.cds--chart-holder` y declara `--cds-grid-bg`.
function reglaDeLosTokensDelGrafico(): { selector: string; cuerpo: string } {
  for (const m of fuente.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (m[1]!.includes(".cds--chart-holder") && m[2]!.includes("--cds-grid-bg")) {
      return { selector: m[1]!.trim(), cuerpo: m[2]! };
    }
  }
  throw new Error("falta la regla de los tokens de Sílice dentro de .cds--chart-holder");
}

function declaracion(cuerpo: string, propiedad: string): string | null {
  const m = new RegExp(`${propiedad}:\\s*([^;]+);`).exec(cuerpo);
  return m ? m[1]!.trim() : null;
}

describe("los gráficos de Carbon leen los tokens de Sílice, no la tabla del tema white o g100", () => {
  const { selector, cuerpo } = reglaDeLosTokensDelGrafico();

  test("la regla pesa más que `.cds--chart-holder[data-carbon-theme=g100]` y cubre también al holder sin tema", () => {
    // (0,2,0) del tema de Carbon contra (0,2,1) de `html .cds--chart-holder[...]`: gana por especificidad, no por orden.
    expect(selector).toMatch(/^html \.cds--chart-holder\[data-carbon-theme\]/);
    expect(selector).toMatch(/html \.cds--chart-holder(,|$)/);
  });

  test("el área de trazado es la hoja: ni el blanco del tema white ni el #161616 del g100", () => {
    expect(declaracion(cuerpo, "--cds-grid-bg")).toBe("var(--silice-hoja)");
  });

  test("la cuadrícula y el contorno del área son la línea fina de la cara", () => {
    expect(declaracion(cuerpo, "--cds-layer-accent-01")).toBe("var(--silice-linea)");
  });

  test("el título, los ejes y las leyendas siguen a las tintas de la cara", () => {
    expect(declaracion(cuerpo, "--cds-text-primary")).toBe("var(--silice-t1)");
    expect(declaracion(cuerpo, "--cds-text-secondary")).toBe("var(--silice-t2)");
  });

  test("el globo es la capa alzada y el hueco de cada punto es la hoja", () => {
    expect(declaracion(cuerpo, "--cds-layer-02")).toBe("var(--silice-alzado)");
    expect(declaracion(cuerpo, "--cds-layer-01")).toBe("var(--silice-hoja)");
  });

  // El globo de Producción y de Mercado pone la cifra en un <strong>: dentro de un globo angosto «3.100,00 Bs» se partía
  // en dos líneas y la unidad quedaba sola.
  test("la cifra del globo no se parte entre el número y su unidad", () => {
    const m = /html \.cds--cc--tooltip strong\s*\{([^{}]*)\}/.exec(fuente);
    expect(m, "falta la regla del <strong> del globo").not.toBeNull();
    expect(m![1]).toMatch(/white-space:\s*nowrap/);
  });

  test("ninguna declaración lleva un color suelto: todo sale de un token", () => {
    expect(cuerpo).not.toMatch(/#[0-9a-fA-F]{3,8}\b|rgba?\(/);
    for (const m of cuerpo.matchAll(/--cds-[a-z0-9-]+:\s*([^;]+);/g)) {
      expect(m[1]!.trim(), m[0]).toMatch(/^var\(--silice-[a-z0-9-]+\)$/);
    }
  });
});
