// Las llamadas de `/v1/cotizaciones/*` (capacidad A, T9) leen lo que responde la API en un solo lugar (ADR 18). El oráculo es
// el contrato publicado (`docs/api.json`): las respuestas de abajo llevan exactamente sus claves, con los precios como texto
// decimal con punto, y el lector los devuelve SIN convertirlos en número. Una respuesta con un campo de menos o de otro tipo
// llega como `respuesta_invalida`.
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { ErrorDeApi, fijarCsrf } from "./cliente";
import {
  aceptarPropuesta,
  categoriaSinLectura,
  disponibilidadDeLectura,
  leerCotizacion,
  lecturaDeCotizacion,
  rechazarPropuesta,
} from "./cotizaciones";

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
const TOPES = { bytes: 10485760, paginas: 5, caracteres: 20000, lineas: 60 };
const DISPONIBLE = {
  disponible: true,
  categoria: null,
  motivo: "",
  proveedor: "ollama",
  modelo: "m",
  envia_fuera_del_equipo: false,
  destino: "este equipo",
  formatos: ["texto", "pdf"],
  topes: TOPES,
};
const CITA = { fragmento: "Cemento gris: USD 10,00 el saco", fragmento_moneda: null, fragmento_tasa: null };
const PROPUESTA = {
  id: "P1",
  estado: "pendiente",
  insumo: "Cemento gris",
  unidad: "saco",
  precio: "10.00",
  moneda: "USD",
  tasa_declarada: null,
  fecha: "2026-10-20",
  validez_dias: null,
  proveedor: null,
  iva_incluido: null,
  flete_aparte: null,
  condiciones: null,
  cita: CITA,
  aviso_de_tasa: null,
};
const RECHAZO = { insumo: "Arena", precio: null, fragmento: null, causa: "campo_faltante", motivo: "Falta el campo precio." };
const ILEGIBLE = { fragmento: "Arena lavada: precio a convenir", motivo: "sin precio" };
const LECTURA = {
  sesion_id: 3,
  estado: "completa",
  motivo: "fin_del_modelo",
  mensaje: "Lectura terminada.",
  propuestas: [PROPUESTA],
  rechazos: [RECHAZO],
  ilegibles: [ILEGIBLE],
  rechazo_de_la_lectura: null,
  segundos: 2,
};
const ACEPTADA = { observacion_id: 11, estado: "aceptada", aviso_de_tasa: null };

function json(cuerpo: unknown, estado = 200): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

describe("las llamadas de la lectura de cotizaciones", () => {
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
    expect(claves(DISPONIBLE)).toEqual(clavesDelContrato("CotizacionDisponible"));
    expect(claves(TOPES)).toEqual(clavesDelContrato("TopesDeLectura"));
    expect(claves(LECTURA)).toEqual(clavesDelContrato("LecturaRespuesta"));
    expect(claves(PROPUESTA)).toEqual(clavesDelContrato("PropuestaLeida"));
    expect(claves(CITA)).toEqual(clavesDelContrato("CitaLeida"));
    expect(claves(RECHAZO)).toEqual(clavesDelContrato("LineaRechazadaLeida"));
    expect(claves(ILEGIBLE)).toEqual(clavesDelContrato("IlegibleLeido"));
    expect(claves(ACEPTADA)).toEqual(clavesDelContrato("PropuestaAceptada"));
    expect(claves({ detalle: "", categoria: "" })).toEqual(clavesDelContrato("LecturaNoDisponible"));
  });

  test("la disponibilidad dice a dónde va y qué formatos lee; sin IA, su categoría y su motivo", async () => {
    responder(DISPONIBLE);
    expect(await disponibilidadDeLectura()).toEqual(DISPONIBLE);
    expect(fetchFalso.mock.calls[0]?.[0]).toBe("/v1/cotizaciones/lectura/disponible");
    const apagada = {
      ...DISPONIBLE,
      disponible: false,
      categoria: "apagado",
      motivo: "El asistente esta apagado.",
      proveedor: null,
      modelo: null,
      envia_fuera_del_equipo: null,
      destino: null,
      formatos: [],
    };
    responder(apagada);
    expect(await disponibilidadDeLectura()).toEqual(apagada);
  });

  test("una disponibilidad con una categoría desconocida o un formato ajeno es respuesta_invalida", async () => {
    responder({ ...DISPONIBLE, categoria: "lunes" });
    expect(causaDe(await rechazo(disponibilidadDeLectura()))).toContain("categoria");
    responder({ ...DISPONIBLE, formatos: ["gif"] });
    expect(causaDe(await rechazo(disponibilidadDeLectura()))).toContain("formatos[0]");
  });

  test("leer un texto lo envía como multipart y devuelve la lectura con los precios como texto", async () => {
    responder(LECTURA, 201);
    const lectura = await leerCotizacion({ texto: "Cemento gris: USD 10,00 el saco" });
    expect(lectura).toEqual(LECTURA);
    expect(typeof lectura.propuestas[0]?.precio).toBe("string");
    const [ruta, opciones] = fetchFalso.mock.calls[0] ?? [];
    expect(ruta).toBe("/v1/cotizaciones/lecturas");
    expect(opciones?.method).toBe("POST");
    const cuerpo = opciones?.body as FormData;
    expect(cuerpo).toBeInstanceOf(FormData);
    expect(cuerpo.get("texto")).toBe("Cemento gris: USD 10,00 el saco");
    expect(cuerpo.has("archivo")).toBe(false);
  });

  test("leer un archivo lo envía en el campo archivo y no manda texto", async () => {
    responder(LECTURA, 201);
    const archivo = new File([new Uint8Array([0x25, 0x50, 0x44, 0x46, 0x2d])], "cotizacion.pdf");
    await leerCotizacion({ archivo });
    const cuerpo = fetchFalso.mock.calls[0]?.[1]?.body as FormData;
    expect(cuerpo.get("archivo")).toBeInstanceOf(File);
    expect(cuerpo.has("texto")).toBe(false);
  });

  test("una lectura sin propuestas, con un precio número o un estado ajeno es respuesta_invalida", async () => {
    const sinPropuestas: Record<string, unknown> = { ...LECTURA };
    delete sinPropuestas["propuestas"];
    responder(sinPropuestas, 201);
    expect(causaDe(await rechazo(leerCotizacion({ texto: "x" })))).toContain("propuestas");
    responder({ ...LECTURA, propuestas: [{ ...PROPUESTA, precio: 10 }] }, 201);
    expect(causaDe(await rechazo(leerCotizacion({ texto: "x" })))).toContain("propuestas[0].precio");
    responder({ ...LECTURA, propuestas: [{ ...PROPUESTA, precio: "10,00" }] }, 201);
    expect(causaDe(await rechazo(leerCotizacion({ texto: "x" })))).toContain("propuestas[0].precio");
    responder({ ...LECTURA, estado: "rota" }, 201);
    expect(causaDe(await rechazo(leerCotizacion({ texto: "x" })))).toContain("estado");
    responder({ ...LECTURA, rechazos: [{ ...RECHAZO, causa: 3 }] }, 201);
    expect(causaDe(await rechazo(leerCotizacion({ texto: "x" })))).toContain("rechazos[0].causa");
  });

  test("una lectura fuera del esquema trae el rechazo de toda la lectura", async () => {
    const fuera = {
      ...LECTURA,
      estado: "incompleta",
      motivo: "esquema_invalido",
      propuestas: [],
      rechazos: [],
      ilegibles: [],
      rechazo_de_la_lectura: { causa: "tipo_invalido", motivo: "Llegaron 2 llamadas." },
    };
    responder(fuera);
    expect(await lecturaDeCotizacion(3)).toEqual(fuera);
    expect(fetchFalso.mock.calls[0]?.[0]).toBe("/v1/cotizaciones/lecturas/3");
  });

  test("sin IA, el 503 trae la categoría y categoriaSinLectura la lee; otro error no la tiene", async () => {
    responder({ detalle: "Se alcanzó el tope mensual.", categoria: "tope_mensual" }, 503);
    const error = await rechazo(leerCotizacion({ texto: "x" }));
    expect(error).toBeInstanceOf(ErrorDeApi);
    expect(categoriaSinLectura(error)).toBe("tope_mensual");
    expect((error as ErrorDeApi).detalle).toBe("Se alcanzó el tope mensual.");
    responder({ detalle: "La cotización está vacía." }, 422);
    expect(categoriaSinLectura(await rechazo(leerCotizacion({ texto: " " })))).toBeNull();
    responder({ detalle: "x", categoria: "lunes" }, 503);
    expect(categoriaSinLectura(await rechazo(leerCotizacion({ texto: "x" })))).toBeNull();
    expect(categoriaSinLectura(new Error("x"))).toBeNull();
  });

  test("aceptar envía lo decidido tal cual y lee la observación, su estado y el aviso de la tasa", async () => {
    const decidido = { codigo: "MAT-001", precio: "10,00", moneda: "USD" as const, fecha: "2026-10-20", nota: null };
    expect(claves(decidido)).toEqual(clavesDelContrato("AceptarPropuesta"));
    responder(ACEPTADA, 201);
    expect(await aceptarPropuesta(3, "P1", decidido)).toEqual(ACEPTADA);
    expect(fetchFalso.mock.calls[0]?.[0]).toBe("/v1/cotizaciones/lecturas/3/propuestas/P1/aceptar");
    expect(fetchFalso.mock.calls[0]?.[1]?.body).toBe(JSON.stringify(decidido));
    responder({ ...ACEPTADA, estado: "pendiente" }, 201);
    expect(causaDe(await rechazo(aceptarPropuesta(3, "P1", decidido)))).toContain("estado");
  });

  test("rechazar usa la ruta de la propuesta y lee el estado", async () => {
    responder({ estado: "rechazada" });
    expect(await rechazarPropuesta(3, "P 1")).toEqual({ estado: "rechazada" });
    expect(fetchFalso.mock.calls[0]?.[0]).toBe("/v1/cotizaciones/lecturas/3/propuestas/P%201/rechazar");
    responder({ estado: "aceptada" });
    expect(await rechazo(rechazarPropuesta(3, "P1"))).toMatchObject({ codigo: "respuesta_invalida" });
  });
});
