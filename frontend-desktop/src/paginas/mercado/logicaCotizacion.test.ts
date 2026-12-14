import { describe, expect, test } from "vitest";
import {
  deLineas,
  explicacionDeUnidades,
  extensionesDe,
  formatosEscritos,
  monedaLeida,
  resaltarPrecio,
  textoDeLaEntrada,
  textoSinLectura,
} from "./logicaCotizacion";

// «Leer cotización» (capacidad A, T10). Lógica pura, sin React. Oráculos escritos a mano; cotizaciones y proveedores
// ficticios. Ningún monto se calcula: el resaltado compara texto, y el precio que se envía es el que dijo la API.

describe("el texto de por qué no hay lectura automática", () => {
  test("cada categoría dice su causa en llano y manda a teclear", () => {
    const esperado: [Parameters<typeof textoSinLectura>[0], RegExp][] = [
      ["apagado", /apagada.*administrador/],
      ["no_autorizado", /no autorizó enviar sus cotizaciones fuera de este equipo/],
      ["sin_conexion", /no hay conexión/i],
      ["tope_mensual", /tope de gasto del mes/],
      ["clave_invalida", /clave.*no es válida/],
      ["tope_de_tiempo", /tardó más de lo permitido/],
      ["otro", /no puede leer cotizaciones/],
    ];
    for (const [categoria, patron] of esperado) {
      const texto = textoSinLectura(categoria);
      expect(texto, categoria ?? "").toMatch(patron);
      expect(texto, categoria ?? "").toMatch(/teclee la observación/i);
    }
  });

  test("la causa de la empresa dice lo que pasa sin jerga (H5)", () => {
    expect(textoSinLectura("no_autorizado")).toBe(
      "La empresa no autorizó enviar sus cotizaciones fuera de este equipo, y Sílice todavía no puede leerlas aquí. Teclee la observación.",
    );
  });

  test("sin categoría conocida da el texto general, nunca vacío", () => {
    expect(textoSinLectura(null)).toMatch(/no puede leer cotizaciones/);
  });

  test("no usa jerga del proyecto («D2», «proveedor», «IA», «modelo») ni tutea", () => {
    for (const c of ["apagado", "no_autorizado", "sin_conexion", "tope_mensual", "clave_invalida", "otro", "tope_de_tiempo", null] as const) {
      expect(textoSinLectura(c)).not.toMatch(/\bD2\b|\bproveedor\b|\bIA\b|\bmodelo\b|\btu\b|\bpuedes\b/i);
    }
  });
});

describe("la moneda que dice el texto de una línea rechazada (S3)", () => {
  test("reconoce la sigla, el símbolo y el nombre de cada moneda", () => {
    expect(monedaLeida("USD 12")).toBe("USD");
    expect(monedaLeida("US$ 5,50")).toBe("USD");
    expect(monedaLeida("$ 12,50")).toBe("USD");
    expect(monedaLeida("12 dólares")).toBe("USD");
    expect(monedaLeida("Bs. 1.200,00")).toBe("Bs");
    expect(monedaLeida("Bs 12")).toBe("Bs");
    expect(monedaLeida("1.200 bolívares")).toBe("Bs");
  });

  test("sin moneda dicha, o con las dos, no adivina", () => {
    expect(monedaLeida("12,50")).toBeUndefined();
    expect(monedaLeida(null, null)).toBeUndefined();
    expect(monedaLeida("Bs 1.200 (USD 30)")).toBeUndefined();
    expect(monedaLeida("12,50", "Mezcladora: precio a convenir")).toBeUndefined();
  });

  test("junta varios textos y vale si todos coinciden en una sola moneda", () => {
    expect(monedaLeida("12,50", "Cabilla 1/2 a USD 12 c/u")).toBe("USD");
    expect(monedaLeida("Bs 12", "Cabilla a Bs 12")).toBe("Bs");
    expect(monedaLeida("USD 12", "Cabilla a Bs 400")).toBeUndefined();
  });

  test("no confunde una palabra que solo contiene las letras (\"absoluto\", \"ibs\")", () => {
    expect(monedaLeida("precio absoluto 12")).toBeUndefined();
  });
});

describe("la unidad del insumo junto a la de la cotización (P11)", () => {
  test("sin insumo elegido dice la de la cotización y que verá la suya", () => {
    expect(explicacionDeUnidades("kg", null)).toEqual({
      texto: "Unidad de la cotización: kg. Al elegir el insumo verá la suya.",
      advierte: false,
    });
  });

  test("distintas: lo dice con las dos y avisa que entra sin convertir", () => {
    const r = explicacionDeUnidades("kg", { unidad: "saco" });
    expect(r.advierte).toBe(true);
    expect(r.texto).toBe(
      "La cotización dice «kg» y su insumo se mide en «saco»: el precio entra sin convertir. Revise antes de aceptar.",
    );
  });

  test("iguales sin mirar mayúsculas, tildes ni «m2» frente a «m²»", () => {
    expect(explicacionDeUnidades("M2", { unidad: "m²" }).advierte).toBe(false);
    expect(explicacionDeUnidades("Día", { unidad: "dia" }).advierte).toBe(false);
    expect(explicacionDeUnidades("saco", { unidad: "saco" })).toEqual({
      texto: "Unidad: saco, igual en la cotización y en su insumo.",
      advierte: false,
    });
  });

  test("la presenta como se lee («m3» es «m³»)", () => {
    expect(explicacionDeUnidades("m3", { unidad: "kg" }).texto).toContain("«m³»");
  });

  test("si la cotización no dice la unidad, no avisa pero lo dice", () => {
    expect(explicacionDeUnidades(null, { unidad: "saco" })).toEqual({
      texto: "La cotización no dice la unidad; su insumo se mide en «saco».",
      advierte: false,
    });
    expect(explicacionDeUnidades(null, null).texto).toBe("La cotización no dice la unidad. Al elegir el insumo verá la suya.");
  });

  test("si el insumo no tiene unidad en el catálogo, tampoco avisa", () => {
    expect(explicacionDeUnidades("kg", { unidad: null })).toEqual({
      texto: "Su insumo no tiene unidad en el catálogo; la cotización dice «kg».",
      advierte: false,
    });
  });
});

describe("el precio resaltado dentro del fragmento citado", () => {
  const segmentos = (fragmento: string, precio: string) => resaltarPrecio(fragmento, precio).map((s) => [s.texto, s.resaltado]);

  test("con coma decimal y punto de miles", () => {
    expect(segmentos("Bs 1.250,00 c/u", "1250.00")).toEqual([
      ["Bs ", false],
      ["1.250,00", true],
      [" c/u", false],
    ]);
  });

  test("resalta el precio y no la cantidad", () => {
    expect(segmentos("Cemento 25 sacos a 12,5 Bs", "12.5")).toEqual([
      ["Cemento 25 sacos a ", false],
      ["12,5", true],
      [" Bs", false],
    ]);
  });

  test("la forma anglosajona de la cotización también se reconoce", () => {
    expect(segmentos("USD 1,250.00 por saco", "1250.00")).toEqual([
      ["USD ", false],
      ["1,250.00", true],
      [" por saco", false],
    ]);
  });

  test("el punto que cierra la frase no es parte del precio", () => {
    expect(segmentos("Total a pagar 30.", "30")).toEqual([
      ["Total a pagar ", false],
      ["30", true],
      [".", false],
    ]);
  });

  test("sin coincidencia, el fragmento queda entero y sin resaltar", () => {
    expect(segmentos("precio a convenir", "10.00")).toEqual([["precio a convenir", false]]);
  });

  test("los ceros de más no impiden reconocerlo (10 es 10,00)", () => {
    expect(segmentos("Saco: 10 Bs", "10.00")).toEqual([
      ["Saco: ", false],
      ["10", true],
      [" Bs", false],
    ]);
  });

  test("un fragmento vacío da un segmento vacío, no falla", () => {
    expect(segmentos("", "10.00")).toEqual([]);
  });
});

describe("textos cortos", () => {
  test("líneas, en singular y plural con punto de miles", () => {
    expect(deLineas(0)).toBe("ninguna línea");
    expect(deLineas(1)).toBe("1 línea");
    expect(deLineas(3)).toBe("3 líneas");
    expect(deLineas(1200)).toBe("1.200 líneas");
  });

  test("a dónde va la cotización antes de enviar", () => {
    expect(textoDeLaEntrada({ destino: "este equipo", envia_fuera_del_equipo: false })).toBe(
      "La cotización se lee en este equipo y no sale de él.",
    );
    expect(textoDeLaEntrada({ destino: "Servicio Ficticio de IA", envia_fuera_del_equipo: true })).toBe(
      "La cotización se envía a Servicio Ficticio de IA y sale de este equipo.",
    );
    expect(textoDeLaEntrada({ destino: null, envia_fuera_del_equipo: null })).toBe("La cotización se lee en este equipo.");
  });

  test("las extensiones que admite el archivo según los formatos de la API", () => {
    expect(extensionesDe(["texto", "pdf"])).toEqual([".pdf"]);
    expect(extensionesDe(["texto", "pdf", "png", "jpeg"])).toEqual([".pdf", ".png", ".jpg", ".jpeg"]);
    expect(extensionesDe(["texto"])).toEqual([]);
  });

  test("los formatos de archivo se dicen en una frase: «PDF, PNG o JPEG»", () => {
    expect(formatosEscritos(["texto", "pdf", "png", "jpeg"])).toBe("PDF, PNG o JPEG");
    expect(formatosEscritos(["texto", "pdf", "png"])).toBe("PDF o PNG");
    expect(formatosEscritos(["texto", "pdf"])).toBe("PDF");
    expect(formatosEscritos(["texto"])).toBe("");
  });
});
