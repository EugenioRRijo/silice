// «La interfaz no calcula montos»: en las carpetas y archivos de montos, ESLint prohíbe convertir una cifra con `Number(`,
// `parseFloat`, `parseInt`, `toFixed` o el `+` unario (C3). Esta prueba ejecuta ESLint de verdad sobre texto con el mismo
// `eslint.config.js` del proyecto: si alguien quita la regla o la lista de carpetas, falla aquí. Sustituye a las
// expresiones regulares que repetían 14 pruebas de componentes. (Corre en el entorno de siempre: el `setup.ts` común pide
// `window`, así que no se le puede pedir el entorno node.)
import { ESLint } from "eslint";
import { describe, expect, test } from "vitest";

const MENSAJE = "Los montos viajan como texto: use formatoEsVe o leerCifra, nunca Number.";

async function mensajesDe(codigo: string, rutaDelArchivo: string): Promise<string[]> {
  const eslint = new ESLint();
  const [resultado] = await eslint.lintText(codigo, { filePath: rutaDelArchivo });
  return (resultado?.messages ?? []).filter((m) => m.ruleId === "no-restricted-syntax").map((m) => m.message);
}

// Carpetas y archivos que vigilaban las pruebas con expresiones regulares, y los módulos de la frontera con la API que
// leen montos como texto.
const VIGILADOS = [
  "src/paginas/hoja/x.ts",
  "src/paginas/versiones/x.ts",
  "src/paginas/mercado/x.tsx",
  "src/bienvenida/x.ts",
  "src/comun/CampoConBusqueda.tsx",
  "src/comun/logicaBusqueda.ts",
  "src/paginas/control/AntesYDespues.tsx",
  "src/api/mercado.ts",
  "src/api/librosAuditoria.ts",
];

describe("ESLint prohíbe convertir montos con Number en sus carpetas", () => {
  test("Number(precio) en la Hoja da un mensaje de no-restricted-syntax, y en el marco no da ninguno", async () => {
    expect(await mensajesDe("const x = Number(precio);", "src/paginas/hoja/x.ts")).toEqual([MENSAJE]);
    expect(await mensajesDe("const x = Number(precio);", "src/marco/x.ts")).toEqual([]);
  });

  test("el + unario, parseFloat, parseInt, Number.parseFloat y toFixed también, en cada carpeta vigilada", async () => {
    const conversiones = [
      "const y = +total;",
      "const y = parseFloat(total);",
      "const y = parseInt(total, 10);",
      "const y = Number.parseFloat(total);",
      "const y = Number.parseInt(total, 10);",
      "const y = total.toFixed(2);",
    ];
    for (const ruta of VIGILADOS) {
      for (const codigo of conversiones) {
        expect(await mensajesDe(codigo, ruta), `${ruta}: ${codigo}`).toEqual([MENSAJE]);
      }
    }
  });

  test("lo que no convierte una cifra no se prohíbe: Number.isInteger, la suma binaria y la concatenación", async () => {
    const permitido = "const a = Number.isInteger(n); const b = c + d; const e = `${f}` + g; const h = -i;";
    expect(await mensajesDe(permitido, "src/paginas/hoja/x.ts")).toEqual([]);
  });

  test("las pruebas de esas carpetas quedan fuera (leen y comparan números a propósito)", async () => {
    expect(await mensajesDe("const x = Number(precio);", "src/paginas/hoja/x.test.ts")).toEqual([]);
    expect(await mensajesDe("const x = Number(precio);", "src/api/mercado.test.ts")).toEqual([]);
  });
});
