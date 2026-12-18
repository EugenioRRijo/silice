// Las llamadas de `/v1/libros/sentido/*` (capacidad B, T7 en la API y T8 aquí) leen lo que responde la API en un solo lugar
// (ADR 18). El oráculo es el contrato publicado (`docs/api.json`): las respuestas de abajo llevan exactamente sus claves, con
// el costo estimado como texto decimal con punto, y el lector lo devuelve SIN convertirlo en número. Una respuesta con un campo
// de menos o de otro tipo llega como `respuesta_invalida`.
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { ErrorDeApi, fijarCsrf } from "./cliente";
import { decidirAviso, disponibilidadDeSentido, revisarSentido, vistaPreviaDeSentido } from "./sentido";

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
const DISPONIBLE = { disponible: true, motivo: "", envia_fuera_del_equipo: false, permiso_empresa: false };
const SIN_REVISORA = {
  disponible: false,
  motivo: "La revisión de sentido todavía no está conectada en esta instalación.",
  envia_fuera_del_equipo: null,
  permiso_empresa: false,
};
const VISTA_PREVIA = { destino: "este equipo", texto: "Partida 1: Friso liso\n  Cemento: 0,5 saco", partidas: 12, costo_estimado: "0.0125", tope_revision: "2" };
const CELDA = { ref: "APU-01!F12", contenido: "Rendimiento 0,004 m3/h" };
const AVISO = {
  id: "A1",
  codigo: "S2",
  tipo: "rendimiento_fuera_de_rango",
  tipo_texto: "Rendimiento fuera de rango",
  fila: 12,
  hoja: "PRESUPUESTO",
  evidencia: "El rendimiento de 0,004 m3/h es muy bajo para un friso.",
  celdas: [CELDA],
  estado: "pendiente",
};
const REVISION = {
  sesion: 7,
  revisor: "guionado",
  motivo_fin: "terminar",
  avisos: [AVISO],
  rechazados: 0,
  repetidos: 1,
  descartados: 2,
};
const DECIDIDO = { id: "A1", estado: "aceptada" };

function json(cuerpo: unknown, estado = 200): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

const libro = () => new File([new Uint8Array([80, 75, 3, 4])], "libro_ficticio.xlsx");

describe("las llamadas de la revisión de sentido", () => {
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
    expect(claves(DISPONIBLE)).toEqual(clavesDelContrato("SentidoDisponible"));
    expect(claves(VISTA_PREVIA)).toEqual(clavesDelContrato("VistaPreviaDeSentido"));
    expect(claves(REVISION)).toEqual(clavesDelContrato("RevisionDeSentido"));
    expect(claves(AVISO)).toEqual(clavesDelContrato("AvisoDeSentido"));
    expect(claves(CELDA)).toEqual(clavesDelContrato("CeldaCitadaDeSentido"));
    expect(claves(DECIDIDO)).toEqual(clavesDelContrato("DecisionDeSentidoRespuesta"));
    expect(claves({ estado: "aceptada" })).toEqual(clavesDelContrato("DecisionDeSentido"));
  });

  test("la disponibilidad dice si se puede revisar y, si no, por qué", async () => {
    responder(DISPONIBLE);
    expect(await disponibilidadDeSentido()).toEqual(DISPONIBLE);
    expect(fetchFalso.mock.calls[0]?.[0]).toBe("/v1/libros/sentido/disponible");
    responder(SIN_REVISORA);
    expect(await disponibilidadDeSentido()).toEqual(SIN_REVISORA);
  });

  test("una disponibilidad mal formada es respuesta_invalida y dice qué campo", async () => {
    responder({ ...DISPONIBLE, disponible: "si" });
    expect(causaDe(await rechazo(disponibilidadDeSentido()))).toContain("disponible");
    responder(Object.fromEntries(Object.entries(DISPONIBLE).filter(([campo]) => campo !== "motivo")));
    const error = await rechazo(disponibilidadDeSentido());
    expect(error).toBeInstanceOf(ErrorDeApi);
    expect((error as ErrorDeApi).codigo).toBe("respuesta_invalida");
    expect(causaDe(error)).toContain("motivo");
  });

  test("la vista previa envía el libro como multipart y deja el costo como texto con punto", async () => {
    responder(VISTA_PREVIA);
    const previa = await vistaPreviaDeSentido(libro());
    expect(previa).toEqual(VISTA_PREVIA);
    expect(typeof previa.costo_estimado).toBe("string");
    const [ruta, opciones] = fetchFalso.mock.calls[0] ?? [];
    expect(ruta).toBe("/v1/libros/sentido/vista-previa");
    expect(opciones?.method).toBe("POST");
    expect((opciones?.body as FormData).get("libro")).toBeInstanceOf(File);
  });

  test("un costo con coma, un número o una partida que no es entero es respuesta_invalida", async () => {
    responder({ ...VISTA_PREVIA, costo_estimado: "0,0125" });
    expect(causaDe(await rechazo(vistaPreviaDeSentido(libro())))).toContain("costo_estimado");
    responder({ ...VISTA_PREVIA, costo_estimado: 0.0125 });
    expect(causaDe(await rechazo(vistaPreviaDeSentido(libro())))).toContain("costo_estimado");
    responder({ ...VISTA_PREVIA, partidas: "12" });
    expect(causaDe(await rechazo(vistaPreviaDeSentido(libro())))).toContain("partidas");
    responder({ ...VISTA_PREVIA, tope_revision: "2,00" });
    expect(causaDe(await rechazo(vistaPreviaDeSentido(libro())))).toContain("tope_revision");
    const sinTope: Record<string, unknown> = { ...VISTA_PREVIA };
    delete sinTope.tope_revision;
    responder(sinTope);
    expect(causaDe(await rechazo(vistaPreviaDeSentido(libro())))).toContain("tope_revision");
  });

  test("revisar envía el libro como multipart y devuelve la revisión con sus avisos y celdas", async () => {
    responder(REVISION, 201);
    const revision = await revisarSentido(libro());
    expect(revision).toEqual(REVISION);
    const [ruta, opciones] = fetchFalso.mock.calls[0] ?? [];
    expect(ruta).toBe("/v1/libros/sentido");
    expect(opciones?.method).toBe("POST");
    const cuerpo = opciones?.body as FormData;
    expect((cuerpo.get("libro") as File).name).toBe("libro_ficticio.xlsx");
    expect(new Headers(opciones?.headers).get("X-Silice-CSRF")).toBe("tok");
  });

  test("la hoja de la fila puede faltar (null): el aviso sigue siendo válido", async () => {
    responder({ ...REVISION, avisos: [{ ...AVISO, hoja: null }] }, 201);
    expect((await revisarSentido(libro())).avisos[0]?.hoja).toBeNull();
  });

  test("una revisión sin avisos es válida", async () => {
    responder({ ...REVISION, avisos: [] }, 201);
    expect((await revisarSentido(libro())).avisos).toEqual([]);
  });

  test("una revisión mal formada es respuesta_invalida: cada campo que falta o es de otro tipo se nombra", async () => {
    const mal: [string, unknown][] = [
      ["avisos[0].codigo", { ...REVISION, avisos: [{ ...AVISO, codigo: "S9" }] }],
      ["avisos[0].estado", { ...REVISION, avisos: [{ ...AVISO, estado: "editada" }] }],
      ["avisos[0].fila", { ...REVISION, avisos: [{ ...AVISO, fila: "12" }] }],
      ["avisos[0].hoja", { ...REVISION, avisos: [{ ...AVISO, hoja: 12 }] }],
      ["avisos[0].evidencia", { ...REVISION, avisos: [{ ...AVISO, evidencia: null }] }],
      ["avisos[0].celdas[0].contenido", { ...REVISION, avisos: [{ ...AVISO, celdas: [{ ref: "APU-01!F12" }] }] }],
      ["avisos[0].celdas", { ...REVISION, avisos: [{ ...AVISO, celdas: "APU-01!F12" }] }],
      ["avisos", { ...REVISION, avisos: { A1: AVISO } }],
      ["sesion", { ...REVISION, sesion: "7" }],
      ["descartados", { ...REVISION, descartados: 2.5 }],
    ];
    for (const [donde, cuerpo] of mal) {
      responder(cuerpo, 201);
      const error = await rechazo(revisarSentido(libro()));
      expect((error as ErrorDeApi).codigo, donde).toBe("respuesta_invalida");
      expect(causaDe(error), donde).toContain(donde);
    }
  });

  test("lo que la revisión trae de más se ignora y no llega a la pantalla", async () => {
    responder({ ...REVISION, costo: "0.02", avisos: [{ ...AVISO, secreto: "x" }] }, 201);
    const revision = await revisarSentido(libro());
    expect(claves(revision)).toEqual(claves(REVISION));
    expect(claves(revision.avisos[0] ?? {})).toEqual(claves(AVISO));
  });

  test("decidir un aviso envía el estado como JSON a la ruta de su sesión y su aviso", async () => {
    responder(DECIDIDO);
    expect(await decidirAviso(7, "A1", "aceptada")).toEqual(DECIDIDO);
    const [ruta, opciones] = fetchFalso.mock.calls[0] ?? [];
    expect(ruta).toBe("/v1/libros/sentido/7/avisos/A1/decision");
    expect(opciones?.method).toBe("POST");
    expect(JSON.parse(String(opciones?.body))).toEqual({ estado: "aceptada" });
  });

  test("el id del aviso va codificado en la ruta", async () => {
    responder({ id: "A/1", estado: "rechazada" });
    await decidirAviso(7, "A/1", "rechazada");
    expect(fetchFalso.mock.calls[0]?.[0]).toBe("/v1/libros/sentido/7/avisos/A%2F1/decision");
  });

  test("una decisión con otro estado o sin id es respuesta_invalida", async () => {
    responder({ id: "A1", estado: "editada" });
    expect(causaDe(await rechazo(decidirAviso(7, "A1", "aceptada")))).toContain("estado");
    responder({ estado: "aceptada" });
    expect(causaDe(await rechazo(decidirAviso(7, "A1", "aceptada")))).toContain("id");
  });

  test("un 409 de un aviso ya decidido llega como ErrorDeApi con el detalle de la API", async () => {
    responder({ detalle: "Ese aviso ya se decidió." }, 409);
    const error = await rechazo(decidirAviso(7, "A1", "rechazada"));
    expect(error).toBeInstanceOf(ErrorDeApi);
    expect((error as ErrorDeApi).estado).toBe(409);
    expect((error as ErrorDeApi).detalle).toBe("Ese aviso ya se decidió.");
  });
});
