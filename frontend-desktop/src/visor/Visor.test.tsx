import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import oraculo from "../../../tests/fixtures/replica/libro_minimo.json";
import type { LibroAuditadoRespuesta } from "../api/librosAuditoria";
import type { LibroVisualRespuesta } from "../api/tipos";
import { fijarCsrf } from "../api/cliente";
import { alertaConTexto } from "../test/ayudas";
import { hayArchivoPendiente, fijarArchivoPendiente } from "../paginas/inicio/archivoPendiente";
import { clave, crearHojaFalsa } from "./hojaFalsa";
import type { CrearHojaVisor } from "./hojaVisor";
import { Visor } from "./Visor";

const replica = { ...oraculo, sha256: "a".repeat(64) } as unknown as LibroVisualRespuesta;

const auditoria: LibroAuditadoRespuesta = {
  libro: { nombre: "libro_minimo.xlsx", sha256: "a".repeat(64) },
  fecha_libro: "2026-10-18",
  fecha_devolucion: "2026-10-18",
  cumple: false,
  por_severidad: { CRITICO: 1, ERROR: 0, ADVERTENCIA: 1, INFO: 0 },
  totales_libro: { TOTALGEN: "1738.407" },
  totales_silice: { TOTALGEN: "1500.00" },
  hallazgos: [
    {
      codigo: "L3",
      severidad: "CRITICO",
      descripcion: "El total no coincide con la suma",
      celda: "PLAN DE PAGOS!F12",
      impacto: "238.407",
      accion: "Corregir",
    },
    {
      codigo: "L7",
      severidad: "ADVERTENCIA",
      descripcion: "Falta la fecha de la portada",
      celda: "",
      impacto: null,
      accion: "Completar",
    },
  ],
  indicadores: [
    {
      clave: "TOTALGEN",
      titulo: "Total general",
      actual: "1738.407",
      meta: "1500.00",
      delta: "238.407",
      delta_pct: "15.89",
      sentido: "costo",
    },
  ],
};

function json(cuerpo: unknown, estado = 200): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

const libroXlsx = () =>
  new File([new Uint8Array([80, 75, 3, 4])], "libro_minimo.xlsx", {
    type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  });

async function soltar(usuario: ReturnType<typeof userEvent.setup>, archivo = libroXlsx()) {
  const entrada = document.querySelector('input[type="file"]') as HTMLInputElement;
  await usuario.upload(entrada, archivo);
}

describe("Visor", () => {
  const fetchFalso = vi.fn<typeof fetch>();
  const hoja = crearHojaFalsa("PORTADA");
  const crearHoja = vi.fn<CrearHojaVisor>(async () => hoja);

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchFalso);
    fetchFalso.mockReset();
    fijarCsrf("csrf-de-prueba");
    hoja.posiciones.clear();
    hoja.posiciones.set(clave({ hoja: "PLAN DE PAGOS", fila0: 11, columna0: 5 }), { x: 300, y: 120, ancho: 80, alto: 20 });
    hoja.fijarHoja("PORTADA");
    crearHoja.mockClear();
    hoja.irA.mockClear();
    hoja.destruir.mockClear();
    fetchFalso.mockImplementation(async (entrada) => {
      const ruta = String(entrada);
      if (ruta.endsWith("/v1/libros/replica")) return json(replica);
      if (ruta.endsWith("/v1/libros/auditoria")) return json(auditoria);
      return json({ detalle: "ruta inesperada" }, 404);
    });
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  test("al principio invita a soltar el libro .xlsx y no muestra la hoja", () => {
    render(<Visor crearHoja={crearHoja} />);
    expect(screen.getByRole("button", { name: /Suelte aquí el libro \.xlsx de la empresa/ })).toBeInTheDocument();
    expect(fetchFalso).not.toHaveBeenCalled();
  });

  test("la fecha de auditoria empieza en hoy y se puede editar", async () => {
    vi.useFakeTimers({ toFake: ["Date"], now: new Date(2026, 9, 18, 9, 30) });
    render(<Visor crearHoja={crearHoja} />);
    const campo = screen.getByLabelText("Fecha de la revisión") as HTMLInputElement;
    expect(campo.value).toBe("2026-10-18");
    expect(screen.getByText("Con esta fecha se revisa el libro y se fecha el libro corregido que se devuelve")).toBeInTheDocument();
    vi.useRealTimers();
    const usuario = userEvent.setup();
    await usuario.clear(campo);
    await usuario.type(campo, "2026-11-02");
    expect(campo.value).toBe("2026-11-02");
  });

  test("al soltar el libro llama a replica y a auditoria en paralelo con el libro y la fecha", async () => {
    const usuario = userEvent.setup();
    fetchFalso.mockImplementation(() => new Promise<Response>(() => {}));
    render(<Visor crearHoja={crearHoja} />);
    const campo = screen.getByLabelText("Fecha de la revisión");
    await usuario.clear(campo);
    await usuario.type(campo, "2026-11-02");
    await soltar(usuario);

    // Las dos llamadas salen antes de que alguna conteste.
    await waitFor(() => expect(fetchFalso).toHaveBeenCalledTimes(2));
    const rutas = fetchFalso.mock.calls.map((c) => String(c[0])).sort();
    expect(rutas).toEqual(["/v1/libros/auditoria", "/v1/libros/replica"]);
    for (const [, init] of fetchFalso.mock.calls) {
      expect(init?.method).toBe("POST");
      expect(new Headers(init?.headers).get("X-Silice-CSRF")).toBe("csrf-de-prueba");
      const cuerpo = init?.body as FormData;
      expect((cuerpo.get("libro") as File).name).toBe("libro_minimo.xlsx");
    }
    const auditar = fetchFalso.mock.calls.find((c) => String(c[0]).endsWith("auditoria"));
    expect((auditar?.[1]?.body as FormData).get("fecha_devolucion")).toBe("2026-11-02");
  });

  test("mientras carga muestra esqueletos y avisa que esta ocupado", async () => {
    const usuario = userEvent.setup();
    fetchFalso.mockImplementation(() => new Promise<Response>(() => {}));
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    const zona = await screen.findByRole("status", { name: /Cargando el libro/ });
    expect(zona).toHaveAttribute("aria-busy", "true");
    expect(document.querySelector("[class*=\"cds--skeleton\"]")).not.toBeNull();
  });

  test("con la respuesta muestra los indicadores, los conteos y la lista de hallazgos", async () => {
    const usuario = userEvent.setup();
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    const franja = await screen.findByRole("region", { name: "Indicadores del libro" });
    expect(within(franja).getByText("1.738,407")).toBeInTheDocument();
    // V-15: en el Libro la referencia es el total de Silice, no una «Meta».
    expect(within(franja).queryByText(/^Meta/)).toBeNull();
    expect(within(franja).getAllByText(/^Según Sílice/).length).toBeGreaterThan(0);
    // Los conteos por severidad salen una sola vez: en los filtros de la lista, no en la franja (M3).
    expect(within(franja).queryByRole("group", { name: "Hallazgos por severidad" })).toBeNull();
    const filtros = screen.getByRole("group", { name: "Filtrar por severidad" });
    expect(within(filtros).getByText("Crítico 1")).toBeInTheDocument();
    expect(screen.getByText("El total no coincide con la suma")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: /Sin celda en el libro/ })).toBeInTheDocument();
    expect(crearHoja).toHaveBeenCalledTimes(1);
  });

  test("las hojas visibles tienen su pestana y la oculta no", async () => {
    const usuario = userEvent.setup();
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await screen.findByRole("tablist", { name: "Hojas del libro" });
    expect(screen.getByRole("tab", { name: "PORTADA" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /^PLAN DE PAGOS/ })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "AUX" })).not.toBeInTheDocument();
  });

  // D-5 (MOD-5): axe `aria-valid-attr-value` critico con el libro abierto. La regla de axe exige que el aria-controls
  // de todo elemento que no este con aria-selected="false" ni aria-expanded="false" nombre ids que existen; la pestana
  // elegida, ademas, controla el panel que muestra la hoja (el lienzo), y ese panel se nombra con la pestana.
  test("la pestana elegida controla un panel que existe y contiene la hoja; ningun aria-controls queda colgando (D-5)", async () => {
    const usuario = userEvent.setup();
    const { container } = render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await screen.findByRole("tablist", { name: "Hojas del libro" });

    const comprobar = (nombre: RegExp) => {
      const pestana = screen.getByRole("tab", { name: nombre });
      expect(pestana).toHaveAttribute("aria-selected", "true");
      const panel = document.getElementById(pestana.getAttribute("aria-controls") ?? "");
      expect(panel).not.toBeNull();
      expect(panel).toHaveAttribute("role", "tabpanel");
      expect(panel).toHaveAttribute("aria-labelledby", pestana.id);
      expect(panel).toContainElement(container.querySelector(".visor__lienzo") as HTMLElement);
      for (const el of container.querySelectorAll("[aria-controls]")) {
        if (el.getAttribute("aria-selected") === "false" || el.getAttribute("aria-expanded") === "false") continue;
        for (const id of (el.getAttribute("aria-controls") ?? "").split(/\s+/).filter(Boolean)) {
          expect(document.getElementById(id), `aria-controls="${id}" de ${el.outerHTML.slice(0, 80)}`).not.toBeNull();
        }
      }
    };

    await waitFor(() => expect(screen.getByRole("tab", { name: /^PLAN DE PAGOS/ })).toHaveAttribute("aria-selected", "true"));
    comprobar(/^PLAN DE PAGOS/);
    await usuario.click(screen.getByRole("tab", { name: "PORTADA" }));
    act(() => {
      hoja.fijarHoja("PORTADA");
      hoja.cambiar();
    });
    await waitFor(() => expect(screen.getByRole("tab", { name: "PORTADA" })).toHaveAttribute("aria-selected", "true"));
    comprobar(/^PORTADA$/);
    // La conducta no cambia: el lienzo sigue nombrado y fuera del orden de Tab (m3).
    expect(screen.getByRole("group", { name: "Hoja del libro, solo lectura" })).toBeInTheDocument();
  });

  test("un hallazgo en una hoja oculta va al grupo de ocultos y dice cual", async () => {
    const usuario = userEvent.setup();
    const conOculta = {
      ...auditoria,
      hallazgos: [{ ...auditoria.hallazgos[0], descripcion: "Error en la hoja auxiliar", celda: "AUX!A1" }],
    };
    fetchFalso.mockImplementation(async (entrada) =>
      String(entrada).endsWith("/replica") ? json(replica) : json(conOculta),
    );
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    const grupo = await screen.findByRole("region", { name: /En hoja, fila o columna oculta/ });
    expect(within(grupo).getByText("Error en la hoja auxiliar")).toBeInTheDocument();
    expect(within(grupo).getByText("hoja AUX oculta")).toBeInTheDocument();
  });

  test("elegir una pestana cambia de hoja", async () => {
    const usuario = userEvent.setup();
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await usuario.click(await screen.findByRole("tab", { name: "PORTADA" }));
    expect(hoja.irAHoja).toHaveBeenLastCalledWith("PORTADA");
    hoja.irAHoja.mockClear();
    await usuario.click(await screen.findByRole("tab", { name: /^PLAN DE PAGOS/ }));
    expect(hoja.irAHoja).toHaveBeenCalledWith("PLAN DE PAGOS");
  });

  test("clic en un hallazgo lleva la hoja a su celda", async () => {
    const usuario = userEvent.setup();
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await usuario.click(await screen.findByText("El total no coincide con la suma"));
    expect(hoja.irA).toHaveBeenCalledWith({ hoja: "PLAN DE PAGOS", fila0: 11, columna0: 5 });
  });

  test("clic en una celda marcada resalta la fila de la lista y le da el foco", async () => {
    const usuario = userEvent.setup();
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await screen.findByText("El total no coincide con la suma");
    act(() => hoja.seleccionar({ hoja: "PLAN DE PAGOS", fila0: 11, columna0: 5 }));
    const fila = screen.getByText("El total no coincide con la suma").closest("tr");
    expect(fila).toHaveAttribute("aria-current", "true");
    expect(fila).toHaveFocus();
  });

  test("clic en una celda sin hallazgo no cambia la seleccion de la lista", async () => {
    const usuario = userEvent.setup();
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await screen.findByText("El total no coincide con la suma");
    act(() => hoja.seleccionar({ hoja: "PORTADA", fila0: 0, columna0: 0 }));
    expect(screen.getByText("El total no coincide con la suma").closest("tr")).not.toHaveAttribute("aria-current");
  });

  test("pinta el halo del hallazgo sobre su celda cuando esa hoja esta a la vista", async () => {
    const usuario = userEvent.setup();
    const { container } = render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await screen.findByText("El total no coincide con la suma");
    // El libro abre en la hoja del hallazgo (M2): el halo ya esta.
    expect(container.querySelectorAll(".halo")).toHaveLength(1);
    hoja.fijarHoja("PORTADA");
    act(() => hoja.cambiar());
    expect(container.querySelectorAll(".halo")).toHaveLength(0);
    hoja.fijarHoja("PLAN DE PAGOS");
    act(() => hoja.cambiar());
    expect(container.querySelectorAll(".halo")).toHaveLength(1);
  });

  test("el libro abre en la primera hoja con hallazgos, no en la primera del libro (M2)", async () => {
    const usuario = userEvent.setup();
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await screen.findByRole("tablist", { name: "Hojas del libro" });
    await waitFor(() => expect(hoja.irAHoja).toHaveBeenCalledWith("PLAN DE PAGOS"));
    expect(screen.getByRole("tab", { name: /PLAN DE PAGOS/ })).toHaveAttribute("aria-selected", "true");
  });

  test("si ninguna hoja tiene hallazgos, abre en la primera (M2)", async () => {
    const usuario = userEvent.setup();
    fetchFalso.mockImplementation(async (entrada) =>
      String(entrada).endsWith("/replica") ? json(replica) : json({ ...auditoria, hallazgos: [] }),
    );
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await screen.findByRole("tablist", { name: "Hojas del libro" });
    expect(hoja.irAHoja).not.toHaveBeenCalled();
  });

  test("cada pestana con hallazgos lleva su conteo y la severidad mas grave, dicho con texto (M2)", async () => {
    const usuario = userEvent.setup();
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    const pestana = await screen.findByRole("tab", { name: /PLAN DE PAGOS/ });
    expect(pestana).toHaveTextContent(/PLAN DE PAGOS\s*1/);
    expect(within(pestana).getByText(/1 hallazgo, el más grave: Crítico/)).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "PORTADA" })).toBeInTheDocument();
  });

  test("con una ranura de cabecera, la fecha, el nombre del libro y Cambiar libro van alli (M3)", async () => {
    const usuario = userEvent.setup();
    const ranura = document.createElement("div");
    document.body.appendChild(ranura);
    const { container } = render(<Visor crearHoja={crearHoja} ranuraCabecera={ranura} />);
    expect(within(ranura).getByLabelText("Fecha de la revisión")).toBeInTheDocument();
    expect(container.querySelector(".visor__barra")).toBeNull();
    await soltar(usuario);
    await within(ranura).findByText("libro_minimo.xlsx");
    expect(within(ranura).getAllByText("Cambiar libro").length).toBeGreaterThan(0);
    ranura.remove();
  });

  test("sin ranura aun (null) no pinta los controles ni los duplica (M3)", () => {
    render(<Visor crearHoja={crearHoja} ranuraCabecera={null} />);
    expect(screen.queryByLabelText("Fecha de la revisión")).toBeNull();
  });

  test("el h1 es de la pagina que aloja al visor, no del visor (V-8)", () => {
    render(<Visor crearHoja={crearHoja} />);
    expect(screen.queryByRole("heading", { level: 1 })).toBeNull();
  });

  test("el estado vacio tiene titulo y explica para que sirve la fecha de auditoria (m5)", () => {
    render(<Visor crearHoja={crearHoja} />);
    expect(screen.getByRole("heading", { level: 2, name: /libro/i })).toBeInTheDocument();
    expect(screen.getByText(/fecha de la revisión/i, { selector: ".visor__ayuda-fecha, .visor__ayuda-fecha *" })).toBeInTheDocument();
  });

  test("al cargar dice con texto que esta pasando (m4)", async () => {
    const usuario = userEvent.setup();
    fetchFalso.mockImplementation(() => new Promise<Response>(() => {}));
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    expect(await screen.findByText("Leyendo el libro y auditándolo…")).toBeInTheDocument();
  });

  test("la hoja del libro no es un tabulador mas: el lienzo se nombra y no entra en el orden de Tab (m3)", async () => {
    const usuario = userEvent.setup();
    const { container } = render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await screen.findByRole("tablist", { name: "Hojas del libro" });
    const lienzo = container.querySelector(".visor__lienzo") as HTMLElement;
    expect(lienzo).toHaveAttribute("role", "group");
    expect(lienzo).toHaveAttribute("aria-label", "Hoja del libro, solo lectura");
  });

  test("un error de la API se muestra con su detalle tal cual", async () => {
    const usuario = userEvent.setup();
    fetchFalso.mockImplementation(async (entrada) => {
      if (String(entrada).endsWith("/replica")) return json(replica);
      return json({ detalle: "El archivo no es un libro de Excel válido." }, 422);
    });
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    expect(await alertaConTexto()).toHaveTextContent("El archivo no es un libro de Excel válido.");
    expect(screen.getByRole("button", { name: /Suelte aquí el libro \.xlsx de la empresa/ })).toBeInTheDocument();
  });

  test("un archivo que no es .xlsx ni se envia", async () => {
    const usuario = userEvent.setup({ applyAccept: false });
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario, new File(["x"], "notas.txt", { type: "text/plain" }));
    expect(await alertaConTexto()).toHaveTextContent(/\.xlsx/);
    expect(fetchFalso).not.toHaveBeenCalled();
  });

  test("cambiar la fecha con un libro cargado vuelve a auditar sin pedir otra vez la replica", async () => {
    const usuario = userEvent.setup();
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await screen.findByText("El total no coincide con la suma");
    fetchFalso.mockClear();
    const campo = screen.getByLabelText("Fecha de la revisión");
    await usuario.clear(campo);
    await usuario.type(campo, "2026-12-01");
    await waitFor(() => expect(fetchFalso).toHaveBeenCalled());
    const rutas = fetchFalso.mock.calls.map((c) => String(c[0]));
    expect(rutas.every((r) => r.endsWith("/auditoria"))).toBe(true);
    const ultima = fetchFalso.mock.calls[fetchFalso.mock.calls.length - 1];
    expect((ultima[1]?.body as FormData).get("fecha_devolucion")).toBe("2026-12-01");
  });

  test("cambiar la fecha mientras el libro carga termina de cargar y audita con la fecha nueva", async () => {
    const usuario = userEvent.setup();
    let abrirPuerta: () => void = () => {};
    const puerta = new Promise<void>((resolver) => {
      abrirPuerta = resolver;
    });
    fetchFalso.mockImplementation(async (entrada) => {
      await puerta;
      return String(entrada).endsWith("/v1/libros/replica") ? json(replica) : json(auditoria);
    });
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await screen.findByRole("status", { name: /Cargando el libro/ });
    const campo = screen.getByLabelText("Fecha de la revisión");
    await usuario.clear(campo);
    await usuario.type(campo, "2026-12-01");
    abrirPuerta();
    expect(await screen.findByText("El total no coincide con la suma")).toBeInTheDocument();
    expect(screen.queryByRole("status", { name: /Cargando el libro/ })).toBeNull();
    const auditorias = fetchFalso.mock.calls.filter((c) => String(c[0]).endsWith("/v1/libros/auditoria"));
    expect((auditorias[auditorias.length - 1][1]?.body as FormData).get("fecha_devolucion")).toBe("2026-12-01");
  });

  test("una API sin el campo indicadores no rompe la franja", async () => {
    const usuario = userEvent.setup();
    const sin = { ...auditoria, indicadores: undefined };
    fetchFalso.mockImplementation(async (entrada) =>
      String(entrada).endsWith("/replica") ? json(replica) : json(sin),
    );
    render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    expect(await screen.findByRole("region", { name: "Indicadores del libro" })).toBeInTheDocument();
  });

  test("mientras Univer prepara la hoja, el lienzo muestra un esqueleto", async () => {
    const usuario = userEvent.setup();
    const lenta = vi.fn(() => new Promise<never>(() => {}));
    render(<Visor crearHoja={lenta} />);
    await soltar(usuario);
    await screen.findByText("El total no coincide con la suma");
    expect(document.querySelector(".visor__lienzo .visor__esqueleto-sobre")).not.toBeNull();
  });

  test("si la hoja no se puede dibujar lo dice en la alerta", async () => {
    const usuario = userEvent.setup();
    const rota = vi.fn(() => Promise.reject(new Error("sin canvas")));
    render(<Visor crearHoja={rota} />);
    await soltar(usuario);
    expect(await alertaConTexto()).toHaveTextContent(/no se pudo dibujar la hoja/i);
  });

  test("un 401 de la API avisa que la sesion vencio", async () => {
    const usuario = userEvent.setup();
    const alExpirar = vi.fn();
    fetchFalso.mockImplementation(async () => json({ detalle: "Sesión vencida." }, 401));
    render(<Visor crearHoja={crearHoja} alExpirar={alExpirar} />);
    await soltar(usuario);
    await alertaConTexto();
    expect(alExpirar).toHaveBeenCalled();
  });

  test("al desmontarse destruye el visor de la hoja", async () => {
    const usuario = userEvent.setup();
    const vista = render(<Visor crearHoja={crearHoja} />);
    await soltar(usuario);
    await screen.findByText("El total no coincide con la suma");
    vista.unmount();
    expect(hoja.destruir).toHaveBeenCalled();
  });

  test("al montar toma el archivo que Inicio dejo pendiente y lo carga con la fecha del visor", async () => {
    fijarArchivoPendiente(libroXlsx(), "propio");
    render(<Visor crearHoja={crearHoja} />);
    // «Revisión de sentido» pregunta si hay revisora al abrirse el libro: aquí se cuentan solo las llamadas del libro.
    const delLibro = () => fetchFalso.mock.calls.filter((c) => !String(c[0]).includes("/v1/libros/sentido"));
    await waitFor(() => expect(delLibro()).toHaveLength(2));
    const rutas = delLibro().map((c) => String(c[0])).sort();
    expect(rutas).toEqual(["/v1/libros/auditoria", "/v1/libros/replica"]);
    const auditar = fetchFalso.mock.calls.find((c) => String(c[0]).endsWith("auditoria"));
    expect(((auditar?.[1]?.body as FormData).get("libro") as File).name).toBe("libro_minimo.xlsx");
    expect((auditar?.[1]?.body as FormData).get("fecha_devolucion")).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    await screen.findByText("El total no coincide con la suma");
    // Quien lo toma se hace cargo: no queda pendiente.
    expect(hayArchivoPendiente()).toBe(false);
  });

  test("sin archivo pendiente no pide nada al montar", () => {
    render(<Visor crearHoja={crearHoja} />);
    expect(fetchFalso).not.toHaveBeenCalled();
  });

  describe("zoom de la hoja", () => {
    beforeEach(() => {
      hoja.fijarZoom.mockClear();
      localStorage.clear();
      document.documentElement.removeAttribute("style");
      delete document.documentElement.dataset.siliceLetra;
    });

    async function abierto() {
      const usuario = userEvent.setup();
      render(<Visor crearHoja={crearHoja} />);
      await soltar(usuario);
      await screen.findByRole("tablist", { name: "Hojas del libro" });
      await waitFor(() => expect(hoja.fijarZoom).toHaveBeenCalled());
      return usuario;
    }

    test("la barra de la hoja trae el control de zoom y la pagina sigue con un solo h1 (o ninguno propio)", async () => {
      await abierto();
      expect(screen.getByRole("group", { name: "Zoom de la hoja" })).toBeInTheDocument();
      expect(document.querySelectorAll("h1").length).toBeLessThanOrEqual(1);
    });

    test("al crear el lienzo se le pasa la razon vigente como tercer argumento (sin un cuadro al 100 %)", async () => {
      localStorage.setItem("silice.zoom-hoja", "200");
      document.documentElement.dataset.siliceLetra = "grande";
      const usuario = userEvent.setup();
      render(<Visor crearHoja={crearHoja} />);
      await soltar(usuario);
      await waitFor(() => expect(crearHoja).toHaveBeenCalled());
      expect(crearHoja.mock.calls[0][2]).toBe(2.5);
    });

    test("los botones cambian el zoom y se lo piden al lienzo sin recrearlo", async () => {
      const usuario = await abierto();
      const llamadas = crearHoja.mock.calls.length;
      await usuario.click(screen.getByRole("button", { name: "Acercar la hoja" }));
      expect(hoja.fijarZoom).toHaveBeenLastCalledWith(1.1);
      expect(within(screen.getByRole("group", { name: "Zoom de la hoja" })).getByRole("status")).toHaveTextContent("110 %");
      await usuario.click(screen.getByRole("button", { name: "Restablecer el zoom de la hoja al 100 %" }));
      expect(hoja.fijarZoom).toHaveBeenLastCalledWith(1);
      expect(crearHoja.mock.calls.length).toBe(llamadas);
      expect(hoja.destruir).not.toHaveBeenCalled();
    });

    test("al cambiar el tamano de letra el lienzo recibe la nueva razon en vivo, sin recrearse", async () => {
      await abierto();
      const llamadas = crearHoja.mock.calls.length;
      await act(async () => {
        document.documentElement.dataset.siliceLetra = "muy-grande";
      });
      await waitFor(() => expect(hoja.fijarZoom).toHaveBeenLastCalledWith(1.5));
      expect(crearHoja.mock.calls.length).toBe(llamadas);
      expect(hoja.destruir).not.toHaveBeenCalled();
    });

    test("Ctrl + rueda sobre el lienzo y Ctrl + + con el foco en la hoja usan el zoom propio", async () => {
      await abierto();
      const lienzo = screen.getByRole("group", { name: "Hoja del libro, solo lectura" });
      act(() => {
        lienzo.dispatchEvent(new WheelEvent("wheel", { deltaY: -100, ctrlKey: true, bubbles: true, cancelable: true }));
      });
      expect(hoja.fijarZoom).toHaveBeenLastCalledWith(1.1);
      const boton = screen.getByRole("button", { name: "Acercar la hoja" });
      boton.focus();
      act(() => {
        boton.dispatchEvent(new KeyboardEvent("keydown", { key: "+", ctrlKey: true, bubbles: true, cancelable: true }));
      });
      expect(hoja.fijarZoom).toHaveBeenLastCalledWith(1.2);
    });

    test("F7: muestra aviso_historial cuando viene en la respuesta de auditoría", async () => {
      fetchFalso.mockImplementation(async (entrada) => {
        const ruta = String(entrada);
        if (ruta.endsWith("/v1/libros/replica")) return json(replica);
        if (ruta.endsWith("/v1/libros/auditoria")) {
          return json({ ...auditoria, aviso_historial: "No se pudo guardar en el historial." });
        }
        return json({ detalle: "ruta inesperada" }, 404);
      });
      await abierto();
      expect(await screen.findByText("No se pudo guardar en el historial.")).toBeInTheDocument();
    });
  });

  // Capacidad B, T8 (ficha: docs/planes/2026-12-14-ficha-revisar-sentido.md): «Revisión de sentido» vive en el panel lateral,
  // debajo de «Hallazgos», y sus avisos «S» no tocan nada de la auditoría.
  describe("revisión de sentido en el panel lateral", () => {
    const REVISION = {
      sesion: 7,
      revisor: "guionado",
      motivo_fin: "terminar",
      avisos: [
        {
          id: "A1",
          codigo: "S2",
          tipo: "rendimiento_fuera_de_rango",
          tipo_texto: "Rendimiento fuera de rango",
          fila: 12,
          hoja: "PLAN DE PAGOS",
          evidencia: "El monto de la fila 12 parece desproporcionado.",
          celdas: [{ ref: "PLAN DE PAGOS!F12", contenido: "1738,407" }],
          estado: "pendiente",
        },
        {
          id: "A2",
          codigo: "S4",
          tipo: "partida_duplicada",
          tipo_texto: "Partida duplicada",
          fila: 14,
          hoja: "PLAN DE PAGOS",
          evidencia: "Dos partidas describen lo mismo.",
          celdas: [{ ref: "PLAN DE PAGOS!B14", contenido: "Friso liso" }],
          estado: "pendiente",
        },
      ],
      rechazados: 0,
      repetidos: 0,
      descartados: 0,
    };

    beforeEach(() => {
      const base = fetchFalso.getMockImplementation();
      fetchFalso.mockImplementation(async (entrada, init) => {
        const ruta = String(entrada);
        if (ruta.endsWith("/v1/libros/sentido/disponible")) {
          return json({ disponible: true, motivo: "", envia_fuera_del_equipo: false, permiso_empresa: false });
        }
        if (ruta.endsWith("/v1/libros/sentido") && init?.method === "POST") return json(REVISION, 201);
        return base ? base(entrada, init) : json({ detalle: "ruta inesperada" }, 404);
      });
    });

    async function abrirLibro() {
      const usuario = userEvent.setup();
      render(<Visor crearHoja={crearHoja} />);
      await soltar(usuario);
      await screen.findByRole("heading", { name: /^Hallazgos \(/ });
      return usuario;
    }

    const hallazgos = () => screen.getByRole("region", { name: "Hallazgos de la auditoría" });
    const pestanas = () => screen.getAllByRole("tab").map((t) => t.textContent);

    test("va debajo de «Hallazgos», en el mismo panel lateral, como un apartado aparte con su título", async () => {
      await abrirLibro();
      const sentido = await screen.findByRole("region", { name: "Revisión de sentido (informativa)" });
      expect(sentido.parentElement).toBe(hallazgos().parentElement);
      expect(sentido.parentElement).toHaveClass("visor__lista");
      expect(hallazgos().compareDocumentPosition(sentido) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
      expect(hallazgos()).not.toContainElement(sentido);
    });

    test("el conteo «Hallazgos (n)», sus filtros, «Por causa raíz» y el resumen de las pestañas no cambian con avisos «S»", async () => {
      const usuario = await abrirLibro();
      const conteo = screen.getByRole("heading", { name: /^Hallazgos \(/ }).textContent;
      await waitFor(() => expect(document.querySelectorAll(".halo").length).toBeGreaterThan(0));
      const halos = document.querySelectorAll(".halo").length;
      const antes = { lista: hallazgos().textContent, pestanas: pestanas(), filtros: screen.getByRole("group", { name: "Filtrar por severidad" }).textContent };
      expect(conteo).toBe("Hallazgos (2)");

      await usuario.click(await screen.findByRole("button", { name: "Revisar el sentido" }));
      await screen.findByRole("group", { name: "Resultado de la revisión" });
      expect(screen.getAllByRole("button", { name: /^Es un error/ })).toHaveLength(2);

      expect(screen.getByRole("heading", { name: /^Hallazgos \(/ }).textContent).toBe("Hallazgos (2)");
      expect(hallazgos().textContent).toBe(antes.lista);
      expect(pestanas()).toEqual(antes.pestanas);
      expect(screen.getByRole("group", { name: "Filtrar por severidad" }).textContent).toBe(antes.filtros);
      // Los avisos «S» no entran en la lista de hallazgos ni se pintan en la hoja.
      expect(within(hallazgos()).queryByText(/Rendimiento fuera de rango/)).toBeNull();
      expect(document.querySelectorAll(".halo")).toHaveLength(halos);
    });

    test("revisar no vuelve a auditar ni a pedir la réplica del libro", async () => {
      const usuario = await abrirLibro();
      await usuario.click(await screen.findByRole("button", { name: "Revisar el sentido" }));
      await screen.findByRole("group", { name: "Resultado de la revisión" });
      const rutas = fetchFalso.mock.calls.map((c) => String(c[0]));
      expect(rutas.filter((r) => r.endsWith("/v1/libros/auditoria"))).toHaveLength(1);
      expect(rutas.filter((r) => r.endsWith("/v1/libros/replica"))).toHaveLength(1);
      const revision = fetchFalso.mock.calls.find((c) => String(c[0]).endsWith("/v1/libros/sentido") && c[1]?.method === "POST");
      expect(((revision?.[1]?.body as FormData).get("libro") as File).name).toBe("libro_minimo.xlsx");
    });

    test("RF-238: con avisos «S» en pantalla, «Descargar PDF» pide el informe solo con el libro y la fecha: ningún aviso viaja", async () => {
      const usuario = await abrirLibro();
      await usuario.click(await screen.findByRole("button", { name: "Revisar el sentido" }));
      await screen.findByRole("group", { name: "Resultado de la revisión" });
      Object.defineProperty(URL, "createObjectURL", { value: vi.fn(() => "blob:falso"), configurable: true });
      Object.defineProperty(URL, "revokeObjectURL", { value: vi.fn(), configurable: true });
      vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
      const base = fetchFalso.getMockImplementation();
      fetchFalso.mockImplementation(async (entrada, init) => {
        if (String(entrada).endsWith("/v1/libros/auditoria/pdf")) {
          return new Response("%PDF-1.4", { status: 200, headers: { "Content-Disposition": 'attachment; filename="hallazgos.pdf"' } });
        }
        return base ? base(entrada, init) : json({ detalle: "ruta inesperada" }, 404);
      });
      await usuario.click(screen.getByRole("button", { name: "Descargar PDF" }));
      await waitFor(() => expect(fetchFalso.mock.calls.filter((c) => String(c[0]).endsWith("/v1/libros/auditoria/pdf"))).toHaveLength(1));
      const pedido = fetchFalso.mock.calls.find((c) => String(c[0]).endsWith("/v1/libros/auditoria/pdf"));
      const cuerpo = pedido?.[1]?.body as FormData;
      expect([...cuerpo.keys()].sort()).toEqual(["fecha_devolucion", "libro"]);
      const textos = [...cuerpo.values()].filter((v): v is string => typeof v === "string").join(" ");
      expect(textos).not.toContain("desproporcionado");
      expect(textos).not.toContain("Friso liso");
    });

    test("elegir un aviso lleva la hoja a su celda con el mismo irA que usa la lista de hallazgos", async () => {
      const usuario = await abrirLibro();
      await usuario.click(await screen.findByRole("button", { name: "Revisar el sentido" }));
      await screen.findByRole("group", { name: "Resultado de la revisión" });
      hoja.irA.mockClear();
      await usuario.click(screen.getByRole("button", { name: "S2, Rendimiento fuera de rango, fila 12" }));
      expect(hoja.irA).toHaveBeenCalledExactlyOnceWith({ hoja: "PLAN DE PAGOS", fila0: 11, columna0: 5 });
    });

    test("sin disponibilidad, el apartado dice solo el motivo y la auditoría queda como estaba", async () => {
      const motivo = "La revisión de sentido todavía no está conectada en esta instalación.";
      const base = fetchFalso.getMockImplementation();
      fetchFalso.mockImplementation(async (entrada, init) =>
        String(entrada).endsWith("/v1/libros/sentido/disponible")
          ? json({ disponible: false, motivo, envia_fuera_del_equipo: null, permiso_empresa: false })
          : (base?.(entrada, init) ?? json({ detalle: "ruta inesperada" }, 404)),
      );
      await abrirLibro();
      expect(await screen.findByText(motivo)).toBeVisible();
      expect(screen.queryByRole("button", { name: "Revisar el sentido" })).toBeNull();
      expect(screen.getByRole("heading", { name: "Hallazgos (2)" })).toBeVisible();
    });

    test("al abrir otro libro el apartado vuelve a empezar: no arrastra los avisos del anterior", async () => {
      const usuario = await abrirLibro();
      await usuario.click(await screen.findByRole("button", { name: "Revisar el sentido" }));
      await screen.findByRole("group", { name: "Resultado de la revisión" });
      const otraAuditoria = { ...auditoria, libro: { nombre: "otro.xlsx", sha256: "b".repeat(64) } };
      const base = fetchFalso.getMockImplementation();
      fetchFalso.mockImplementation(async (entrada, init) =>
        String(entrada).endsWith("/v1/libros/auditoria") ? json(otraAuditoria) : (base?.(entrada, init) ?? json({}, 404)),
      );
      const entrada = document.querySelector('input[type="file"]') as HTMLInputElement;
      await usuario.upload(entrada, new File([new Uint8Array([80, 75, 3, 4])], "otro.xlsx"));
      await screen.findByRole("button", { name: "Revisar el sentido" });
      expect(screen.queryByRole("group", { name: "Resultado de la revisión" })).toBeNull();
    });
  });
});
