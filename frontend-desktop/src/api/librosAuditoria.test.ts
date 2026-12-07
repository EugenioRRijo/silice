// `POST /v1/libros/auditoria` lee lo que responde la API en un solo lugar (ADR 18, A5). El oráculo es el contrato
// publicado (`docs/api.json`): la respuesta completa de abajo lleva exactamente sus claves, con los montos como texto
// decimal, y el lector los devuelve SIN convertirlos en número. Los avisos «S» de la IA B no se mezclan con los
// hallazgos de las reglas: este lector no les reserva lugar (su forma la decide la Etapa 3).
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { ErrorDeApi, fijarCsrf } from "./cliente";
import { auditarLibro } from "./librosAuditoria";

interface Fs {
  readFileSync(ruta: string, codificacion: string): string;
}
const nodo = (globalThis as unknown as { process: { cwd(): string; getBuiltinModule(nombre: "node:fs"): Fs } }).process;
const contrato = JSON.parse(nodo.getBuiltinModule("node:fs").readFileSync(`${nodo.cwd()}/../docs/api.json`, "utf-8")) as {
  components: { schemas: Record<string, { properties: Record<string, unknown> }> };
};
const clavesDelContrato = (esquema: string) => Object.keys(contrato.components.schemas[esquema]?.properties ?? {}).sort();
const claves = (objeto: object) => Object.keys(objeto).sort();

// Valores ficticios.
const HALLAZGO = {
  codigo: "L3",
  nombre_regla: "Total que no coincide",
  severidad: "CRITICO",
  descripcion: "El total no coincide con la suma",
  celda: "PLAN DE PAGOS!F12",
  impacto: "238.407",
  accion: "Corregir",
};
const INDICADOR = {
  clave: "TOTALGEN",
  titulo: "Total general",
  actual: "1738.41",
  meta: "1500.00",
  delta: "238.41",
  delta_pct: "15.89",
  sentido: "costo",
};
const ALERTA = {
  codigo: "CEM-GRIS",
  descripcion: "Cemento gris ficticio",
  tipo: "sin fuente",
  moneda: "Bs",
  precio: "18.00",
  fecha: "2026-10-01",
  fuente: "libro",
  tasa: null,
  precio_bs: null,
  variacion: null,
  mensaje: "El precio no tiene fuente.",
};
const TRAZA = { dato: "TOTALGEN", valor: "1738.407", origen: "libro", nota: "" };
const CAUSA = {
  codigo: "L3",
  nombre_regla: "Total que no coincide",
  severidad: "CRITICO",
  descripcion: "El total no coincide con la suma",
  ocurrencias: 1,
  indices: [0],
  celdas: ["PLAN DE PAGOS!F12"],
  observado: "1738.407",
  esperado: "1500.00",
};
const RESPUESTA = {
  libro: { nombre: "libro_minimo.xlsx", sha256: "a".repeat(64) },
  fecha_libro: "2026-10-18",
  fecha_devolucion: null,
  cumple: false,
  por_severidad: { CRITICO: 1, ERROR: 0, ADVERTENCIA: 0, INFO: 0 },
  totales_libro: { TOTALGEN: "1738.407" },
  totales_silice: { TOTALGEN: "1500.00" },
  indicadores: [INDICADOR],
  partidas_con_omision: [3],
  hallazgos: [HALLAZGO],
  alertas: [ALERTA],
  trazabilidad: [TRAZA],
  metadatos: { hojas: 3 },
  aviso_historial: null,
  causas: [CAUSA],
  no_aplicables: [],
};

function json(cuerpo: unknown, estado = 200): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

describe("la auditoría del libro valida lo que responde la API", () => {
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
  const responder = (cuerpo: unknown) => fetchFalso.mockImplementationOnce(async () => json(cuerpo));
  const cuerpo = () => {
    const datos = new FormData();
    datos.append("libro", new File([new Uint8Array([80, 75, 3, 4])], "libro_minimo.xlsx"));
    return datos;
  };
  const rechazo = (promesa: Promise<unknown>) =>
    promesa.then(
      () => null,
      (e: unknown) => e,
    );
  const causaDe = (error: unknown) => ((error as ErrorDeApi).cause as Error).message;

  test("la respuesta completa de arriba tiene las claves del contrato publicado", () => {
    expect(claves(RESPUESTA)).toEqual(clavesDelContrato("LibroAuditadoRespuesta"));
    expect(claves(HALLAZGO)).toEqual(clavesDelContrato("HallazgoLibroRespuesta"));
    expect(claves(INDICADOR)).toEqual(clavesDelContrato("IndicadorRespuesta"));
    expect(claves(ALERTA)).toEqual(clavesDelContrato("AlertaPrecioRespuesta"));
    expect(claves(CAUSA)).toEqual(clavesDelContrato("CausaRaizRespuesta"));
  });

  test("una respuesta completa vuelve igual, con los montos como texto, y se pide con POST al libro", async () => {
    responder(RESPUESTA);
    const datos = cuerpo();
    const auditoria = await auditarLibro(datos);
    // Lo que el front no usa (`metadatos`, `trazabilidad`) no pasa: el lector entrega solo lo que declara.
    const usado: Record<string, unknown> = { ...RESPUESTA };
    delete usado["metadatos"];
    delete usado["trazabilidad"];
    expect(auditoria).toEqual(usado);
    expect(typeof auditoria.totales_libro["TOTALGEN"]).toBe("string");
    expect(typeof auditoria.indicadores?.[0]?.actual).toBe("string");
    expect(fetchFalso.mock.calls[0]?.[0]).toBe("/v1/libros/auditoria");
    expect(fetchFalso.mock.calls[0]?.[1]?.method).toBe("POST");
    expect(fetchFalso.mock.calls[0]?.[1]?.body).toBe(datos);
  });

  test("un hallazgo sin su regla es respuesta_invalida y dice cuál", async () => {
    const sinRegla: Record<string, unknown> = { ...HALLAZGO };
    delete sinRegla["codigo"];
    responder({ ...RESPUESTA, hallazgos: [HALLAZGO, sinRegla] });
    const error = await rechazo(auditarLibro(cuerpo()));
    expect(error).toBeInstanceOf(ErrorDeApi);
    expect(error).toMatchObject({ codigo: "respuesta_invalida" });
    expect(causaDe(error)).toContain("hallazgos[1].codigo");
  });

  test("los campos aditivos que una API anterior no trae pueden faltar", async () => {
    const minima: Record<string, unknown> = { ...RESPUESTA };
    for (const aditivo of ["indicadores", "partidas_con_omision", "aviso_historial", "causas", "no_aplicables", "alertas"]) {
      delete minima[aditivo];
    }
    responder(minima);
    const auditoria = await auditarLibro(cuerpo());
    expect(auditoria.hallazgos).toHaveLength(1);
    expect(auditoria.causas).toBeUndefined();
  });

  test("un total que no es un decimal de máquina se rechaza nombrando la clave", async () => {
    responder({ ...RESPUESTA, totales_libro: { TOTALGEN: 1738.407 } });
    expect(causaDe(await rechazo(auditarLibro(cuerpo())))).toContain("totales_libro.TOTALGEN");
    responder({ ...RESPUESTA, indicadores: [{ ...INDICADOR, delta: "1e3" }] });
    expect(causaDe(await rechazo(auditarLibro(cuerpo())))).toContain("indicadores[0].delta");
  });

  test("auditarLibro pasa la señal de aborto a la petición", async () => {
    responder(RESPUESTA);
    const control = new AbortController();
    await auditarLibro(cuerpo(), control.signal);
    expect(fetchFalso.mock.calls[0]?.[1]?.signal).toBe(control.signal);
  });
});
