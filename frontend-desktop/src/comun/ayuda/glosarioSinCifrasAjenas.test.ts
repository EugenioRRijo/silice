import { describe, expect, test } from "vitest";
import { GLOSARIO } from "./textos";

// RF-187: el glosario de la Ayuda no lleva normas ni cifras que Sílice no aplique. Dos vigilancias y una comprobación contra el
// código, con oráculos escritos a mano (leyendo cada definición el 2026-12-09), no sacados del catálogo:
//   1. las cifras que aparecen en cada definición son exactamente estas (una cifra nueva obliga a decir de dónde sale);
//   2. los nombres de normas, instituciones y siglas que aparecen son exactamente estos, y ninguna norma legal se cita como
//      regla (la única mención legal, la Gaceta, es el consejo de cotejar un indicio);
//   3. cada cifra que afirma algo del programa (no un ejemplo) está en el código que la aplica.
// Cada línea de las tablas dice dónde se aplica la cifra o por qué es un ejemplo.

interface Fs {
  readFileSync(ruta: string, codificacion: string): string;
}
const nodo = (globalThis as unknown as { process: { cwd(): string; getBuiltinModule(nombre: "node:fs"): Fs } }).process;
const fs = nodo.getBuiltinModule("node:fs");
const raizDelRepo = `${nodo.cwd()}/..`;
const codigo = (ruta: string): string => fs.readFileSync(`${raizDelRepo}/${ruta}`, "utf-8");

// Una cifra: dígitos con coma o punto, con su «%» si lo lleva; no cuenta lo pegado a una letra (P50, P80).
const CIFRA = /(?<![\p{L}\d])\d[\d.,]*(?:\s?%)?/gu;

function cifrasDe(texto: string): string[] {
  return [...texto.matchAll(CIFRA)].map((m) => m[0].replace(/[.,]+$/, "").replace(/\s%$/, " %"));
}

// Por id: las cifras de su definición, en el orden en que se leen.
const CIFRAS_ESPERADAS: Readonly<Record<string, readonly string[]>> = {
  aace: ["3"], // «clase 3»: aplicacion/composicion/evaluacion.py compara contra la clase 3 de AACE
  "clave-de-firma": ["256"], // «SHA-256»: seguridad/firma.py
  "comprobacion-hacia-atras": ["80 %"], // el P80 de la proyección: aplicacion/riesgo/comprobacion.py (dentro = real <= P80)
  cpi: ["1,00", "1,00"], // umbral de lectura de EV / AC: core/budget/valor_ganado.py
  "cuartil-y-mediana": ["25 %"], // primer cuartil: aplicacion/mercado.py (_Q1)
  "depreciacion-equipo": ["0", "1", "0,005"], // rango (0, 1] de core/contracts/apu.py; 0,005 es un ejemplo
  "factor-km": ["1,15", "15 %"], // ejemplo aritmético: 1,15 es un aumento del 15 %
  fcas: ["6,00", "600 %"], // ejemplo de escritura (fracción); el valor lo pone quien administra (RF-187, catalogo.test.ts)
  iva: ["16 %"], // aplicacion/impuestos.py (ALICUOTA_IVA)
  "p50-p80": ["8", "10"], // «8 de cada 10» = el percentil 80: aplicacion/riesgo/proyeccion.py (PERCENTILES_POR_DEFECTO)
  simulacion: ["2.000"], // aplicacion/riesgo/proyeccion.py (TRAYECTORIAS)
  spi: ["1,00", "1,00"], // umbral de lectura de EV / PV: core/budget/valor_ganado.py
  "valor-ganado": ["1"], // «por debajo de 1»: los dos índices, SPI y CPI
};

// Siglas y nombres propios que aparecen en el TEXTO de las definiciones (los términos, como «AACE» o «IVA», son su título y no
// cuentan), con lo que Sílice hace con cada uno.
const SIGLAS_ESPERADAS = [
  "AC", // costo real, del valor ganado
  "APU", // el desglose de la partida
  "BAC", // presupuesto total de la línea base
  "BCV", // índices y tasa que Sílice importa
  "CPI",
  "EV",
  "INPC", // serie del BCV que Sílice importa
  "PV",
  "SHA", // SHA-256 de la clave de firma
  "SPI",
  "USD", // la tasa del BCV convierte entre Bs y USD
] as const;

// Una norma legal o técnica nombrada: ley, decreto, Gaceta, artículo, resolución, COVENIN, LOTTT, ISO, ASTM, IEEE.
const NORMA = /(?<![\p{L}\d])(ley(?:es)?|decretos?|gaceta|art[ií]culos?|resoluci[oó]n|covenin|lottt|iso|astm|ieee|norma(?:s|tiva)?)(?![\p{L}\d])/giu;

const SIGLA = /(?<![\p{L}\d])[A-ZÁÉÍÓÚÑ]{2,}(?![\p{L}\d])/gu;

describe("RF-187: el glosario no lleva cifras ni normas que Sílice no aplique", () => {
  test("las cifras de cada definición son exactamente las de la tabla", () => {
    const halladas: Record<string, string[]> = {};
    for (const t of GLOSARIO) {
      const cifras = cifrasDe(t.definicion);
      if (cifras.length > 0) halladas[t.id] = cifras;
    }
    expect(halladas).toEqual(CIFRAS_ESPERADAS);
  });

  test("las siglas y nombres propios que se citan son exactamente los de la tabla", () => {
    const halladas = new Set(GLOSARIO.flatMap((t) => [...t.definicion.matchAll(SIGLA)].map((m) => m[0])));
    expect([...halladas].sort()).toEqual([...SIGLAS_ESPERADAS].sort());
  });

  test("ninguna definición cita una norma legal o técnica como regla; solo la Gaceta, para cotejar un indicio", () => {
    const citas = GLOSARIO.flatMap((t) => [...t.definicion.matchAll(NORMA)].map((m) => `${t.id}: ${m[0]}`));
    expect(citas).toEqual(["reajuste: Gaceta"]);
    const reajuste = GLOSARIO.find((t) => t.id === "reajuste")!.definicion;
    expect(reajuste).toContain("es un indicio y hay que cotejarlo con la Gaceta");
  });

  test("el reconocedor de cifras y de normas ve lo que debe y deja pasar P50 y P80", () => {
    expect(cifrasDe("Vale 1,00 o más; el 16 % y unas 2.000 veces (P50, P80, SHA-256).")).toEqual(["1,00", "16 %", "2.000", "256"]);
    expect([..."según el artículo 114 de la LOTTT y la Ley del IVA".matchAll(NORMA)].map((m) => m[0])).toEqual(["artículo", "LOTTT", "Ley"]);
    expect([..."una cifra normal y la normalización".matchAll(NORMA)]).toHaveLength(0);
  });

  describe("cada cifra que afirma algo del programa está en el código que la aplica", () => {
    test("IVA: la alícuota general es 0,16, sobre el total (aplicacion/impuestos.py)", () => {
      expect(codigo("aplicacion/impuestos.py")).toMatch(/ALICUOTA_IVA = Constante\(\s*"iva_general",\s*"Alícuota general del IVA",\s*Decimal\("0\.16"\)/);
    });

    test("Riesgo: 2.000 trayectorias por proyección y percentiles 50 y 80 por defecto (aplicacion/riesgo/proyeccion.py)", () => {
      const proyeccion = codigo("aplicacion/riesgo/proyeccion.py");
      expect(proyeccion).toContain('Constante("RV-1", "Trayectorias por proyección", Decimal(2000)');
      expect(proyeccion).toContain("PERCENTILES_POR_DEFECTO = (50, 80)");
      expect(proyeccion).toContain("reserva = P80 − total base");
    });

    test("Riesgo: la cobertura de la comprobación es el porcentaje de cortes con real <= P80 (aplicacion/riesgo/comprobacion.py)", () => {
      const comprobacion = codigo("aplicacion/riesgo/comprobacion.py");
      expect(comprobacion).toContain("dentro=real <= p80");
      expect(comprobacion).toContain("cobertura=Decimal(dentro) / Decimal(len(resultados))");
    });

    test("Mercado: el primer cuartil es el 0,25 que se propone (aplicacion/mercado.py)", () => {
      expect(codigo("aplicacion/mercado.py")).toContain('_Q1 = Decimal("0.25")');
    });

    test("Equipos: la depreciación está en (0, 1] (core/contracts/apu.py)", () => {
      expect(codigo("core/contracts/apu.py")).toContain("if not Decimal(0) < self.depreciacion <= Decimal(1):");
    });

    test("Valor ganado: SPI = EV / PV y CPI = EV / AC (core/budget/valor_ganado.py)", () => {
      const vg = codigo("core/budget/valor_ganado.py");
      expect(vg).toContain("spi = ev / pv if pv > CERO else None");
      expect(vg).toContain("cpi = ev / ac if ac is not None and ac > CERO else None");
    });

    test("Componer: el precio construido se contrasta con la clase 3 de AACE (aplicacion/composicion/evaluacion.py)", () => {
      expect(codigo("aplicacion/composicion/evaluacion.py")).toContain("dentro de la clase 3 de AACE");
    });

    test("Paquete: la clave de firma se identifica por el SHA-256 de la clave pública (seguridad/firma.py)", () => {
      expect(codigo("seguridad/firma.py")).toContain("SHA-256 de la clave pública");
    });
  });
});
