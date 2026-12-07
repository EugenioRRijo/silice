import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { SesionRespuesta } from "../../api/tipos";
import { ContextoAplicacion } from "../../shell/contexto";
import type { Aplicacion } from "../../shell/contexto";
import { alertaConTexto } from "../../test/ayudas";
import PaginaReajuste from "./index";
import { AYUDA_CIFRAS, MENSAJE_CIFRA } from "../../indicadores/cifraEscrita";

function json(cuerpo: unknown, estado = 200): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

const SESION: SesionRespuesta = {
  login: "ana",
  nombre: "Ana Pérez",
  roles: ["arma"],
  csrf: "tok",
  debe_cambiar_clave: false,
  acciones: ["convertir_y_reajustar", "leer_proyecto"],
  modo_entrega: false,
};

const PROYECTOS = [{ codigo: "1", nombre: "Contrato S1", version_vigente: 2, version_codigo: "002", actualizado: null }];
const CONTEXTO = {
  versiones: [
    { codigo: "001", motivo: "", revalorada: false },
    { codigo: "002", motivo: "revaloracion", revalorada: true },
  ],
  periodicidades: ["mensual", "trimestral"],
  mecanismos: ["escalatoria", "comprobacion", "ambos"],
  estructuras: ["por_partida", "declarada"],
  componentes: ["materiales", "equipos", "mano_obra"],
};
const COLUMNAS = ["Período", "Escalatoria", "Comprobación", "Diferencia", "Reconocido", "Mecanismo", "Moneda", "Marcas"];
function calculo(parcial: Record<string, unknown> = {}) {
  return {
    estado: "cerrado",
    moneda: "Bs",
    columnas: COLUMNAS,
    filas: [
      {
        Período: "01/02/2027 a 28/02/2027",
        Escalatoria: "15300.00",
        Comprobación: "16000.00",
        Diferencia: "700.00",
        Reconocido: "15300.00",
        Mecanismo: "escalatoria",
        Moneda: "Bs",
        Marcas: "",
      },
      {
        Período: "Total",
        Escalatoria: "15300.00",
        Comprobación: "16000.00",
        Diferencia: "700.00",
        Reconocido: "15300.00",
        Mecanismo: "",
        Moneda: "Bs",
        Marcas: "estado: cerrado",
      },
    ],
    avisos: [],
    mensaje_parcial: "",
    parciales: [],
    ...parcial,
  };
}

describe("Reajuste de precios", () => {
  const fetchFalso = vi.fn<typeof fetch>();
  const alExpirar = vi.fn();
  let contexto: () => Response;
  let calcular: () => Response;
  let guardar: () => Response;
  let excel: () => Response;
  const guardado = vi.fn();

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchFalso);
    fetchFalso.mockReset();
    alExpirar.mockReset();
    guardado.mockReset();
    URL.createObjectURL = vi.fn(() => "blob:falso");
    URL.revokeObjectURL = vi.fn();
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      guardado(this.download);
    });
    contexto = () => json(CONTEXTO);
    calcular = () => json(calculo());
    guardar = () => json({ estudio: 7, estado: "cerrado" });
    excel = () =>
      new Response("xlsx", {
        status: 200,
        headers: { "Content-Disposition": 'attachment; filename="reajuste_001.xlsx"' },
      });
    fetchFalso.mockImplementation(async (entrada, init) => {
      const url = new URL(String(entrada), "http://x");
      if (url.pathname === "/v1/proyectos") return json(PROYECTOS);
      if (url.pathname === "/v1/reajuste/contexto") return contexto();
      if (url.pathname === "/v1/reajuste/calcular" && init?.method === "POST") return calcular();
      if (url.pathname === "/v1/reajuste/guardar" && init?.method === "POST") return guardar();
      if (url.pathname === "/v1/reajuste/excel" && init?.method === "POST") return excel();
      return json({ detalle: "No encontrado." }, 404);
    });
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  function montar(proyecto: string | null = "1") {
    const aplicacion: Aplicacion = { sesion: SESION, proyecto, caso: null, recargarProyectos: vi.fn(), alExpirar };
    return render(
      <ContextoAplicacion.Provider value={aplicacion}>
        <PaginaReajuste />
      </ContextoAplicacion.Provider>,
    );
  }

  function post(ruta: string) {
    const llamada = fetchFalso.mock.calls.find(([r, init]) => r === ruta && init?.method === "POST");
    return llamada ? (JSON.parse(String(llamada[1]?.body)) as Record<string, unknown>) : undefined;
  }

  type Usuario = ReturnType<typeof userEvent.setup>;
  async function irA(u: Usuario, paso: "1. La cláusula" | "2. Períodos y lo ejecutado") {
    await u.click(screen.getByRole("tab", { name: paso }));
  }

  async function llenar(u: ReturnType<typeof userEvent.setup>) {
    await u.type(screen.getByLabelText("Inicio del contrato"), "2026-01-15");
    await u.type(screen.getByLabelText("Duración (meses)"), "24");
    // Regla de Eugenio (2026-10-25): coma decimal al escribir; la API recibe «0.10».
    await u.type(screen.getByLabelText("Parte del contrato que no se reajusta (R)"), "0,10");
    await u.type(screen.getByLabelText("Serie, Componentes fila 1"), "FIC-MAT");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.type(screen.getByLabelText("Desde, Períodos fila 1"), "2027-02-01");
  }

  test("R escrita con punto decimal se rechaza junto al campo y no se calcula", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await u.type(screen.getByLabelText("Parte del contrato que no se reajusta (R)"), "0.10");
    expect(
      screen.getByText(`Fracción: por ejemplo, 0,10 = 10 % fijo; escriba 0 si se reajusta todo. ${AYUDA_CIFRAS}`),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Cláusula o documento que fija la parte que no se reajusta (R)")).toBeInTheDocument();
    expect(screen.getByLabelText("Descontar también la parte del contrato que no se reajusta (R) al calcular la comprobación directa")).toBeInTheDocument();
    await irA(u, "2. Períodos y lo ejecutado");
    await u.type(screen.getByLabelText("Cantidad, Ejecutado fila 1"), "1.5");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    // El aviso nombra cada cifra mal escrita; la celda visible se marca.
    const aviso = await waitFor(() => {
      const alerta = screen.getAllByRole("alert").find((a) => (a.textContent ?? "").includes("Parte del contrato que no se reajusta"));
      if (!alerta) throw new Error("sin aviso");
      return alerta;
    });
    expect(aviso).toHaveTextContent(`Parte del contrato que no se reajusta (R): ${MENSAJE_CIFRA}`);
    expect(aviso).toHaveTextContent(`Cantidad, Ejecutado fila 1: ${MENSAJE_CIFRA}`);
    expect(screen.getByLabelText("Cantidad, Ejecutado fila 1")).toHaveAttribute("aria-invalid", "true");
    expect(post("/v1/reajuste/calcular")).toBeUndefined();
  });

  test("sin proyecto abierto dice qué hacer", async () => {
    montar(null);
    expect(screen.getByText("Calcula cuánto debe ajustarse el pago de lo ejecutado por variación de precios")).toBeInTheDocument();
    // Tanda 2 del pulido F5 (Tarea 7): la barra superior ya no tiene «Proyecto»; la obra se elige en el árbol o con Ctrl+K.
    expect(await screen.findByText("Elija una obra en «Obras» de la barra lateral, o búsquela con Ctrl+K, para reajustar sus precios")).toBeInTheDocument();
  });

  test("un proyecto sin versiones pide guardar la del contrato", async () => {
    contexto = () => json({ ...CONTEXTO, versiones: [] });
    montar();
    expect(await screen.findByText("La obra no tiene versiones guardadas: guarde la del contrato primero")).toBeInTheDocument();
    expect(screen.getByText(/Guárdela en la sección «Presupuesto» de la obra, con «Guardar primera versión…»/)).toBeInTheDocument();
  });

  test("arranca con la versión más antigua, la cláusula, los componentes y las revaloradas", async () => {
    const u = userEvent.setup();
    montar();
    expect(await screen.findByLabelText("Versión del contrato")).toHaveValue("001");
    expect(screen.getByLabelText("Periodicidad")).toHaveValue("mensual");
    expect(screen.getByLabelText("Componente, Componentes fila 2")).toHaveValue("Equipos");
    expect(screen.getByLabelText("Componente, Componentes fila 2")).toHaveAttribute("readonly");
    await irA(u, "2. Períodos y lo ejecutado");
    expect(screen.getByText("Versiones con precios actualizados para la comprobación directa: 002")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Excepción (opcional)" })).toBeInTheDocument();
  });

  test("los textos visibles no llevan jerga interna de las especificaciones (V-17)", async () => {
    montar();
    await screen.findByLabelText("Versión del contrato");
    const visible = document.body.textContent ?? "";
    expect(visible).not.toMatch(/S1 §|S1-R\d+|\(I0\)/);
    expect(screen.getByText(/La cláusula de reajuste \(a cotejar con la Gaceta\)/)).toBeInTheDocument();
  });
  test("los desplegables y los componentes muestran rótulos en español y mandan el valor interno (VB-5)", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    const visible = () => document.body.textContent ?? "";
    expect(visible()).not.toMatch(/comprobacion|por_partida|mano_obra/);
    expect(screen.getByLabelText("Componente, Componentes fila 3")).toHaveValue("Mano de obra");
    const mecanismo = screen.getByLabelText("Método de reajuste");
    expect(within(mecanismo).getByRole("option", { name: "Fórmula por índices (escalatoria)" })).toHaveValue("escalatoria");
    expect(within(mecanismo).getByRole("option", { name: "Recálculo con precios nuevos (comprobación directa)" })).toHaveValue("comprobacion");
    expect(within(mecanismo).getByRole("option", { name: "Comparar ambos métodos" })).toHaveValue("ambos");
    const estructura = screen.getByLabelText("Pesos de materiales, equipos y mano de obra");
    expect(within(estructura).getByRole("option", { name: "Calculados de cada partida del presupuesto" })).toHaveValue("por_partida");
    expect(within(estructura).getByRole("option", { name: "Pesos fijos del contrato" })).toHaveValue("declarada");
    expect(within(screen.getByLabelText("Periodicidad")).getByRole("option", { name: "Mensual" })).toHaveValue("mensual");
    expect(within(screen.getByLabelText(/Método que rige para el pago/)).getByRole("option", { name: "Ninguno" })).toHaveValue("");
    await u.selectOptions(mecanismo, "Recálculo con precios nuevos (comprobación directa)");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    await screen.findByRole("table", { name: "Resultado: escalatoria frente a comprobación directa" });
    const cuerpo = post("/v1/reajuste/calcular") as { clausula: Record<string, string>; componentes: Record<string, string>[] };
    expect(cuerpo.clausula.mecanismo).toBe("comprobacion");
    expect(cuerpo.componentes[2]).toEqual({ componente: "mano_obra", serie: "", peso: "" });
  });

  test("sin revaloradas avisa que la comprobación quedará no disponible", async () => {
    contexto = () => json({ ...CONTEXTO, versiones: [{ codigo: "001", motivo: "", revalorada: false }] });
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    expect(
      await screen.findByText("Para la comprobación directa necesita una versión con precios actualizados (se crea en Mercado › Actualizar precios)."),
    ).toBeInTheDocument();
  });

  test("AC4: la versión de comprobación se elige entre las revaloradas y viaja la elegida", async () => {
    contexto = () =>
      json({
        ...CONTEXTO,
        versiones: [...CONTEXTO.versiones, { codigo: "003", motivo: "revaloracion", revalorada: true }],
      });
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await llenar(u);
    const campo = screen.getByRole("combobox", { name: "Versión de comprobación, Períodos fila 1" });
    expect(within(campo).getAllByRole("option").map((o) => o.textContent)).toEqual(["Ninguna", "002", "003"]);
    expect(campo).toHaveValue("");
    await u.selectOptions(campo, "003");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    await screen.findByRole("table", { name: "Resultado: escalatoria frente a comprobación directa" });
    const cuerpo = post("/v1/reajuste/calcular") as { periodos: Record<string, string>[] };
    expect(cuerpo.periodos[0].version_comprobacion).toBe("003");
  });

  test("AC4: sin revaloradas la versión de comprobación solo ofrece «Ninguna»", async () => {
    contexto = () => json({ ...CONTEXTO, versiones: [{ codigo: "001", motivo: "", revalorada: false }] });
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    const campo = screen.getByRole("combobox", { name: "Versión de comprobación, Períodos fila 1" });
    expect(within(campo).getAllByRole("option").map((o) => o.textContent)).toEqual(["Ninguna"]);
  });

  test("calcular manda lo escrito y pinta la tabla lado a lado con el texto de la API", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await llenar(u);
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    const tabla = await screen.findByRole("table", { name: "Resultado: escalatoria frente a comprobación directa" });
    expect(within(tabla).getAllByText("15.300,00").length).toBeGreaterThan(0);
    expect(within(tabla).getAllByText("15.300,00")[0]).toHaveAttribute("title", "15.300,00");
    expect(within(tabla).queryByText("15300.00")).toBeNull();
    expect(within(tabla).getByText("Total")).toBeInTheDocument();
    const cuerpo = post("/v1/reajuste/calcular") as {
      proyecto: string;
      version: string;
      clausula: Record<string, string>;
      componentes: Record<string, string>[];
      periodos: Record<string, string>[];
      ejecutado: unknown[];
      con_valuaciones: boolean;
    };
    expect(cuerpo.proyecto).toBe("Contrato S1");
    expect(cuerpo.version).toBe("001");
    expect(cuerpo.clausula.fecha_inicio).toBe("2026-01-15");
    expect(cuerpo.clausula.duracion_meses).toBe("24");
    expect(cuerpo.clausula.r).toBe("0.10");
    expect(cuerpo.componentes[0]).toEqual({ componente: "materiales", serie: "FIC-MAT", peso: "" });
    expect(cuerpo.periodos).toEqual([
      { desde: "2027-02-01", hasta: "", version_comprobacion: "", excepcion: "" },
    ]);
    expect(cuerpo.ejecutado).toEqual([]);
    expect(cuerpo.con_valuaciones).toBe(false);
  });

  test("el resultado va en dos tablas cortas y las marcas como nota por período (VB-10)", async () => {
    // Las 12 columnas y las filas tal como las manda la API (aplicacion/reajuste.COLUMNAS_REAJUSTE); los oraculos
    // 15.300,00 / 16.000,00 / -0,82 son los de tests/unit/test_ui_reajuste.py.
    const columnas = ["Período", "Escalatoria", "Comprobación", "Diferencia", "Reconocido", "Mecanismo", "Moneda", "Escalatoria (otra)", "Comprobación (otra)", "Diferencia (otra)", "Tasa", "Marcas"];
    const periodo = {
      Período: "01/02/2027 a 28/02/2027", Escalatoria: "15300.00", Comprobación: "16000.00", Diferencia: "700.00",
      Reconocido: "15300.00", Mecanismo: "escalatoria", Moneda: "Bs", "Escalatoria (otra)": "17.88",
      "Comprobación (otra)": "18.70", "Diferencia (otra)": "-0.82", Tasa: "855.70", Marcas: "precios fijos el primer año (art. 134, a cotejar)",
    };
    const total = { ...periodo, Período: "Total", Mecanismo: "", Tasa: "", Marcas: "estado: cerrado; Nota de reconsideración" };
    calcular = () => json(calculo({ columnas, filas: [periodo, total], avisos: ["Nota de reconsideración"] }));
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    const principal = await screen.findByRole("table", { name: "Resultado: escalatoria frente a comprobación directa" });
    expect(within(principal).getAllByRole("columnheader").map((c) => c.textContent)).toEqual([
      "Período", "Escalatoria", "Comprobación", "Diferencia", "Reconocido", "Mecanismo", "Moneda",
    ]);
    expect(within(principal).getAllByText("15.300,00")[0]).toHaveAttribute("title", "15.300,00");
    expect(within(principal).getAllByText("16.000,00")[0]).toHaveAttribute("title", "16.000,00");
    // VD-5: el mecanismo se lee con su rotulo y sin el valor interno en el title; solo las cifras llevan el exacto
    expect(within(principal).getAllByText("Fórmula por índices (escalatoria)", { selector: "td" })[0]).toBeInTheDocument();
    expect(within(principal).queryByTitle("escalatoria")).toBeNull();
    const otra = screen.getByRole("table", { name: "En la otra moneda" });
    expect(within(otra).getAllByRole("columnheader").map((c) => c.textContent)).toEqual([
      "Período", "Escalatoria", "Comprobación", "Diferencia", "Tasa",
    ]);
    expect(within(otra).getAllByText("-0,82")[0]).toHaveAttribute("title", "-0,82");
    expect(screen.queryByRole("columnheader", { name: "Marcas" })).toBeNull();
    const marcas = screen.getByRole("list", { name: "Marcas por período" });
    expect(within(marcas).getAllByRole("listitem").map((l) => l.textContent)).toEqual([
      "01/02/2027 a 28/02/2027: precios fijos el primer año (art. 134, a cotejar)",
    ]);
    expect(screen.getByText("Estado: definitivo")).toBeInTheDocument();
  });

  test("los avisos y el estudio parcial se dicen", async () => {
    calcular = () =>
      json(
        calculo({
          estado: "parcial al corte",
          avisos: ["La comprobación del periodo 2 no está disponible."],
          mensaje_parcial: "El ultimo periodo aun no cierra: el estudio se guardara «parcial al corte» al 10/02/2027.",
        }),
      );
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    expect(await screen.findByText("Estado: preliminar (faltan índices publicados)")).toBeInTheDocument();
    expect(await screen.findByText(/La comprobación del periodo 2 no está disponible/)).toBeInTheDocument();
    expect(screen.getByText(/El ultimo periodo aun no cierra/)).toBeInTheDocument();
  });

  test("un dato malo muestra el mensaje de la API y no deja tabla", async () => {
    calcular = () => json({ detalle: "Escriba «Inicio del contrato»: es obligatorio (UC-18)." }, 422);
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    expect((await alertaConTexto()).textContent).toContain("Escriba «Inicio del contrato»");
    expect(screen.queryByRole("table", { name: "Resultado: escalatoria frente a comprobación directa" })).not.toBeInTheDocument();
  });

  test("tras calcular, el foco va al título del resultado (VB-13)", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    const titulo = await screen.findByRole("heading", { name: "Resultado: escalatoria frente a comprobación directa" });
    await waitFor(() => expect(titulo).toHaveFocus());
  });

  test("tras calcular, el título del resultado se lleva a la vista sin animación (ronda 1, punto 4)", async () => {
    const alVer = vi.fn();
    Element.prototype.scrollIntoView = alVer;
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    const titulo = await screen.findByRole("heading", { name: "Resultado: escalatoria frente a comprobación directa" });
    await waitFor(() => expect(alVer).toHaveBeenCalledWith({ block: "start", behavior: "instant" }));
    expect(alVer.mock.contexts.at(-1)).toBe(titulo);
    // ronda 2: «start» se detiene en su scroll-margin, que deja libre la cabecera fija (estilos.test.ts; medido en
    // navegador a 1366 y 1056 en el informe): el titulo lleva esa clase y no queda tapado.
    expect(titulo).toHaveClass("silice-reajuste__enfocable");
    expect(titulo).toHaveFocus();
  });

  test("tras un error, la zona del aviso se lleva a la vista igual, bajo la cabecera fija (ronda 2)", async () => {
    const alVer = vi.fn();
    Element.prototype.scrollIntoView = alVer;
    calcular = () => json({ detalle: "Escriba «Inicio del contrato»: es obligatorio." }, 422);
    const u = userEvent.setup();
    const { container } = montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    await alertaConTexto();
    const zona = container.querySelector(".silice-reajuste__zona-error");
    await waitFor(() => expect(zona).toHaveFocus());
    expect(zona).toHaveClass("silice-reajuste__enfocable");
    expect(alVer).toHaveBeenCalledWith({ block: "start", behavior: "instant" });
    expect(alVer.mock.contexts.at(-1)).toBe(zona);
  });

  test("la zona del aviso de error solo existe cuando hay un error: sin hueco vacío en la rejilla (ronda 1, punto 4)", async () => {
    const u = userEvent.setup();
    const { container } = montar();
    await screen.findByLabelText("Versión del contrato");
    expect(container.querySelector(".silice-reajuste__zona-error")).toBeNull();
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    await screen.findByRole("table", { name: "Resultado: escalatoria frente a comprobación directa" });
    expect(container.querySelector(".silice-reajuste__zona-error")).toBeNull();
  });

  test("tras calcular con un dato malo, el foco va al aviso de error (VB-13)", async () => {
    calcular = () => json({ detalle: "Escriba «Inicio del contrato»: es obligatorio." }, 422);
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    const aviso = await alertaConTexto();
    await waitFor(() => expect(document.activeElement).not.toBe(document.body));
    expect(document.activeElement?.contains(aviso)).toBe(true);
  });

  test("el detalle de un error se muestra tal cual: el código del usuario con forma de fecha no cambia (ronda 1)", async () => {
    // Las fechas del sistema ya llegan en dd/mm/aaaa desde aplicacion/ (tests/unit/test_ui_reajuste.py).
    const detalle = "No se pudo calcular: la partida 2026-11-10 no está en la versión del contrato";
    calcular = () => json({ detalle }, 422);
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    expect((await alertaConTexto()).textContent).toContain(detalle);
  });

  test("cambiar un dato después de calcular retira la tabla: lo guardado sería otra cosa", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    await screen.findByRole("table", { name: "Resultado: escalatoria frente a comprobación directa" });
    await irA(u, "1. La cláusula");
    await u.type(screen.getByLabelText("Duración (meses)"), "2");
    expect(screen.queryByRole("table", { name: "Resultado: escalatoria frente a comprobación directa" })).not.toBeInTheDocument();
  });

  test("guardar manda la fuente sin responsable (lo pone la sesión, RF-82) y dice el número del estudio", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    await screen.findByLabelText("Fuente del estudio");
    await u.type(screen.getByLabelText("Fuente del estudio"), "memoria");
    expect(screen.queryByLabelText("Responsable del estudio")).not.toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Guardar estudio" }));
    expect(await screen.findByText("Estudio 7 guardado (cerrado).")).toBeInTheDocument();
    const cuerpo = post("/v1/reajuste/guardar") as Record<string, unknown>;
    expect(cuerpo.fuente).toBe("memoria");
    expect(cuerpo).not.toHaveProperty("responsable");
    expect(cuerpo.reemplaza_a).toBeNull();
  });

  test("un cerrado puede reemplazar a un parcial y lo manda", async () => {
    calcular = () => json(calculo({ parciales: [{ id: 3, fecha_calculo: "2027-02-10" }] }));
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    const lista = await screen.findByLabelText("Estudio preliminar que este cálculo reemplaza (opcional)");
    expect(within(lista).getByRole("option", { name: "Ninguno" })).toHaveValue("");
    expect(within(lista).getByRole("option", { name: "3 (calculado el 10/02/2027)" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Calcular" })).toHaveClass("cds--btn--secondary");
    expect(screen.getByRole("button", { name: "Guardar estudio" })).toHaveClass("cds--btn--primary");
    await u.selectOptions(lista, "3");
    await u.click(screen.getByRole("button", { name: "Guardar estudio" }));
    await screen.findByText(/guardado/);
    expect((post("/v1/reajuste/guardar") as Record<string, unknown>).reemplaza_a).toBe(3);
  });

  test("tras guardar, el boton se apaga hasta que se edite algo (no hay estudios duplicados)", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    await u.click(await screen.findByRole("button", { name: "Guardar estudio" }));
    await screen.findByText("Estudio 7 guardado (cerrado).");
    expect(screen.getByRole("button", { name: "Guardar estudio" })).toBeDisabled();
  });

  test("una respuesta que llega despues de editar se descarta: no queda una tabla vieja", async () => {
    let soltar: (r: Response) => void = () => undefined;
    calcular = () => new Promise<Response>((resolver) => (soltar = resolver)) as unknown as Response;
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    await irA(u, "1. La cláusula");
    await u.type(screen.getByLabelText("Duración (meses)"), "2");
    soltar(json(calculo()));
    await irA(u, "2. Períodos y lo ejecutado");
    await waitFor(() => expect(screen.getByRole("button", { name: "Calcular" })).toBeEnabled());
    expect(screen.queryByRole("table", { name: "Resultado: escalatoria frente a comprobación directa" })).not.toBeInTheDocument();
  });

  test("un error que llega despues de editar se descarta: no queda un aviso viejo sobre lo editado", async () => {
    let soltar: (r: Response) => void = () => undefined;
    calcular = () => new Promise<Response>((resolver) => (soltar = resolver)) as unknown as Response;
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    await irA(u, "1. La cláusula");
    await u.type(screen.getByLabelText("Duración (meses)"), "2");
    soltar(json({ detalle: "Escriba «Inicio del contrato»: es obligatorio (UC-18)." }, 422));
    await irA(u, "2. Períodos y lo ejecutado");
    await waitFor(() => expect(screen.getByRole("button", { name: "Calcular" })).toBeEnabled());
    expect(screen.queryByText(/Escriba «Inicio del contrato»/)).not.toBeInTheDocument();
  });

  test("el Excel se descarga con el nombre que propone la API", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    await u.click(await screen.findByRole("button", { name: "Descargar Excel" }));
    await waitFor(() => expect(guardado).toHaveBeenCalledWith("reajuste_001.xlsx"));
    expect((post("/v1/reajuste/excel") as Record<string, unknown>).proyecto).toBe("Contrato S1");
  });

  test("con las valuaciones desaparece la tabla de lo ejecutado y se avisa a la API", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    expect(screen.getByRole("table", { name: "Ejecutado" })).toBeInTheDocument();
    await u.click(screen.getByLabelText(/Tomar lo ejecutado de las valuaciones registradas/));
    expect(screen.queryByRole("table", { name: "Ejecutado" })).not.toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Calcular" }));
    await screen.findByRole("table", { name: "Resultado: escalatoria frente a comprobación directa" });
    expect((post("/v1/reajuste/calcular") as Record<string, unknown>).con_valuaciones).toBe(true);
  });

  test("agrega y quita filas de periodos", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    await u.click(screen.getByRole("button", { name: "Agregar fila a Períodos" }));
    expect(screen.getByLabelText("Desde, Períodos fila 2")).toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Quitar Períodos fila 2" }));
    expect(screen.queryByLabelText("Desde, Períodos fila 2")).not.toBeInTheDocument();
  });

  test("el tooltip de la papelera se abre a la izquierda, dentro de la tabla (VD-11, ronda 1)", async () => {
    // Arbitro, ronda 1: con la papelera pegada al borde derecho de `.silice-filas` (overflow-x: auto), el tooltip
    // centrado arriba (lo que Carbon pone por omision) salia del contenedor y lo hacia desplazarse (medido a 1366 px:
    // 1016/1083). A la izquierda se abre sobre la propia fila, hacia dentro. jsdom no mide: se fija la alineacion
    // (clase del popover de Carbon); el rectangulo se mide en navegador.
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    for (const nombre of ["Períodos", "Ejecutado"]) {
      const tabla = screen.getByRole("table", { name: nombre });
      const quitar = within(tabla).getByRole("button", { name: `Quitar ${nombre} fila 1` });
      const popover = quitar.closest(".cds--popover-container");
      expect(popover).toHaveClass("cds--popover--left");
      expect(popover).not.toHaveClass("cds--popover--top");
    }
  });

  test("la papelera va en su columna angosta y no en una de 9rem (VD-11)", async () => {
    // Medido en navegador a 1056 px: la tabla «Períodos» medía 770 px en un contenedor de 721 porque la celda de la
    // papelera (un boton de 32 px) heredaba el minimo de 9rem de las celdas de campo. jsdom no mide: aqui se fija la
    // estructura (la celda y su cabecera llevan la clase de la columna angosta) y el estilo se comprueba en estilos.test.
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    for (const nombre of ["Períodos", "Ejecutado"]) {
      const tabla = screen.getByRole("table", { name: nombre });
      const quitar = within(tabla).getByRole("button", { name: `Quitar ${nombre} fila 1` });
      expect(quitar.closest("td")).toHaveClass("silice-filas__quitar");
      const cabeceras = tabla.querySelectorAll("thead th");
      expect(cabeceras[cabeceras.length - 1]).toHaveClass("silice-filas__quitar");
      // las celdas de campo no la llevan
      expect(within(tabla).getAllByRole("textbox")[0]!.closest("td")).not.toHaveClass("silice-filas__quitar");
    }
  });

  test("un 401 avisa que la sesión venció", async () => {
    contexto = () => json({ detalle: "Sesión ausente o vencida." }, 401);
    montar();
    await waitFor(() => expect(alExpirar).toHaveBeenCalled());
  });

  test("las fechas usan el selector de fecha y el formulario se agrupa en pasos", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    for (const nombre of ["Inicio del contrato", "Inicio del primer año de obra", "Mes base de los índices"]) {
      expect(screen.getByLabelText(nombre)).toHaveAttribute("type", "date");
    }
    expect(screen.getByRole("tab", { name: "1. La cláusula" })).toBeInTheDocument();
    await irA(u, "2. Períodos y lo ejecutado");
    for (const nombre of ["Desde, Períodos fila 1", "Hasta, Períodos fila 1"]) {
      expect(screen.getByLabelText(nombre)).toHaveAttribute("type", "date");
    }
    expect(document.body.textContent).not.toContain("AAAA-MM-DD");
  });

  test("Período con tilde en la interfaz", async () => {
    const u = userEvent.setup();
    montar();
    await screen.findByLabelText("Versión del contrato");
    await irA(u, "2. Períodos y lo ejecutado");
    expect(screen.queryAllByText(/Periodos?/)).toHaveLength(0);
    expect(screen.getByRole("button", { name: "Agregar fila a Períodos" })).toBeInTheDocument();
  });
});
