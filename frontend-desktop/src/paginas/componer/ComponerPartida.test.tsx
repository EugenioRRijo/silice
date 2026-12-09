import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { fijarCsrf } from "../../api/cliente";
import type { SesionRespuesta } from "../../api/tipos";
import { ContextoAplicacion } from "../../shell/contexto";
import type { Aplicacion } from "../../shell/contexto";
import { formulariosSucios, olvidarFormularios } from "../../shell/sucio";
import { ComponerPartida } from "./ComponerPartida";
import type { PartidaCompuesta } from "./ComponerPartida";

// Tarea 9 del plan F4: la composición de una partida, sin h1 ni navegación, para la pantalla «Componer una partida» (que
// sigue en Ctrl+K hasta F5) y para el panel de «Agregar partida». `nivelDelTitulo` es el nivel del título que la
// encabeza: sus bloques van un nivel por debajo. Al guardar avisa con la partida guardada. Datos ficticios; el servidor
// se simula con la forma de `api/rutas/composicion.py`.

function json(cuerpo: unknown, estado = 200): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

const SESION: SesionRespuesta = {
  login: "ana",
  nombre: "Ana Pérez",
  roles: ["arma"],
  csrf: "tok",
  debe_cambiar_clave: false,
  acciones: ["editar_hoja", "leer_proyecto"],
  modo_entrega: false,
};

const VACIA = {
  estado: "vacio",
  aviso: "Comience por la cabecera (código y descripción) y declare al menos un insumo.",
  desglose: null,
  advertencias: [],
  requiere_justificacion: false,
  contraste: null,
};
const GUARDADO = {
  precio_unitario: "120.00",
  mensaje: "Composición guardada para la partida Z-99: precio unitario 120,00.",
  justificada: false,
  avisos: [],
};
const SIN_VARIANTES = { lista: { nombre: "Lista ficticia de Bs", moneda: "Bs", fecha: "2026-10-26" }, lista_nueva: false, variantes: [] };
const CON_LISTA = {
  moneda: "Bs",
  declarada: true,
  lista: { nombre: "Lista ficticia de Bs", moneda: "Bs", fecha: "2026-10-25", origen: "prueba" },
  aviso: null,
};

const ESPERA = { timeout: 3000 };
// RF-168: al elegir una partida existente, la región viva de la cabecera dice también que quedó bloqueada.
const AVISO_BLOQUEADAS = "La descripción y la unidad quedaron bloqueadas: la partida ya existe.";

// Pulido F5, Tarea 1: el «Código» busca en el catálogo (`GET /v1/buscar/partidas`) y en las partidas viales de Sílice
// (`GET /v1/consulta/partidas_viales`). Datos ficticios con la forma de `api/rutas/busqueda.py` y `api/rutas/consulta.py`.
const DEL_CATALOGO = {
  rotulo: "Partidas del catálogo",
  resultados: [
    {
      clave: "partida:FIC-02",
      codigo: "FIC-02",
      descripcion: "Relleno compactado ficticio",
      unidad: "m3",
      dominio: "civil",
      tiene_composicion: true,
    },
    {
      clave: "partida:FIC-03",
      codigo: "FIC-03",
      descripcion: "Piedra picada ficticia",
      unidad: "kg",
      dominio: "civil",
      tiene_composicion: true,
    },
    {
      clave: "partida:FIC-04",
      codigo: "FIC-04",
      descripcion: "Tubería ficticia sin composición",
      unidad: "m",
      dominio: "civil",
      tiene_composicion: false,
    },
  ],
  hay_mas: false,
};
const VIALES = {
  tabla: "partidas_viales",
  resultados: [
    {
      valor: "C-000.000.002",
      etiqueta: "Base granular compactada (C-000.000.002, m3)",
      fuente: "Partidas viales de Sílice",
      descripcion: "Base granular compactada",
      unidad: "m3",
    },
  ],
  hay_mas: false,
};
// AC4: las unidades que ya usa el catalogo, con la forma de `GET /v1/consulta/unidades`.
const UNIDADES = { unidades: [{ unidad: "m3", usos: 5, grafias: ["m3", "m³"] }, { unidad: "kg", usos: 2, grafias: ["kg"] }] };
const CODIGO_MAL_FORMADO =
  "Un código lleva letras sin tilde, cifras, punto, guion o guion bajo, sin espacios y hasta 64 caracteres, por ejemplo «E-411». Si escribió una descripción, póngala en «Descripción» y busque aquí el código por sus palabras.";
const AYUDA_DEL_CODIGO =
  "Escriba una palabra de la descripción o el código y elija de la lista, por ejemplo «zanja» o «E-411»; también puede escribir uno propio. Con este código la partida queda en el catálogo de la empresa; si ya existe, se cargan sus tablas.";

describe("ComponerPartida (Tarea 9)", () => {
  const fetchFalso = vi.fn<typeof fetch>();
  let rutas: string[];

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchFalso);
    fetchFalso.mockReset();
    fijarCsrf("tok");
    rutas = [];
    fetchFalso.mockImplementation(async (entrada) => {
      const ruta = String(entrada);
      rutas.push(ruta);
      if (ruta === "/v1/composicion/opciones") return json({ dominios: ["civil"], modalidades: ["jornal"] });
      if (ruta === "/v1/composicion/evaluar") return json(VACIA);
      if (ruta.startsWith("/v1/composicion/partidas/")) {
        return json({ existe: false, tablas: { materiales: [], equipos: [], mano_obra: [] }, rendimiento_propuesto: null, hay_historial: false });
      }
      if (ruta.startsWith("/v1/composicion/referencia") || ruta.startsWith("/v1/composicion/similares")) return json([]);
      if (ruta === "/v1/composicion/prever") return json(SIN_VARIANTES);
      if (ruta === "/v1/composicion/guardar") return json(GUARDADO);
      if (ruta === "/v1/carpeta") return json(CON_LISTA);
      if (ruta.startsWith("/v1/buscar/partidas?")) return json(DEL_CATALOGO);
      if (ruta.startsWith("/v1/consulta/partidas_viales?")) return json(VIALES);
      if (ruta === "/v1/consulta/unidades") return json(UNIDADES);
      return json({ detalle: "No encontrado." }, 404);
    });
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    fijarCsrf(null);
    olvidarFormularios();
  });

  function montar(nivelDelTitulo: 1 | 2, codigoInicial = "", alGuardar = vi.fn<(p: PartidaCompuesta) => void>()) {
    const valor: Aplicacion = {
      sesion: SESION,
      proyecto: null,
      caso: null,
      recargarProyectos: vi.fn(),
      alExpirar: vi.fn(),
    };
    render(
      <ContextoAplicacion.Provider value={valor}>
        <MemoryRouter>
          <ComponerPartida codigoInicial={codigoInicial} nivelDelTitulo={nivelDelTitulo} alGuardar={alGuardar} />
        </MemoryRouter>
      </ContextoAplicacion.Provider>,
    );
    return alGuardar;
  }

  const BLOQUES = ["Cabecera de la partida", "Rendimiento", "Insumos", "Desglose en vivo", "Guardar"];

  test("bajo un título de nivel 2 (el panel) sus bloques son h3 y sus tablas h4, sin h1", async () => {
    montar(2);
    await screen.findByText("Precios en Bs", {}, ESPERA);
    expect(screen.queryByRole("heading", { level: 1 })).toBeNull();
    for (const bloque of BLOQUES) expect(screen.getByRole("heading", { name: bloque }), bloque).toHaveProperty("tagName", "H3");
    expect(screen.getByRole("heading", { name: "Materiales" })).toHaveProperty("tagName", "H4");
  });

  test("bajo un h1 (la pantalla) sus bloques son h2 y sus tablas h3", async () => {
    montar(1);
    await screen.findByText("Precios en Bs", {}, ESPERA);
    for (const bloque of BLOQUES) expect(screen.getByRole("heading", { name: bloque }), bloque).toHaveProperty("tagName", "H2");
    expect(screen.getByRole("heading", { name: "Materiales" })).toHaveProperty("tagName", "H3");
  });

  test("llega con el código inicial, lo consulta una vez y no cuenta como cambio sin guardar", async () => {
    montar(2, "Z-99");
    expect(screen.getByLabelText("Código")).toHaveValue("Z-99");
    await waitFor(() => expect(rutas.filter((r) => r === "/v1/composicion/partidas/Z-99")).toHaveLength(1), ESPERA);
    expect(formulariosSucios()).toEqual([]);
  });

  // Pulido F5, Tarea 1: la ayuda dice además cómo se busca (antes solo decía qué es y qué pasa si ya existe).
  test("el campo «Código» explica cómo se busca, qué es y qué pasa si ya existe", () => {
    montar(1);
    expect(screen.getByLabelText("Código")).toHaveAccessibleDescription(AYUDA_DEL_CODIGO);
  });

  test("el «Código» se busca por la descripción en el catálogo y en las partidas viales; elegir del catálogo llena lo vacío", async () => {
    const u = userEvent.setup();
    montar(2);
    const codigo = screen.getByRole("combobox", { name: "Código" });
    await u.type(codigo, "compact");
    const lista = await screen.findByRole("listbox", { name: "Código" }, ESPERA);
    expect(within(lista).getByRole("group", { name: "Partidas del catálogo" })).toBeInTheDocument();
    expect(within(lista).getByRole("group", { name: "Partidas viales" })).toBeInTheDocument();
    expect(rutas.some((r) => r.startsWith("/v1/buscar/partidas?"))).toBe(true);
    expect(rutas.some((r) => r.startsWith("/v1/consulta/partidas_viales?"))).toBe(true);
    await u.click(within(lista).getByRole("option", { name: /FIC-02/ }));
    expect(codigo).toHaveValue("FIC-02");
    expect(screen.getByLabelText("Descripción")).toHaveValue("Relleno compactado ficticio");
    expect(screen.getByLabelText("Unidad")).toHaveValue("m3");
  });

  // D17 (hallazgo fuera de alcance del arbitraje de la tanda, ronda 2): elegir otra partida del catálogo reemplaza lo que puso la
  // elección anterior y respeta lo que la persona tecleó, con el mismo modelo de origen que las tablas de insumos.
  describe("elegir otra partida del catálogo en el Código", () => {
    async function elegirPartida(u: ReturnType<typeof userEvent.setup>, buscado: string, nombre: RegExp) {
      const codigo = screen.getByRole("combobox", { name: "Código" });
      await u.clear(codigo);
      await u.type(codigo, buscado);
      const lista = await screen.findByRole("listbox", { name: "Código" }, ESPERA);
      await u.click(within(lista).getByRole("option", { name: nombre }));
    }

    // RF-168: con la partida elegida de la lista, la descripción y la unidad no se editan; para escribirlas a mano se cambia
    // antes el código (se teclea un carácter), que es lo que las desbloquea.
    async function desbloquear(u: ReturnType<typeof userEvent.setup>) {
      await u.type(screen.getByRole("combobox", { name: "Código" }), "9");
    }

    test("FIC-02 y luego FIC-03: la descripción y la unidad son las de FIC-03", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirPartida(u, "compact", /FIC-02/);
      expect(screen.getByLabelText("Descripción")).toHaveValue("Relleno compactado ficticio");
      expect(screen.getByLabelText("Unidad")).toHaveValue("m3");

      await elegirPartida(u, "piedra", /FIC-03/);
      expect(screen.getByRole("combobox", { name: "Código" })).toHaveValue("FIC-03");
      expect(screen.getByLabelText("Descripción")).toHaveValue("Piedra picada ficticia");
      expect(screen.getByLabelText("Unidad")).toHaveValue("kg");
    });

    const aviso = () => document.getElementById("componer-cabecera-aviso") as HTMLElement;

    test("FIC-02, la descripción tecleada a mano y luego FIC-03: se cambia por la del catálogo y se avisa", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirPartida(u, "compact", /FIC-02/);
      expect(aviso().textContent).toBe(AVISO_BLOQUEADAS);
      const descripcion = screen.getByLabelText("Descripción");
      await desbloquear(u);
      await u.clear(descripcion);
      await u.type(descripcion, "Relleno de la esquina norte");

      await elegirPartida(u, "piedra", /FIC-03/);
      expect(descripcion).toHaveValue("Piedra picada ficticia");
      expect(screen.getByLabelText("Unidad")).toHaveValue("kg");
      expect(aviso().textContent).toBe(`Se cambió la descripción «Relleno de la esquina norte» por la del catálogo, «Piedra picada ficticia». ${AVISO_BLOQUEADAS}`);
      expect(aviso()).toHaveAttribute("role", "status");
    });

    test("FIC-02, la unidad tecleada a mano y luego FIC-03: se cambia por la del catálogo y se avisa", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirPartida(u, "compact", /FIC-02/);
      const unidad = screen.getByLabelText("Unidad");
      await desbloquear(u);
      await u.clear(unidad);
      await u.type(unidad, "ml");

      await elegirPartida(u, "piedra", /FIC-03/);
      expect(screen.getByLabelText("Descripción")).toHaveValue("Piedra picada ficticia");
      expect(unidad).toHaveValue("kg");
      expect(aviso().textContent).toBe(`Se cambió la unidad «ml» por la del catálogo, «kg». ${AVISO_BLOQUEADAS}`);
    });

    test("descripción y unidad tecleadas a mano: se cambian las dos y el aviso dice ambas, unidas por un espacio", async () => {
      const u = userEvent.setup();
      montar(2);
      await u.type(screen.getByLabelText("Descripción"), "Mi relleno");
      await u.type(screen.getByLabelText("Unidad"), "ml");
      await elegirPartida(u, "compact", /FIC-02/);
      expect(screen.getByLabelText("Descripción")).toHaveValue("Relleno compactado ficticio");
      expect(screen.getByLabelText("Unidad")).toHaveValue("m3");
      expect(aviso().textContent).toBe(
        `Se cambió la descripción «Mi relleno» por la del catálogo, «Relleno compactado ficticio». Se cambió la unidad «ml» por la del catálogo, «m3». ${AVISO_BLOQUEADAS}`,
      );
    });

    test("lo tecleado que ya coincide con el catálogo no se avisa", async () => {
      const u = userEvent.setup();
      montar(2);
      await u.type(screen.getByLabelText("Descripción"), "Relleno compactado ficticio");
      await u.type(screen.getByLabelText("Unidad"), "m3");
      await elegirPartida(u, "compact", /FIC-02/);
      expect(screen.getByLabelText("Descripción")).toHaveValue("Relleno compactado ficticio");
      expect(aviso().textContent).toBe(AVISO_BLOQUEADAS);
    });

    // C: cambiar el código por otro que no se eligió de la lista deja la cabecera de la partida anterior con las tablas de la nueva.
    test("FIC-02 y luego otro código tecleado: se vacían la descripción y la unidad que puso el catálogo", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirPartida(u, "compact", /FIC-02/);
      await u.type(screen.getByRole("combobox", { name: "Código" }), "9");
      expect(screen.getByRole("combobox", { name: "Código" })).toHaveValue("FIC-029");
      expect(screen.getByLabelText("Descripción")).toHaveValue("");
      expect(screen.getByLabelText("Unidad")).toHaveValue("");
    });

    // FIC-03 está en los resultados del catálogo: «Usar «FIC-03» como código» la elige (MENOR 2 del revisor, 2026-12-09), así que
    // la cabecera es la de FIC-03 y, en todo caso, no la de FIC-02.
    test("FIC-02 y luego «Usar FIC-03 como código»: la cabecera es la de FIC-03, no la de FIC-02", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirPartida(u, "compact", /FIC-02/);
      const codigo = screen.getByRole("combobox", { name: "Código" });
      await u.clear(codigo);
      await u.type(codigo, "FIC-03");
      const lista = await screen.findByRole("listbox", { name: "Código" }, ESPERA);
      await u.click(within(lista).getByRole("option", { name: "Usar «FIC-03» como código" }));
      expect(codigo).toHaveValue("FIC-03");
      expect(screen.getByLabelText("Descripción")).toHaveValue("Piedra picada ficticia");
      expect(screen.getByLabelText("Unidad")).toHaveValue("kg");
    });

    test("lo que la persona tecleó en la descripción se queda al cambiar el código", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirPartida(u, "compact", /FIC-02/);
      const descripcion = screen.getByLabelText("Descripción");
      await desbloquear(u);
      await u.clear(descripcion);
      await u.type(descripcion, "Relleno de la esquina norte");
      await u.type(screen.getByRole("combobox", { name: "Código" }), "9");
      expect(descripcion).toHaveValue("Relleno de la esquina norte");
      expect(screen.getByLabelText("Unidad")).toHaveValue("");
    });

    test("teclear y volver al código elegido devuelve la descripción y la unidad del catálogo", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirPartida(u, "compact", /FIC-02/);
      const codigo = screen.getByRole("combobox", { name: "Código" });
      await u.type(codigo, "9");
      await u.type(codigo, "{Backspace}");
      expect(codigo).toHaveValue("FIC-02");
      expect(screen.getByLabelText("Descripción")).toHaveValue("Relleno compactado ficticio");
      expect(screen.getByLabelText("Unidad")).toHaveValue("m3");
    });

    // N5 (ronda 4): lo que puso el catálogo antes se reemplaza sin aviso también por el camino del teclado (Flecha abajo y Enter
    // en la lista, sin teclear en «Código»): el aviso queda vacío y la cabecera es la de la segunda partida.
    test("N5: FIC-02 y luego FIC-03 con Flecha abajo y Enter, sin teclear: se reemplaza sin aviso de cambio", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirPartida(u, "compact", /FIC-02/);
      expect(screen.getByLabelText("Descripción")).toHaveValue("Relleno compactado ficticio");
      const codigo = screen.getByRole("combobox", { name: "Código" });
      await u.click(codigo);
      await u.keyboard("{ArrowDown}"); // abre la lista
      const segunda = await screen.findByRole("option", { name: /FIC-03/ }, ESPERA);
      // Con las flechas hasta dejar activa FIC-03 (cuántas hacen falta depende de si la lista ya traía resultados al abrirse).
      for (let i = 0; i < 4 && segunda.getAttribute("aria-selected") !== "true"; i++) await u.keyboard("{ArrowDown}");
      expect(segunda).toHaveAttribute("aria-selected", "true");
      await u.keyboard("{Enter}");
      await waitFor(() => expect(codigo).toHaveValue("FIC-03"), ESPERA);
      expect(screen.getByLabelText("Descripción")).toHaveValue("Piedra picada ficticia");
      expect(screen.getByLabelText("Unidad")).toHaveValue("kg");
      expect(aviso().textContent).toBe(AVISO_BLOQUEADAS);
    });

    // D: el aviso hablaba de una elección anterior y se quedaba al teclear en «Código».
    test("teclear en «Código» limpia el aviso; elegir otra partida de la lista deja el suyo", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirPartida(u, "compact", /FIC-02/);
      const descripcion = screen.getByLabelText("Descripción");
      await desbloquear(u);
      await u.clear(descripcion);
      await u.type(descripcion, "Relleno de la esquina norte");
      await elegirPartida(u, "piedra", /FIC-03/);
      expect(aviso().textContent).toBe(`Se cambió la descripción «Relleno de la esquina norte» por la del catálogo, «Piedra picada ficticia». ${AVISO_BLOQUEADAS}`);

      await u.type(screen.getByRole("combobox", { name: "Código" }), "9");
      expect(aviso().textContent).toBe("");

      await u.clear(descripcion);
      await u.type(descripcion, "Otra vez a mano");
      await elegirPartida(u, "compact", /FIC-02/);
      expect(aviso().textContent).toBe(`Se cambió la descripción «Otra vez a mano» por la del catálogo, «Relleno compactado ficticio». ${AVISO_BLOQUEADAS}`);
    });
  });

  // N6 (ronda 4, anterior a la tanda): al pasar a otra partida del catálogo sin composición, las tablas y el rendimiento que todavía
  // son los de la precarga anterior se vacían; si la persona los había editado, se conservan y se avisa.
  describe("pasar de una partida con composición a otra sin composición", () => {
    const AVISO_SIN_COMPOSICION = "La partida «FIC-04» no tiene composición en el catálogo; se conservan las líneas que escribió.";

    beforeEach(() => {
      const delServidor = fetchFalso.getMockImplementation()!;
      fetchFalso.mockImplementation(async (entrada, init) => {
        const ruta = String(entrada);
        if (ruta === "/v1/composicion/partidas/FIC-02") {
          rutas.push(ruta);
          return json({
            existe: true,
            tablas: {
              materiales: [{ descripcion: "Arena ficticia", unidad: "m3", cantidad: "2", precio: "10" }],
              equipos: [],
              mano_obra: [],
            },
            rendimiento_propuesto: "5",
            hay_historial: true,
          });
        }
        if (ruta === "/v1/composicion/partidas/FIC-04") {
          rutas.push(ruta);
          return json({ existe: true, tablas: { materiales: [], equipos: [], mano_obra: [] }, rendimiento_propuesto: null, hay_historial: false });
        }
        return delServidor(entrada, init);
      });
    });

    async function elegir(u: ReturnType<typeof userEvent.setup>, buscado: string, nombre: RegExp) {
      const codigo = screen.getByRole("combobox", { name: "Código" });
      await u.clear(codigo);
      await u.type(codigo, buscado);
      const lista = await screen.findByRole("listbox", { name: "Código" }, ESPERA);
      await u.click(within(lista).getByRole("option", { name: nombre }));
    }
    const aviso = () => document.getElementById("componer-cabecera-aviso") as HTMLElement;

    test("sin editar nada: las tablas y el rendimiento de FIC-02 se vacían", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegir(u, "compact", /FIC-02/);
      const materiales = screen.getByRole("region", { name: "Materiales" });
      expect(await within(materiales).findByRole("combobox", { name: "Descripción, fila 1" }, ESPERA)).toHaveValue("Arena ficticia");
      expect(screen.getByLabelText("Rendimiento: unidades por día")).toHaveValue("5");

      await elegir(u, "tuber", /FIC-04/);
      await waitFor(() => expect(rutas).toContain("/v1/composicion/partidas/FIC-04"), ESPERA);
      await waitFor(() => expect(within(materiales).queryByRole("combobox", { name: "Descripción, fila 1" })).toBeNull(), ESPERA);
      expect(screen.getByLabelText("Rendimiento: unidades por día")).toHaveValue("");
      expect(aviso().textContent).toBe(AVISO_BLOQUEADAS);
    });

    test("con una línea editada: se conserva y se avisa en la región viva de la cabecera", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegir(u, "compact", /FIC-02/);
      const materiales = screen.getByRole("region", { name: "Materiales" });
      await within(materiales).findByRole("combobox", { name: "Descripción, fila 1" }, ESPERA);
      const precio = within(materiales).getByRole("textbox", { name: "Precio, fila 1" });
      await u.clear(precio);
      await u.type(precio, "12");

      await elegir(u, "tuber", /FIC-04/);
      await waitFor(() => expect(aviso().textContent).toBe(`${AVISO_BLOQUEADAS} ${AVISO_SIN_COMPOSICION}`), ESPERA);
      expect(within(materiales).getByRole("combobox", { name: "Descripción, fila 1" })).toHaveValue("Arena ficticia");
      expect(within(materiales).getByRole("textbox", { name: "Precio, fila 1" })).toHaveValue("12");
    });
  });

  test("elegir una partida vial deja su código y no pisa la descripción escrita; la unidad vacía se llena (E2E-3)", async () => {
    const u = userEvent.setup();
    montar(2);
    await u.type(screen.getByLabelText("Descripción"), "Base ficticia");
    const codigo = screen.getByRole("combobox", { name: "Código" });
    await u.type(codigo, "granular");
    await u.click(await screen.findByRole("option", { name: /C-000\.000\.002/ }, ESPERA));
    expect(codigo).toHaveValue("C-000.000.002");
    expect(screen.getByLabelText("Descripción")).toHaveValue("Base ficticia");
    expect(screen.getByLabelText("Unidad")).toHaveValue("m3");
  });

  test("E2E-3: elegir una partida vial con la descripción y la unidad vacías las llena con las de Sílice", async () => {
    const u = userEvent.setup();
    montar(2);
    const codigo = screen.getByRole("combobox", { name: "Código" });
    await u.type(codigo, "granular");
    await u.click(await screen.findByRole("option", { name: /C-000\.000\.002/ }, ESPERA));
    expect(codigo).toHaveValue("C-000.000.002");
    expect(screen.getByLabelText("Descripción")).toHaveValue("Base granular compactada");
    expect(screen.getByLabelText("Unidad")).toHaveValue("m3");
  });

  // RF-168 (ERS): «Al elegir una partida existente en Componer, su cabecera se rellena y no se edita; un código escrito sin elegir
  // ni confirmar no se guarda». D-3 del diseño P-18, cerrada por Eugenio el 2026-12-09: la cabecera de una partida elegida queda
  // bloqueada en pantalla (antes solo el servidor la rechazaba con 422) y un código tecleado se guarda solo si se elige de la
  // lista o se confirma como partida nueva con «Usar «X» como código».
  describe("RF-168: la cabecera de una partida elegida y el código sin confirmar", () => {
    const BLOQUEADA_DESCRIPCION = "Esta partida ya existe: su descripción no se cambia desde aquí. Si quiere otra, cambie el código.";
    const BLOQUEADA_UNIDAD = "Esta partida ya existe: su unidad no se cambia desde aquí. Si quiere otra, cambie el código.";
    const SIN_CONFIRMAR_Z100 =
      "Para guardar, elija en «Código» una partida de la lista o use «Usar «Z-100» como código» para crearla como partida nueva.";

    const guardar = () => screen.getByRole("button", { name: "Guardar composición" });
    const codigo = () => screen.getByRole("combobox", { name: "Código" });
    // Lo que viajó a `POST /v1/composicion/guardar`.
    const guardados = () =>
      fetchFalso.mock.calls
        .filter(([ruta]) => String(ruta) === "/v1/composicion/guardar")
        .map(([, init]) => JSON.parse(String(init?.body)) as Record<string, unknown>);

    async function elegirDeLaLista(u: ReturnType<typeof userEvent.setup>, buscado: string, nombre: RegExp) {
      await u.type(codigo(), buscado);
      const lista = await screen.findByRole("listbox", { name: "Código" }, ESPERA);
      await u.click(within(lista).getByRole("option", { name: nombre }));
    }

    test("con una partida elegida de la lista, la descripción y la unidad no se pueden editar y dicen por qué", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirDeLaLista(u, "compact", /FIC-02/);
      const descripcion = screen.getByLabelText("Descripción");
      const unidad = screen.getByLabelText("Unidad");
      expect(descripcion).toHaveAttribute("readonly");
      expect(unidad).toHaveAttribute("readonly");
      expect(descripcion).toHaveAccessibleDescription(BLOQUEADA_DESCRIPCION);
      expect(unidad).toHaveAccessibleDescription(BLOQUEADA_UNIDAD);
      // Solo lectura, no deshabilitados: se alcanzan con el teclado y un lector los anuncia con su valor.
      expect(descripcion).toBeEnabled();
      expect(unidad).toBeEnabled();
      await u.click(descripcion);
      expect(descripcion).toHaveFocus();
      await u.keyboard("zzz");
      expect(descripcion).toHaveValue("Relleno compactado ficticio");
      await u.tab();
      expect(unidad).toHaveFocus();
      await u.keyboard("zzz");
      expect(unidad).toHaveValue("m3");
    });

    test("al cambiar el código de la partida elegida, la descripción y la unidad vuelven a poder editarse", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirDeLaLista(u, "compact", /FIC-02/);
      expect(screen.getByLabelText("Descripción")).toHaveAttribute("readonly");
      await u.type(codigo(), "9");
      const descripcion = screen.getByLabelText("Descripción");
      const unidad = screen.getByLabelText("Unidad");
      expect(descripcion).not.toHaveAttribute("readonly");
      expect(unidad).not.toHaveAttribute("readonly");
      expect(descripcion).not.toHaveAccessibleDescription(BLOQUEADA_DESCRIPCION);
      await u.type(descripcion, "Mi relleno");
      await u.type(unidad, "ml");
      expect(descripcion).toHaveValue("Mi relleno");
      expect(unidad).toHaveValue("ml");
    });

    test("un código tecleado sin elegir ni confirmar deja Guardar deshabilitado y dice por qué", async () => {
      const u = userEvent.setup();
      montar(2);
      await u.type(codigo(), "Z-100");
      await screen.findByRole("option", { name: "Usar «Z-100» como código" }, ESPERA);
      await u.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
      expect(guardar()).toBeDisabled();
      expect(screen.getByText(SIN_CONFIRMAR_Z100)).toBeVisible();
      expect(guardados()).toEqual([]);
    });

    test("«Usar «Z-100» como código» habilita Guardar, quita el motivo y el guardado lleva ese código", async () => {
      const u = userEvent.setup();
      montar(2);
      await u.type(codigo(), "Z-100");
      await u.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
      expect(guardar()).toBeDisabled();
      expect(screen.getByText(SIN_CONFIRMAR_Z100)).toBeInTheDocument();
      await u.click(codigo());
      await u.keyboard("{ArrowDown}");
      await u.click(await screen.findByRole("option", { name: "Usar «Z-100» como código" }, ESPERA));
      expect(guardar()).toBeEnabled();
      expect(screen.queryByText(SIN_CONFIRMAR_Z100)).toBeNull();
      await u.click(guardar());
      await waitFor(() => expect(guardados()).toHaveLength(1), ESPERA);
      expect(guardados()[0]).toMatchObject({ codigo: "Z-100", condiciones: "Condiciones ficticias" });
    });

    test("una partida elegida de la lista se guarda sin confirmar nada más, con su descripción y su unidad", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirDeLaLista(u, "compact", /FIC-02/);
      await u.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
      expect(guardar()).toBeEnabled();
      expect(screen.queryByText(/Para guardar, elija en «Código»/)).toBeNull();
      await u.click(guardar());
      await waitFor(() => expect(guardados()).toHaveLength(1), ESPERA);
      expect(guardados()[0]).toMatchObject({ codigo: "FIC-02", descripcion: "Relleno compactado ficticio", unidad: "m3" });
    });

    test("una partida vial elegida de la lista se guarda sin confirmar y su cabecera se puede editar", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirDeLaLista(u, "granular", /C-000\.000\.002/);
      await u.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
      expect(screen.getByLabelText("Descripción")).not.toHaveAttribute("readonly");
      expect(guardar()).toBeEnabled();
      await u.click(guardar());
      await waitFor(() => expect(guardados()).toHaveLength(1), ESPERA);
      expect(guardados()[0]).toMatchObject({ codigo: "C-000.000.002" });
    });

    test("cambiar el código de una partida elegida pierde la elección: Guardar espera a que se elija o se confirme", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirDeLaLista(u, "compact", /FIC-02/);
      await u.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
      expect(guardar()).toBeEnabled();
      await u.type(codigo(), "9");
      expect(codigo()).toHaveValue("FIC-029");
      expect(guardar()).toBeDisabled();
      expect(
        screen.getByText("Para guardar, elija en «Código» una partida de la lista o use «Usar «FIC-029» como código» para crearla como partida nueva."),
      ).toBeInTheDocument();
    });

    // MAYOR 1 del revisor (2026-12-09): al volver al código elegido el bloqueo se reactiva, y lo que se lee debe ser lo del
    // catálogo, no lo que se escribió mientras el código era otro (el servidor rechazaría esa cabecera con 422).
    test("al volver al código de la partida elegida, la descripción y la unidad son otra vez las del catálogo aunque se hubiera escrito otra", async () => {
      const u = userEvent.setup();
      montar(2);
      await elegirDeLaLista(u, "compact", /FIC-02/);
      await u.type(codigo(), "9");
      await u.type(screen.getByLabelText("Descripción"), "Mi relleno");
      await u.type(screen.getByLabelText("Unidad"), "ml");
      expect(screen.getByLabelText("Descripción")).toHaveValue("Mi relleno");
      await u.type(codigo(), "{Backspace}");
      expect(codigo()).toHaveValue("FIC-02");
      expect(screen.getByLabelText("Descripción")).toHaveValue("Relleno compactado ficticio");
      expect(screen.getByLabelText("Unidad")).toHaveValue("m3");
      expect(screen.getByLabelText("Descripción")).toHaveAttribute("readonly");
      await u.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
      await u.click(guardar());
      await waitFor(() => expect(guardados()).toHaveLength(1), ESPERA);
      expect(guardados()[0]).toMatchObject({ codigo: "FIC-02", descripcion: "Relleno compactado ficticio", unidad: "m3" });
    });

    // MENOR 2 del revisor: un código que ya está en los resultados del catálogo no se crea como «nuevo».
    test("teclear el código de una partida del catálogo y pulsar «Usar «FIC-03» como código» la elige: cabecera del catálogo y bloqueada", async () => {
      const u = userEvent.setup();
      montar(2);
      await u.type(codigo(), "FIC-03");
      await u.click(await screen.findByRole("option", { name: "Usar «FIC-03» como código" }, ESPERA));
      expect(screen.getByLabelText("Descripción")).toHaveValue("Piedra picada ficticia");
      expect(screen.getByLabelText("Unidad")).toHaveValue("kg");
      expect(screen.getByLabelText("Descripción")).toHaveAttribute("readonly");
      expect(screen.getByLabelText("Unidad")).toHaveAttribute("readonly");
      await u.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
      await u.click(guardar());
      await waitFor(() => expect(guardados()).toHaveLength(1), ESPERA);
      expect(guardados()[0]).toMatchObject({ codigo: "FIC-03", descripcion: "Piedra picada ficticia", unidad: "kg" });
    });

    test("un código propio que no está en el catálogo, con «Usar «Z-100» como código», sigue siendo una partida nueva y editable", async () => {
      const u = userEvent.setup();
      montar(2);
      await u.type(codigo(), "Z-100");
      await u.click(await screen.findByRole("option", { name: "Usar «Z-100» como código" }, ESPERA));
      expect(screen.getByLabelText("Descripción")).not.toHaveAttribute("readonly");
      expect(screen.getByLabelText("Descripción")).toHaveValue("");
    });

    // MENOR 3 del revisor: quien no ve la pantalla se entera de que los campos quedaron bloqueados por la región viva que ya
    // existe en la cabecera (`componer-cabecera-aviso`).
    test("al elegir una partida existente, la región viva de la cabecera dice que la descripción y la unidad quedaron bloqueadas", async () => {
      const u = userEvent.setup();
      montar(2);
      expect(document.getElementById("componer-cabecera-aviso")!.textContent).toBe("");
      await elegirDeLaLista(u, "compact", /FIC-02/);
      const aviso = document.getElementById("componer-cabecera-aviso")!;
      expect(aviso).toHaveAttribute("role", "status");
      expect(aviso.textContent).toBe("La descripción y la unidad quedaron bloqueadas: la partida ya existe.");
    });

    test("el código con que llega la pantalla ya fue decidido en el paso anterior: no pide confirmarlo", async () => {
      const u = userEvent.setup();
      montar(2, "Z-99");
      await u.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
      expect(screen.getByLabelText("Descripción")).not.toHaveAttribute("readonly");
      expect(guardar()).toBeEnabled();
      expect(screen.queryByText(/Para guardar, elija en «Código»/)).toBeNull();
    });
  });

  test("un código mal formado se dice al salir del campo, no se ofrece tal cual y no deja guardar; uno bien formado sí", async () => {
    const u = userEvent.setup();
    montar(2);
    await u.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
    const codigo = screen.getByRole("combobox", { name: "Código" });
    await u.type(codigo, "excavación de zanja");
    await screen.findByRole("listbox", { name: "Código" }, ESPERA);
    expect(screen.queryByRole("option", { name: /como código/ })).toBeNull();
    // Mientras se escribe es una búsqueda: el error sale al dejar el campo.
    expect(screen.queryByText(CODIGO_MAL_FORMADO)).toBeNull();
    await u.click(screen.getByLabelText("Unidad"));
    expect(await screen.findByText(CODIGO_MAL_FORMADO)).toBeInTheDocument();
    expect(codigo).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("button", { name: "Guardar composición" })).toBeDisabled();

    await u.clear(codigo);
    await u.type(codigo, "Z-100");
    await u.click(await screen.findByRole("option", { name: "Usar «Z-100» como código" }, ESPERA));
    expect(codigo).toHaveValue("Z-100");
    expect(screen.queryByText(CODIGO_MAL_FORMADO)).toBeNull();
    expect(screen.getByRole("button", { name: "Guardar composición" })).toBeEnabled();
  });

  test("llega con la descripción inicial (componer desde «Agregar partida») y el código vacío, sin contar como cambio", async () => {
    const valor: Aplicacion = { sesion: SESION, proyecto: null, caso: null, recargarProyectos: vi.fn(), alExpirar: vi.fn() };
    render(
      <ContextoAplicacion.Provider value={valor}>
        <MemoryRouter>
          <ComponerPartida codigoInicial="" descripcionInicial="excavación de zanja" nivelDelTitulo={2} alGuardar={vi.fn()} />
        </MemoryRouter>
      </ContextoAplicacion.Provider>,
    );
    expect(screen.getByLabelText("Descripción")).toHaveValue("excavación de zanja");
    expect(screen.getByLabelText("Código")).toHaveValue("");
    expect(formulariosSucios()).toEqual([]);
  });

  test("al guardar avisa con el código, la descripción y la unidad guardados, y no ofrece volver a la Hoja", async () => {
    const u = userEvent.setup();
    const alGuardar = montar(2, "Z-99");
    await u.type(screen.getByLabelText("Descripción"), "Zanja ficticia");
    await u.type(screen.getByLabelText("Unidad"), "m3");
    await u.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
    await u.click(screen.getByRole("button", { name: "Guardar composición" }));
    await waitFor(() => expect(alGuardar).toHaveBeenCalledTimes(1), ESPERA);
    expect(alGuardar).toHaveBeenCalledWith({ codigo: "Z-99", descripcion: "Zanja ficticia", unidad: "m3" });
    expect(screen.queryByRole("button", { name: "Volver a la Hoja" })).toBeNull();
  });

  test("AC4: la «Unidad» de la cabecera sugiere las del catálogo y admite una propia", async () => {
    const u = userEvent.setup();
    montar(2);
    const unidad = screen.getByRole("combobox", { name: "Unidad" });
    await u.type(unidad, "m");
    await u.click(await screen.findByRole("option", { name: /^m3/ }, ESPERA));
    expect(unidad).toHaveValue("m3");
    await u.clear(unidad);
    await u.type(unidad, "pza");
    await u.click(await screen.findByRole("option", { name: "Usar «pza» tal cual" }, ESPERA));
    expect(unidad).toHaveValue("pza");
    expect(rutas.filter((r) => r === "/v1/consulta/unidades")).toHaveLength(1);
  });

  // AC1b: el autocompletado de los insumos pide el precio de la lista para armar a la «Fecha» de la composición y solo lo
  // copia si llega en la moneda de la carpeta (`GET /v1/carpeta`, aquí Bs).
  test("los insumos se buscan con la fecha de la composición; un precio que llega en otra moneda no se copia", async () => {
    const delServidor = fetchFalso.getMockImplementation()!;
    fetchFalso.mockImplementation(async (entrada, init) => {
      const ruta = String(entrada);
      if (ruta.startsWith("/v1/consulta/insumos?")) {
        rutas.push(ruta);
        const enDolares = {
          valor: "MAT-1",
          etiqueta: "Cemento gris ficticio (MAT-1, saco)",
          fuente: "Catálogo de la carpeta de trabajo: material",
          descripcion: "Cemento gris ficticio",
          unidad: "saco",
          precio: "0.45",
          moneda: "USD",
          fecha_precio: "2026-07-01",
        };
        return json({ tabla: "insumos", hay_mas: false, resultados: [enDolares] });
      }
      return delServidor(entrada, init);
    });
    const u = userEvent.setup();
    montar(2);
    await waitFor(() => expect(rutas).toContain("/v1/carpeta"), ESPERA);
    expect(screen.getByLabelText("Tipo de obra (dominio)")).toBeInTheDocument();
    expect(screen.getByText("Filtra partidas similares y referencias")).toBeInTheDocument();
    expect(screen.getByLabelText("Fecha de precios")).toBeInTheDocument();
    expect(screen.getByText("Define la lista de precios vigente para los insumos")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Fecha de precios"), { target: { value: "2026-08-15" } });
    const materiales = screen.getByRole("region", { name: "Materiales" });
    await u.click(within(materiales).getByRole("button", { name: "Agregar fila a Materiales" }));
    await u.type(within(materiales).getByRole("combobox", { name: "Descripción, fila 1" }), "cemento");
    await u.click(await screen.findByRole("option", { name: /Cemento gris ficticio/ }, ESPERA));
    await waitFor(() => expect(within(materiales).getByRole("combobox", { name: "Unidad, fila 1" })).toHaveValue("saco"));
    const pedida = rutas.filter((r) => r.startsWith("/v1/consulta/insumos?")).at(-1)!;
    expect(new URLSearchParams(pedida.split("?")[1]).get("para_armar_al")).toBe("2026-08-15");
    expect(within(materiales).getByRole("textbox", { name: "Precio, fila 1" })).toHaveValue("");
    expect(within(materiales).getByRole("textbox", { name: "Precio, fila 1" })).toHaveAccessibleDescription(
      "El catálogo lo tiene en USD; escriba el precio en Bs.",
    );
  });
});
