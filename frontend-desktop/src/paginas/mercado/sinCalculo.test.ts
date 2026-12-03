import { describe, expect, test } from "vitest";

// La interfaz no calcula montos (Restricciones globales del plan; criterio B3 del arbitro): los precios llegan de la API
// como texto con punto y se formatean una vez; lo tecleado se envia tal cual. jsdom no recorre todos los estados de la
// pantalla: se lee el fuente, sin comentarios, como `sinJergaInterna.test.ts`.
interface Fs {
  readdirSync(carpeta: string): string[];
  readFileSync(ruta: string, codificacion: string): string;
}
const nodo = (globalThis as unknown as { process: { cwd(): string; getBuiltinModule(nombre: "node:fs"): Fs } }).process;
const fs = nodo.getBuiltinModule("node:fs");
const carpeta = `${nodo.cwd()}/src/paginas/mercado`;

// Lo que redondearia un monto o lo pasaria a otra aritmetica. Convertirlo con `Number(`, `parseFloat`, `parseInt`, `toFixed` o
// el `+` unario lo prohibe ESLint en esta carpeta (`eslint.config.js`, vigilado por `src/reglasDeLint.test.ts`).
const CALCULO = /\bMath\.|\.toPrecision\s*\(|\bBigInt\s*\(/;

function sinComentarios(fuente: string): string {
  return fuente
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .split(/\r?\n/)
    .map((linea) => linea.replace(/(^|[^:"'`])\/\/.*$/, "$1"))
    .join("\n");
}

const fuentes = fs.readdirSync(carpeta).filter((r) => /\.tsx?$/.test(r) && !/\.test\.tsx?$/.test(r));

describe("el estudio de mercado no redondea montos", () => {
  test("la guardia detecta las conversiones y deja pasar los textos", () => {
    for (const malo of ["Math.round(a)", "Math.max(a, b)", "a.toPrecision(2)", "BigInt(x)"]) {
      expect(CALCULO.test(sinComentarios(malo)), malo).toBe(true);
    }
    expect(CALCULO.test(sinComentarios('const t = formatoEsVe(precio); // Math.round(precio) no'))).toBe(false);
  });

  test("ninguna fuente de la pagina usa Math, toPrecision ni BigInt", () => {
    expect(fuentes).toEqual(expect.arrayContaining(["index.tsx", "logica.ts"])); // la guardia no recorre una lista vacia
    const conCalculo = fuentes.filter((r) => CALCULO.test(sinComentarios(fs.readFileSync(`${carpeta}/${r}`, "utf-8"))));
    expect(conCalculo).toEqual([]);
  });
});
