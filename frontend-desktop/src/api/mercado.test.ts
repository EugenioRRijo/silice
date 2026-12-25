// Las llamadas de `/v1/mercado/*` leen lo que responde la API en un solo lugar (ADR 18, A5). El oráculo es el contrato
// publicado (`docs/api.json`), no el código del navegador: las respuestas de abajo llevan exactamente las claves del
// contrato, con montos como texto con punto, y el lector los devuelve SIN convertirlos en número.
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { MONEDAS } from "../comun/monedas";
import { ErrorDeApi, fijarCsrf } from "./cliente";
import {
  afectadosDeCompra,
  anotarObservacion,
  anularObservacion,
  estudioDelLado,
  objetivosDeMercado,
  rutaDelEstudio,
  usarPrecioDeCobro,
  usarPrecioDeCompra,
} from "./mercado";

interface Fs {
  readFileSync(ruta: string, codificacion: string): string;
}
const nodo = (globalThis as unknown as { process: { cwd(): string; getBuiltinModule(nombre: "node:fs"): Fs } }).process;
const contrato = JSON.parse(nodo.getBuiltinModule("node:fs").readFileSync(`${nodo.cwd()}/../docs/api.json`, "utf-8")) as {
  components: { schemas: Record<string, { properties: Record<string, unknown> }> };
};
const clavesDelContrato = (esquema: string) => Object.keys(contrato.components.schemas[esquema]?.properties ?? {}).sort();
const claves = (objeto: object) => Object.keys(objeto).sort();

// Valores ficticios; los montos son texto exacto con punto.
const EQUIVALENCIA = {
  precio_original: "31.50",
  moneda_original: "USD",
  tasa: "36.50",
  fecha_tasa: "2026-10-20",
  fuente_tasa: "bcv:2026-10-20",
  fuente_legible: "BCV, publicación del 20/10/2026",
  convertido: "1149.75",
  moneda: "Bs",
  operacion: "×",
};
const OBSERVACION = {
  id: 5,
  fuente_tipo: "proveedor",
  fuente: "Ferretería ficticia",
  fecha: "2026-10-01",
  moneda: "Bs",
  precio: "120.50",
  nota: "",
  responsable: "ana",
  cuenta: true,
  equivalencia: null,
  sin_tasa: null,
};
const ESTADISTICAS = {
  n: 1,
  minimo: "120.50",
  q1: "120.50",
  mediana: "120.50",
  promedio: "120.50",
  maximo: "120.50",
  ids: [5],
  convertidas: 0,
  sin_tasa: 0,
  dias: 90,
};
const ESTUDIO = {
  lado: "compra",
  codigo: "CEM-GRIS",
  moneda: "Bs",
  estadisticas: ESTADISTICAS,
  propuesta: { precio: "120.50", razon: "La mediana de las observaciones." },
  piso: null,
  precio_unitario: null,
  observaciones: [OBSERVACION],
};

function json(cuerpo: unknown, estado = 200): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

describe("las llamadas del estudio de mercado", () => {
  const fetchFalso = vi.fn<typeof fetch>();
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchFalso);
    fetchFalso.mockReset();
    fijarCsrf("tok");
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    fijarCsrf(null);
  });
  const responder = (cuerpo: unknown, estado = 200) => fetchFalso.mockImplementationOnce(async () => json(cuerpo, estado));
  const rechazo = (promesa: Promise<unknown>) =>
    promesa.then(
      () => null,
      (e: unknown) => e,
    );
  const causaDe = (error: unknown) => ((error as ErrorDeApi).cause as Error).message;

  test("las respuestas de arriba tienen las claves del contrato publicado", () => {
    expect(claves(ESTUDIO)).toEqual(clavesDelContrato("EstudioRespuesta"));
    expect(claves(ESTADISTICAS)).toEqual(clavesDelContrato("EstadisticasRespuesta"));
    expect(claves(OBSERVACION)).toEqual(clavesDelContrato("ObservacionRespuesta"));
    expect(claves(EQUIVALENCIA)).toEqual(clavesDelContrato("EquivalenciaRespuesta"));
    expect(claves(ESTUDIO.propuesta)).toEqual(clavesDelContrato("api__rutas__mercado__PropuestaRespuesta"));
  });

  test("la ruta del estudio: lado, código escapado, días y la obra abierta solo si la hay", () => {
    expect(rutaDelEstudio("compra", "CEM-GRIS", "90", null)).toBe("/v1/mercado/compra/CEM-GRIS?dias=90");
    expect(rutaDelEstudio("cobro", "OBRA-04", "30", "VIV-001")).toBe("/v1/mercado/cobro/OBRA-04?dias=30&proyecto=VIV-001");
    expect(rutaDelEstudio("compra", "A/B 1", "90", null)).toBe("/v1/mercado/compra/A%2FB%201?dias=90");
  });

  test("estudioDelLado devuelve los montos como texto, sin convertir", async () => {
    responder(ESTUDIO);
    const estudio = await estudioDelLado("/v1/mercado/compra/CEM-GRIS?dias=90");
    expect(estudio).toEqual(ESTUDIO);
    expect(typeof estudio.estadisticas.mediana).toBe("string");
    expect(typeof estudio.observaciones[0]?.precio).toBe("string");
  });

  test("un estudio sin observaciones es respuesta_invalida, no una pantalla rota", async () => {
    const sinObservaciones: Record<string, unknown> = { ...ESTUDIO };
    delete sinObservaciones["observaciones"];
    responder(sinObservaciones);
    const error = await rechazo(estudioDelLado("/v1/mercado/compra/CEM-GRIS?dias=90"));
    expect(error).toBeInstanceOf(ErrorDeApi);
    expect(error).toMatchObject({ codigo: "respuesta_invalida" });
    expect(causaDe(error)).toContain("observaciones");
  });

  test("un monto que no es un decimal de máquina (número JSON o exponente) se rechaza nombrando el campo", async () => {
    responder({ ...ESTUDIO, observaciones: [{ ...OBSERVACION, precio: 120.5 }] });
    expect(causaDe(await rechazo(estudioDelLado("/v1/mercado/compra/CEM-GRIS?dias=90")))).toContain("observaciones[0].precio");
    responder({ ...ESTUDIO, estadisticas: { ...ESTADISTICAS, mediana: "1e3" } });
    expect(causaDe(await rechazo(estudioDelLado("/v1/mercado/compra/CEM-GRIS?dias=90")))).toContain("estadisticas.mediana");
  });

  test("una observación convertida trae su equivalencia y una sin tasa, su motivo", async () => {
    const convertida = { ...OBSERVACION, id: 6, moneda: "USD", equivalencia: EQUIVALENCIA };
    const sinTasa = { ...OBSERVACION, id: 7, cuenta: false, sin_tasa: "sin tasa del BCV del 03/10/2026" };
    responder({ ...ESTUDIO, observaciones: [convertida, sinTasa] });
    const estudio = await estudioDelLado("/v1/mercado/compra/CEM-GRIS?dias=90");
    expect(estudio.observaciones[0]?.equivalencia).toEqual(EQUIVALENCIA);
    expect(estudio.observaciones[1]?.sin_tasa).toBe("sin tasa del BCV del 03/10/2026");
  });

  test("anotarObservacion envía el cuerpo tal cual, con su moneda, y devuelve el id; sin id es respuesta_invalida", async () => {
    const cuerpo = {
      lado: "compra" as const,
      codigo: "CEM-GRIS",
      fuente_tipo: "cotizacion",
      fuente: "X",
      fecha: "2026-10-01",
      precio: "31,50",
      moneda: "USD" as const,
      nota: "",
    };
    // RF-230: el cuerpo que arma el front tiene exactamente las claves de `ObservacionNueva` del contrato publicado.
    expect(claves(cuerpo)).toEqual(clavesDelContrato("ObservacionNueva"));
    responder({ id: 7 }, 201);
    expect(await anotarObservacion(cuerpo)).toEqual({ id: 7 });
    expect(fetchFalso.mock.calls[0]?.[0]).toBe("/v1/mercado/observaciones");
    expect(fetchFalso.mock.calls[0]?.[1]?.body).toBe(JSON.stringify(cuerpo));
    responder({}, 201);
    expect(await rechazo(anotarObservacion(cuerpo))).toMatchObject({ codigo: "respuesta_invalida" });
  });

  test("anularObservacion usa la ruta de la observación y lee quién la anuló", async () => {
    responder({ id: 5, anulada_por: 8 });
    expect(await anularObservacion(5)).toEqual({ id: 5, anulada_por: 8 });
    expect(fetchFalso.mock.calls[0]?.[0]).toBe("/v1/mercado/observaciones/5/anular");
    responder({ id: 5 });
    expect(await rechazo(anularObservacion(5))).toMatchObject({ codigo: "respuesta_invalida" });
  });

  test("afectadosDeCompra lee la lista de APU; un texto suelto es respuesta_invalida", async () => {
    responder({ apus: ["OBRA-02", "OBRA-04"] });
    expect(await afectadosDeCompra("CEM-GRIS")).toEqual({ apus: ["OBRA-02", "OBRA-04"] });
    expect(fetchFalso.mock.calls[0]?.[0]).toBe("/v1/mercado/compra/CEM-GRIS/afectados");
    responder({ apus: "OBRA-02" });
    expect(await rechazo(afectadosDeCompra("CEM-GRIS"))).toMatchObject({ codigo: "respuesta_invalida" });
  });

  test("usarPrecioDeCompra: corte y equivalencia son opcionales; usarPrecioDeCobro lee el precio como texto", async () => {
    responder({ lista: "Lista de la carpeta al 26/10/2026" });
    expect(await usarPrecioDeCompra("CEM-GRIS", { precio: "20.00", observacion_id: null })).toEqual({
      lista: "Lista de la carpeta al 26/10/2026",
    });
    expect(fetchFalso.mock.calls[0]?.[0]).toBe("/v1/mercado/compra/CEM-GRIS/usar");
    responder({ lista: "L", corte: null, equivalencia: EQUIVALENCIA });
    expect((await usarPrecioDeCompra("CEM-GRIS", { precio: "20.00", observacion_id: 5 })).equivalencia).toEqual(EQUIVALENCIA);
    responder({ codigo: "OBRA-04", precio: "1980.00", moneda: "Bs" });
    expect(await usarPrecioDeCobro("OBRA-04", { precio: "1980.00", observaciones: [5] })).toEqual({
      codigo: "OBRA-04",
      precio: "1980.00",
      moneda: "Bs",
    });
    expect(fetchFalso.mock.calls[2]?.[0]).toBe("/v1/mercado/cobro/OBRA-04/usar");
    responder({ codigo: "OBRA-04", precio: 1980, moneda: "Bs" });
    expect(await rechazo(usarPrecioDeCobro("OBRA-04", { precio: "1980.00", observaciones: [5] }))).toMatchObject({
      codigo: "respuesta_invalida",
    });
  });

  test("objetivosDeMercado lee margen nulo, equivalencia y sin_tasa opcionales", async () => {
    const objetivo = { codigo: "OBRA-04", precio: "1980.00", moneda: "Bs", margen: "-4.6" };
    responder({
      objetivos: [objetivo, { ...objetivo, codigo: "OBRA-05", margen: null, equivalencia: EQUIVALENCIA, sin_tasa: null }],
    });
    const { objetivos } = await objetivosDeMercado("/v1/mercado/objetivos?partidas=OBRA-04,OBRA-05&pu=&moneda=Bs");
    expect(objetivos.map((o) => [o.codigo, o.margen])).toEqual([
      ["OBRA-04", "-4.6"],
      ["OBRA-05", null],
    ]);
    responder({ objetivos: [{ ...objetivo, margen: -4.6 }] });
    expect(await rechazo(objetivosDeMercado("/v1/mercado/objetivos?partidas=OBRA-04&pu=&moneda=Bs"))).toMatchObject({
      codigo: "respuesta_invalida",
    });
  });
});

// La lista de monedas del front y la del contrato son la misma (RF-230, revisión de T2): si la API cambia una moneda y
// `comun/monedas.ts` no, esta prueba falla en lugar de dejar que diverjan en silencio.
test("las monedas del front son las que admite el contrato al anotar una observación", () => {
  const moneda = contrato.components.schemas.ObservacionNueva?.properties.moneda as {
    anyOf: { type: string; enum?: string[] }[];
  };
  const delContrato = moneda.anyOf.flatMap((rama) => rama.enum ?? []);
  expect([...MONEDAS].sort()).toEqual([...delContrato].sort());
});
