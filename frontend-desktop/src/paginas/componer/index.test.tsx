import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { ContextoDeLaObra } from "../../marco/obraAbierta";
import { ContextoDeLaEdicionDelBorrador, ContextoDelBorradorAbierto } from "../../comun/borradorAbierto";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { SesionRespuesta } from "../../api/tipos";
import { ContextoAplicacion } from "../../shell/contexto";
import type { Aplicacion } from "../../shell/contexto";
import { AYUDA_CIFRAS } from "../../indicadores/cifraEscrita";
import type { Evaluacion } from "./cliente";
import PaginaComponer from "./index";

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

const VACIA: Evaluacion = {
  estado: "vacio",
  aviso: "Comience por la cabecera (código y descripción) y declare al menos un insumo.",
  desglose: null,
  advertencias: [],
  requiere_justificacion: false,
  contraste: null,
};

function valida(pu: string, parcial: Partial<Evaluacion> = {}): Evaluacion {
  return {
    estado: "valido",
    aviso: null,
    desglose: {
      materiales: "20.00",
      equipos: "1.50",
      mano_obra: "3.25",
      costo_directo: "24.75",
      con_administracion: "26.10",
      precio_unitario: pu,
    },
    advertencias: [],
    requiere_justificacion: false,
    contraste: null,
    ...parcial,
  };
}

const TABLAS_FICTICIAS = {
  // La precarga llega como se escribe en los campos: coma decimal (aplicacion.cifras.texto_de_cifra).
  materiales: [{ descripcion: "Arena ficticia", unidad: "m3", cantidad: "0,5", precio: "1.040,00" }],
  equipos: [],
  mano_obra: [{ descripcion: "Peón ficticio", cantidad: "2", sueldo: "15,00", modalidad: "JORNAL" }],
};

// `GET /v1/carpeta` (api/rutas/carpeta.py, Tarea 2 del plan de montar): la moneda de trabajo y la lista para armar.
function estadoDeCarpeta(lista: string | null) {
  return {
    moneda: "Bs",
    declarada: true,
    lista: lista === null ? null : { nombre: lista, moneda: "Bs", fecha: "2026-10-25", origen: "prueba" },
    aviso:
      lista === null
        ? "Esta carpeta de trabajo no tiene lista de precios para armar. Créela a partir de MaPreX o convirtiendo la que tiene."
        : null,
  };
}

interface Llamada {
  ruta: string;
  metodo: string;
  cuerpo: Record<string, unknown> | null;
}

describe("Componer una partida", () => {
  const fetchFalso = vi.fn<typeof fetch>();
  let llamadas: Llamada[];
  let evaluacion: (cuerpo: Record<string, unknown>) => Promise<Response> | Response;
  let partida: () => Response;
  let guardado: () => Response;
  let carpeta: () => Response;
  let vistaPresupuesto: () => Response;
  let parametrosDeOmision: () => Response;
  let similaresDeLaApi: () => Response;

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchFalso);
    fetchFalso.mockReset();
    llamadas = [];
    evaluacion = () => json(VACIA);
    partida = () => json({ existe: false, tablas: { materiales: [], equipos: [], mano_obra: [] }, rendimiento_propuesto: null, hay_historial: false });
    carpeta = () => json(estadoDeCarpeta("Lista ficticia 2026-01"));
    vistaPresupuesto = () => json({ filas: [{ partida: "FIC-7" }] });
    parametrosDeOmision = () => json({ detalle: "No encontrado." }, 404);
    similaresDeLaApi = () =>
      json([{ codigo: "FIC-009", descripcion: "Muro ficticio", puntaje: 0.91, rendimiento: "8.00", unidad: "m2", tablas: null, aviso: null }]);
    guardado = () => json({ precio_unitario: "29.70", mensaje: "Composición guardada para la partida FIC-1: precio unitario 29.70.", justificada: false, avisos: [] });
    fetchFalso.mockImplementation(async (entrada, init) => {
      const ruta = String(entrada);
      const metodo = init?.method ?? "GET";
      const cuerpo = init?.body ? (JSON.parse(String(init.body)) as Record<string, unknown>) : null;
      llamadas.push({ ruta, metodo, cuerpo });
      if (ruta.startsWith("/v1/buscar/partidas?")) return json({ rotulo: "Partidas del catálogo", resultados: [], hay_mas: false });
      if (ruta.startsWith("/v1/consulta/partidas_viales?")) return json({ tabla: "partidas_viales", resultados: [], hay_mas: false });
      if (ruta === "/v1/composicion/opciones") return json({ dominios: ["civil", "telecom"], modalidades: ["JORNAL", "DESTAJO"] });
      if (ruta === "/v1/composicion/evaluar") return evaluacion(cuerpo ?? {});
      if (ruta.startsWith("/v1/composicion/partidas/")) return partida();
      if (ruta.startsWith("/v1/composicion/referencia")) {
        return json([{ etiqueta: "Cemento ficticio", ref_maprex: "REF-FICT-001", fila: { descripcion: "Cemento ficticio", unidad: "saco", cantidad: "", precio: "9.90" } }]);
      }
      if (ruta.startsWith("/v1/composicion/similares")) {
        return similaresDeLaApi();
      }
      // Guardar pregunta antes a `prever` (Tarea 3 del plan de montar); sin variantes, guarda de una vez.
      if (ruta === "/v1/composicion/prever") {
        return json({ lista: { nombre: "Lista ficticia 2026-01", moneda: "Bs", fecha: "2026-10-25" }, lista_nueva: false, variantes: [] });
      }
      if (ruta === "/v1/composicion/guardar") return guardado();
      if (ruta === "/v1/carpeta") return carpeta();
      if (ruta === "/v1/composicion/parametros") return parametrosDeOmision();
      if (ruta === "/v1/hoja/borradores/B-1/vistas/presupuesto") return vistaPresupuesto();
      return json({ detalle: "No encontrado." }, 404);
    });
  });
  afterEach(() => vi.unstubAllGlobals());

  function de(ruta: string): Llamada[] {
    return llamadas.filter((l) => l.ruta === ruta || l.ruta.startsWith(ruta));
  }

  function montar(aplicacion: Partial<Aplicacion> = {}) {
    const valor: Aplicacion = {
      sesion: SESION,
      proyecto: null,
      caso: null,
      recargarProyectos: vi.fn(),
      alExpirar: vi.fn(),
      ...aplicacion,
    };
    render(
      <ContextoAplicacion.Provider value={valor}>
        <MemoryRouter>
          <PaginaComponer />
        </MemoryRouter>
      </ContextoAplicacion.Provider>,
    );
    return valor;
  }

  const ESPERA = { timeout: 3000 };

  // RF-168: un código escrito a mano solo se guarda si se confirma como partida nueva («Usar «X» como código»); tecleado
  // y sin confirmar, Guardar espera. Los códigos que estas pruebas guardan son los de una partida nueva.
  async function ponerCodigo(usuario: ReturnType<typeof userEvent.setup>, codigo: string) {
    await usuario.type(screen.getByLabelText("Código"), codigo);
    await usuario.click(await screen.findByRole("option", { name: `Usar «${codigo}» como código` }, ESPERA));
  }

  test("trae las etiquetas de la página clásica y el aviso de formulario vacío", async () => {
    montar();
    expect(screen.getByRole("heading", { name: "Componer una partida" })).toBeInTheDocument();
    expect(screen.getByLabelText("Rendimiento: unidades por día")).toBeInTheDocument();
    expect(screen.getByLabelText("Condiciones del rendimiento")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Consumo por unidad" })).toBeInTheDocument();
    expect(await screen.findByText(/Comience por la cabecera/, {}, ESPERA)).toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText("Tipo de obra (dominio)")).toHaveValue("civil"));
    expect(
      within(screen.getByLabelText("Tipo de obra (dominio)"))
        .getAllByRole("option")
        .map((o) => [o.textContent, (o as HTMLOptionElement).value]),
    ).toEqual([
      ["Civil", "civil"],
      ["Telecomunicaciones", "telecom"],
    ]);
  });

  test("con lista para armar no hay aviso de lista", async () => {
    montar();
    await waitFor(() => expect(de("/v1/carpeta")).toHaveLength(1), ESPERA);
    await screen.findByText(/Comience por la cabecera/, {}, ESPERA);
    expect(screen.queryByText(/no tiene lista de precios/)).not.toBeInTheDocument();
  });

  test("sin aviso de lista cuando la API no da la carpeta", async () => {
    carpeta = () => json({ detalle: "El proceso no usa un archivo SQLite." }, 503);
    montar();
    await waitFor(() => expect(de("/v1/carpeta")).toHaveLength(1), ESPERA);
    await screen.findByText(/Comience por la cabecera/, {}, ESPERA);
    expect(screen.queryByText(/no tiene lista de precios/)).not.toBeInTheDocument();
    expect(screen.queryByText("El proceso no usa un archivo SQLite.")).not.toBeInTheDocument();
    // Sin saber la moneda no se inventa: no hay «Precios en …».
    expect(screen.queryByText(/^Precios en /)).not.toBeInTheDocument();
  });

  test("guardar está deshabilitado sin condiciones y se habilita al declararlas", async () => {
    const usuario = userEvent.setup();
    montar();
    expect(screen.getByRole("button", { name: "Guardar composición" })).toBeDisabled();
    await usuario.type(screen.getByLabelText("Condiciones del rendimiento"), "Terreno plano, ficticio");
    expect(screen.getByRole("button", { name: "Guardar composición" })).toBeEnabled();
  });

  test("el desglose se pide una sola vez, 300 ms después de la última edición, con las tablas como texto", async () => {
    // Temporizadores falsos: el retardo de 300 ms se avanza a mano, sin esperas reales ni tiempos holgados.
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    // Testing Library solo reconoce temporizadores falsos si existe un `jest` global (si no, su espera interna
    // con setTimeout queda colgada); se le da el avance de Vitest. afterEach deshace el stub.
    vi.stubGlobal("jest", { advanceTimersByTime: vi.advanceTimersByTime.bind(vi) });
    try {
      const usuario = userEvent.setup({ delay: null, advanceTimers: vi.advanceTimersByTime.bind(vi) });
      evaluacion = () => json(valida("29.70"));
      montar();
      await usuario.type(screen.getByLabelText("Código"), "FIC-1");
      await usuario.type(screen.getByLabelText("Rendimiento: unidades por día"), "10");
      await usuario.click(screen.getByRole("button", { name: "Agregar fila a Materiales" }));
      await usuario.type(screen.getByLabelText("Precio, fila 1"), "1.040,00");
      // Cada edición reinició el temporizador: a 299 ms de la última no se ha pedido ningún desglose.
      await vi.advanceTimersByTimeAsync(299);
      expect(de("/v1/composicion/evaluar")).toHaveLength(0);
      // Al cumplirse los 300 ms se pide exactamente una vez (12 pulsaciones, una sola petición).
      await vi.advanceTimersByTimeAsync(1);
      const evaluaciones = de("/v1/composicion/evaluar");
      expect(evaluaciones).toHaveLength(1);
      expect(evaluaciones[0].metodo).toBe("POST");
      expect(evaluaciones[0].cuerpo).toMatchObject({
        codigo: "FIC-1",
        dominio: "civil",
        rendimiento: "10",
        // Lo tecleado viaja tal cual: lo lee el servidor con la regla unica (aplicacion/cifras.py).
        materiales: [{ descripcion: "", unidad: "", cantidad: "", precio: "1.040,00" }],
        equipos: [],
        mano_obra: [],
      });
      await vi.advanceTimersByTimeAsync(0);
      expect(screen.getAllByText("29,70 Bs").length).toBeGreaterThan(0);
      // Sin más ediciones no se vuelve a pedir.
      await vi.advanceTimersByTimeAsync(1000);
      expect(de("/v1/composicion/evaluar")).toHaveLength(1);
    } finally {
      vi.useRealTimers();
    }
  });

  test("descarta la respuesta de una petición vieja", async () => {
    const usuario = userEvent.setup();
    const pendientes: ((r: Response) => void)[] = [];
    evaluacion = () => new Promise<Response>((resolver) => pendientes.push(resolver));
    montar();
    await usuario.type(screen.getByLabelText("Código"), "A");
    await waitFor(() => expect(pendientes).toHaveLength(1), ESPERA);
    await usuario.type(screen.getByLabelText("Código"), "B");
    await waitFor(() => expect(pendientes).toHaveLength(2), ESPERA);
    pendientes[1](json(valida("2.00")));
    expect(await screen.findAllByText("2,00 Bs", { selector: "td" }, ESPERA)).not.toHaveLength(0);
    pendientes[0](json(valida("1.00")));
    await new Promise((r) => setTimeout(r, 50));
    expect(screen.queryByText("1,00 Bs", { selector: "td" })).not.toBeInTheDocument();
    expect(screen.getAllByText("2,00 Bs", { selector: "td" }).length).toBeGreaterThan(0);
  });

  test("al teclear un código que existe precarga tablas y rendimiento una sola vez, sin pisar lo editado", async () => {
    const usuario = userEvent.setup();
    partida = () => json({ existe: true, tablas: TABLAS_FICTICIAS, rendimiento_propuesto: "10,50", hay_historial: true });
    montar();
    await usuario.type(screen.getByLabelText("Código"), "FIC-1");
    await waitFor(() => expect(screen.getAllByLabelText("Descripción, fila 1")[0]).toHaveValue("Arena ficticia"), ESPERA);
    expect(screen.getByLabelText("Rendimiento: unidades por día")).toHaveValue("10,50");
    expect(screen.getAllByLabelText(/^Descripción, fila 1$/)).toHaveLength(2); // materiales y mano de obra
    expect(de("/v1/composicion/partidas/")).toHaveLength(1);

    await usuario.clear(screen.getByLabelText("Rendimiento: unidades por día"));
    await usuario.type(screen.getByLabelText("Rendimiento: unidades por día"), "12");
    await usuario.type(screen.getAllByLabelText("Descripción, fila 1")[0], " nueva");
    await new Promise((r) => setTimeout(r, 450));
    expect(de("/v1/composicion/partidas/")).toHaveLength(1);
    expect(screen.getByLabelText("Rendimiento: unidades por día")).toHaveValue("12");
    expect(screen.getAllByLabelText("Descripción, fila 1")[0]).toHaveValue("Arena ficticia nueva");
  });

  test("un código nuevo sin historial lo dice y no pisa las tablas", async () => {
    const usuario = userEvent.setup();
    montar();
    await usuario.click(screen.getByRole("button", { name: "Agregar fila a Equipos" }));
    await usuario.type(screen.getByLabelText("Código"), "NUEVA-1");
    expect(await screen.findByText(/Todavía no hay historial de rendimientos/, {}, ESPERA)).toBeInTheDocument();
    expect(screen.getByLabelText("Cantidad, fila 1")).toBeInTheDocument();
    // Prueba en vivo 2026-10-25: «es el comportamiento correcto, no un error» confundia a quien la leia.
    expect(screen.queryByText(/comportamiento correcto|no un error/)).not.toBeInTheDocument();
  });

  test("la justificación solo aparece cuando la API pide justificar", async () => {
    const usuario = userEvent.setup();
    evaluacion = () =>
      json(valida("29.70", { requiere_justificacion: true, advertencias: [{ tipo: "rendimiento", texto: "El rendimiento se aparta del histórico." }] }));
    montar();
    expect(screen.queryByLabelText(/Justificación de la advertencia/)).not.toBeInTheDocument();
    await usuario.type(screen.getByLabelText("Código"), "FIC-1");
    expect(await screen.findByText("El rendimiento se aparta del histórico.", {}, ESPERA)).toBeInTheDocument();
    expect(screen.getByLabelText(/Justificación de la advertencia/)).toBeInTheDocument();
  });

  test("guarda con condiciones, fecha y justificación, y muestra el resultado", async () => {
    const usuario = userEvent.setup();
    evaluacion = () => json(valida("29.70", { requiere_justificacion: true, advertencias: [{ tipo: "rendimiento", texto: "Aviso de rendimiento." }] }));
    montar();
    await ponerCodigo(usuario, "FIC-1");
    await usuario.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
    await screen.findByLabelText(/Justificación de la advertencia/, {}, ESPERA);
    await usuario.type(screen.getByLabelText(/Justificación de la advertencia/), "Cuadrilla reforzada");
    await usuario.click(screen.getByRole("button", { name: "Guardar composición" }));
    expect(await screen.findByText(/Composición guardada para la partida FIC-1/, {}, ESPERA)).toBeInTheDocument();
    const envio = de("/v1/composicion/guardar")[0];
    expect(envio.metodo).toBe("POST");
    expect(envio.cuerpo).toMatchObject({
      codigo: "FIC-1",
      condiciones: "Condiciones ficticias",
      justificacion: "Cuadrilla reforzada",
    });
    expect(String(envio.cuerpo?.fecha)).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  // Ficha de Componer (2026-11-23, lote 1). Eugenio: «acabo de componer una partida y me perdí». Dentro de una obra, el
  // éxito se queda en pantalla, dice que la partida todavía no está en el presupuesto y su único botón principal es el
  // paso siguiente, que lleva al Presupuesto con la partida para ponerle cantidad.
  // La Hoja de la obra (el borrador B-1), como la comparte `ProveedorDeLaHoja` con la subvista Componer; null = sin Hoja.
  const hojaEditable = { borrador: "B-1", puedeEditar: true };

  function montarEnObra(hoja: { borrador: string; puedeEditar: boolean } | null = hojaEditable) {
    function Destino() {
      const { pathname, state } = useLocation();
      return <p data-testid="destino">{`${pathname} ${JSON.stringify(state)}`}</p>;
    }
    render(
      <ContextoAplicacion.Provider value={{ sesion: SESION, proyecto: null, caso: null, recargarProyectos: vi.fn(), alExpirar: vi.fn() }}>
        <ContextoDeLaObra.Provider value={{ carpeta: "demo.db", obraId: 7, ficha: { estado: "cargando" }, recargarFicha: vi.fn() }}>
          <ContextoDelBorradorAbierto.Provider value={hoja?.borrador ?? null}>
          <ContextoDeLaEdicionDelBorrador.Provider value={hoja?.puedeEditar ?? null}>
            <MemoryRouter initialEntries={["/obra/demo.db/7/presupuesto/componer"]}>
              <Routes>
                <Route path="/obra/demo.db/7/presupuesto/componer" element={<PaginaComponer />} />
                <Route path="/obra/demo.db/7/presupuesto" element={<Destino />} />
                <Route path="/obra/demo.db/7/versiones" element={<Destino />} />
              </Routes>
            </MemoryRouter>
          </ContextoDeLaEdicionDelBorrador.Provider>
          </ContextoDelBorradorAbierto.Provider>
        </ContextoDeLaObra.Provider>
      </ContextoAplicacion.Provider>,
    );
  }

  async function componerYGuardar(codigo = "FIC-1") {
    const usuario = userEvent.setup();
    await ponerCodigo(usuario, codigo);
    await usuario.type(screen.getByLabelText("Descripción"), "Muro ficticio");
    await usuario.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
    await usuario.click(screen.getByRole("button", { name: "Guardar composición" }));
    return usuario;
  }

  // Juez F2 (2026-11-23): «Todavía no está» se afirmaba sin comprobarlo, y con una versión de solo lectura el pedido se
  // perdía sin aviso. El éxito ahora mira el presupuesto del borrador y la edición antes de decir qué sigue.
  test("si la partida ya está en el presupuesto lo dice y el paso siguiente es verlo, no agregarla otra vez", async () => {
    montarEnObra();
    await componerYGuardar("FIC-7");
    expect(await screen.findByText("Ya está en el presupuesto de esta obra.", {}, ESPERA)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Agregar FIC-7/ })).toBeNull();
    const ver = screen.getByRole("button", { name: "Ver el presupuesto" });
    await waitFor(() => expect(ver).toHaveFocus());
    await userEvent.click(ver);
    expect(screen.getByTestId("destino")).toHaveTextContent("/obra/demo.db/7/presupuesto null");
  });

  test("con una versión de solo lectura dice por qué no se puede agregar y lleva a Versiones", async () => {
    montarEnObra({ ...hojaEditable, puedeEditar: false });
    await componerYGuardar();
    expect(
      await screen.findByText("Esta versión del presupuesto no se puede editar: abra o cree una versión editable para agregarla.", {}, ESPERA),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Ir a Versiones" }));
    expect(screen.getByTestId("destino")).toHaveTextContent("/obra/demo.db/7/versiones");
  });

  test("sin poder mirar el presupuesto no afirma nada: ofrece agregarla «si todavía no está»", async () => {
    montarEnObra(null);
    await componerYGuardar();
    expect(await screen.findByText("Si todavía no está en el presupuesto de esta obra, agréguela con su cantidad.", {}, ESPERA)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Agregar FIC-1 al presupuesto" })).toBeInTheDocument();
  });

  test("en una obra, al guardar dice que aún no está en el presupuesto y el paso siguiente es el único principal, con el foco", async () => {
    const usuario = userEvent.setup();
    montarEnObra();
    await ponerCodigo(usuario, "FIC-1");
    await usuario.type(screen.getByLabelText("Descripción"), "Muro ficticio");
    await usuario.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
    await usuario.click(screen.getByRole("button", { name: "Guardar composición" }));
    expect(await screen.findByText("Todavía no está en el presupuesto de esta obra.", {}, ESPERA)).toBeInTheDocument();
    const siguiente = screen.getByRole("button", { name: "Agregar FIC-1 al presupuesto" });
    await waitFor(() => expect(siguiente).toHaveFocus());
    expect(siguiente).toHaveClass("cds--btn--primary");
    // Un solo principal: guardar de nuevo queda como secundario.
    expect(screen.getByRole("button", { name: "Guardar composición" })).not.toHaveClass("cds--btn--primary");
  });

  test("«Agregar … al presupuesto» lleva al Presupuesto de la obra con la partida guardada", async () => {
    const usuario = userEvent.setup();
    montarEnObra();
    await ponerCodigo(usuario, "FIC-1");
    await usuario.type(screen.getByLabelText("Descripción"), "Muro ficticio");
    await usuario.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
    await usuario.click(screen.getByRole("button", { name: "Guardar composición" }));
    await usuario.click(await screen.findByRole("button", { name: "Agregar FIC-1 al presupuesto" }, ESPERA));
    expect(screen.getByTestId("destino")).toHaveTextContent(
      '/obra/demo.db/7/presupuesto {"agregarPartida":{"codigo":"FIC-1","descripcion":"Muro ficticio","unidad":""}}',
    );
  });

  test("fuera de una obra el guardado no ofrece llevarla a un presupuesto", async () => {
    const usuario = userEvent.setup();
    montar();
    await ponerCodigo(usuario, "FIC-1");
    await usuario.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
    await usuario.click(screen.getByRole("button", { name: "Guardar composición" }));
    await screen.findByText(/Composición guardada/, {}, ESPERA);
    expect(screen.queryByRole("button", { name: /al presupuesto$/ })).toBeNull();
  });

  // Ficha de Componer, lote 3 (aprobado por Eugenio el 2026-11-23): lo que casi siempre se deja como viene (tipo de obra,
  // fecha de precios y parámetros del precio) va plegado en «Más opciones de la partida», con su resumen a la vista. Un
  // error en lo plegado lo abre: nunca se esconde un error.
  const plegado = (elemento: Element) => {
    const pliegue = elemento.closest("details");
    return pliegue !== null && !pliegue.open;
  };

  test("tipo de obra, fecha y parámetros van plegados en «Más opciones de la partida», con su resumen a la vista", async () => {
    montar();
    await waitFor(() => expect(screen.getByLabelText("Tipo de obra (dominio)")).toHaveValue("civil"));
    const resumen = screen.getByText(/^Más opciones de la partida/);
    expect(resumen.closest("summary")).not.toBeNull();
    expect(resumen.closest("summary")).toHaveTextContent(/Tipo de obra: Civil · precios al \d{2}\/\d{2}\/\d{4}/);
    expect(plegado(screen.getByLabelText("Tipo de obra (dominio)"))).toBe(true);
    expect(plegado(screen.getByLabelText("Fecha de precios"))).toBe(true);
    expect(plegado(screen.getByRole("region", { name: "Parámetros del precio unitario" }))).toBe(true);
    // El aviso de los precios de otra lista no se pliega: se lee sin abrir nada.
    expect(document.getElementById("componer-fecha-estado")!.closest("details")).toBeNull();
    // El párrafo de entrada con jerga («declare su cabecera y sus tres tablas») ya no está.
    expect(screen.queryByText(/Componga una partida a mano/)).toBeNull();
  });

  test("en la cabecera quedan a la vista solo código, descripción y unidad (8 o menos, umbral F0)", async () => {
    montar();
    await waitFor(() => expect(screen.getByLabelText("Tipo de obra (dominio)")).toHaveValue("civil"));
    const cabecera = screen.getByRole("region", { name: "Cabecera de la partida" });
    const visibles = [...cabecera.querySelectorAll("input, select, textarea")].filter((c) => !plegado(c));
    expect(visibles.length).toBeLessThanOrEqual(8);
    expect(visibles.map((c) => (c as HTMLInputElement).labels?.[0]?.textContent?.trim())).toEqual(["Código", "Descripción", "Unidad"]);
  });

  // Juez F2: el resumen decía de dónde salían los parámetros, pero no cuánto valen. Ahora dice sus valores.
  test("el resumen de «Más opciones» dice los valores de los parámetros, con la palabra antes de la sigla", async () => {
    const campo = (clave: string, valor: string) => ({ clave, rotulo: clave, valor });
    parametrosDeOmision = () =>
      json({ campos: [campo("fcas", "6,00"), campo("bono_alimentacion", "1,00"), campo("administracion", "0,15"), campo("utilidad", "0,10")] });
    montar();
    const resumen = await screen.findByText(/^Más opciones de la partida/, {}, ESPERA);
    await waitFor(() =>
      expect(resumen).toHaveTextContent(
        "parámetros de omisión: costos del salario (FCAS) 6,00 · bono de alimentación 1,00 · administración 0,15 · utilidad 0,10",
      ),
    );
  });

  test("un parámetro mal escrito abre «Más opciones de la partida» para que el error se vea", async () => {
    evaluacion = () => json({ ...VACIA, aviso: "Parámetros del precio unitario. Utilidad: Use la coma para los decimales." });
    montar();
    await waitFor(() => expect(plegado(screen.getByRole("region", { name: "Parámetros del precio unitario" }))).toBe(false), ESPERA);
  });

  // Ficha de Componer, lote 2: las ayudas llegan a los campos; el ejemplo con cifra es de la partida parecida real.
  test("rendimiento, condiciones e insumos traen su ayuda, y al escribir la descripción el ejemplo es de la partida parecida", async () => {
    const usuario = userEvent.setup();
    montar();
    expect(screen.getByText("Cuánto de esta partida hace la cuadrilla en un día de trabajo.")).toBeInTheDocument();
    expect(screen.getByLabelText("Condiciones del rendimiento")).toHaveAccessibleDescription(/^Obligatorio\. .*por ejemplo/);
    expect(screen.getByText(/^En «Consumo por unidad» escriba cuánto de cada insumo/)).toBeInTheDocument();
    await usuario.type(screen.getByLabelText("Unidad"), "m2");
    await usuario.type(screen.getByLabelText("Descripción"), "Muro");
    expect(await screen.findByText(/Por ejemplo, la partida parecida FIC-009 \(Muro ficticio\) rinde 8,00 m² por día\.$/, {}, ESPERA)).toBeInTheDocument();
  });

  // Decisión de Eugenio (2026-11-23): «Empezar desde esta» copia los insumos y el rendimiento de la parecida real.
  test("«Empezar desde FIC-009» llena los insumos y el rendimiento con los de la partida parecida", async () => {
    similaresDeLaApi = () =>
      json([
        {
          codigo: "FIC-009",
          descripcion: "Muro ficticio",
          puntaje: 0.91,
          rendimiento: "8.00",
          unidad: "m2",
          tablas: { materiales: [{ descripcion: "Bloque ficticio", unidad: "u", cantidad: "12,5", precio: "0,80" }], equipos: [], mano_obra: [] },
          aviso: null,
        },
      ]);
    const usuario = userEvent.setup();
    montar();
    await usuario.type(screen.getByLabelText("Descripción"), "Muro");
    await usuario.click(await screen.findByRole("button", { name: /FIC-009 · Muro ficticio/ }, ESPERA));
    await usuario.click(screen.getByRole("button", { name: "Empezar desde FIC-009" }));
    expect(screen.getByLabelText("Rendimiento: unidades por día")).toHaveValue("8,00");
    expect(await screen.findByDisplayValue("Bloque ficticio")).toBeInTheDocument();
    expect(screen.getByDisplayValue("12,5")).toBeInTheDocument();
  });

  test("sin advertencia de rendimiento la justificación viaja nula", async () => {
    const usuario = userEvent.setup();
    montar();
    await usuario.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
    await usuario.click(screen.getByRole("button", { name: "Guardar composición" }));
    await screen.findByText(/Composición guardada/, {}, ESPERA);
    expect(de("/v1/composicion/guardar")[0].cuerpo?.justificacion).toBeNull();
  });

  test("un 422 de guardado se muestra con su detalle y no borra lo tecleado", async () => {
    const usuario = userEvent.setup();
    guardado = () => json({ detail: "La composición no es válida: falta un precio." }, 422);
    montar();
    await ponerCodigo(usuario, "FIC-1");
    await usuario.type(screen.getByLabelText("Condiciones del rendimiento"), "Condiciones ficticias");
    await usuario.click(screen.getByRole("button", { name: "Guardar composición" }));
    expect(await screen.findByText("La composición no es válida: falta un precio.", {}, ESPERA)).toBeInTheDocument();
    expect(screen.getByLabelText("Código")).toHaveValue("FIC-1");
  });

  test("la ayuda de las cifras dice la regla: coma decimal, punto de miles (Eugenio, 2026-10-25)", () => {
    montar();
    expect(screen.getByText(AYUDA_CIFRAS)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/con coma o con punto|sin separador de miles/);
  });

  test("un dato mal escrito no borra el último desglose: lo conserva, marcado, junto al aviso", async () => {
    // Prueba en vivo 2026-10-25: un número ilegible dejaba la pantalla sin desglose y solo con el mensaje.
    const usuario = userEvent.setup();
    const AVISO = "En Equipos, fila 1 («Mezcladora»), la depreciación «0,0,5» no es un número: escriba solo cifras.";
    evaluacion = () => json(valida("29.70"));
    montar();
    await usuario.type(screen.getByLabelText("Código"), "FIC-1");
    expect(await screen.findAllByText("29,70 Bs", { selector: "td" }, ESPERA)).not.toHaveLength(0);

    evaluacion = () => json({ ...VACIA, estado: "incompleto", aviso: AVISO });
    // Pulido F5, Tarea 1: el «Código» es un campo con búsqueda y, con sus sugerencias abiertas, su lista también se llama
    // «Código»: se nombra el campo por su papel. Cambia el selector, no lo que se comprueba.
    await usuario.type(screen.getByRole("combobox", { name: "Código" }), "X");
    expect(await screen.findByText(AVISO, {}, ESPERA)).toBeInTheDocument();
    expect(screen.getAllByText("29,70 Bs", { selector: "td" }).length).toBeGreaterThan(0);
    expect(screen.getByText(/último desglose calculado/i)).toBeInTheDocument();

    // Con el formulario vacío otra vez no queda nada viejo a la vista.
    evaluacion = () => json(VACIA);
    await usuario.clear(screen.getByRole("combobox", { name: "Código" }));
    expect(await screen.findByText(/Comience por la cabecera/, {}, ESPERA)).toBeInTheDocument();
    expect(screen.queryByText("29,70 Bs", { selector: "td" })).not.toBeInTheDocument();
  });

  test("un 401 en el desglose llama a alExpirar", async () => {
    const usuario = userEvent.setup();
    evaluacion = () => json({ detalle: "Sesión vencida." }, 401);
    const app = montar();
    await usuario.type(screen.getByLabelText("Código"), "F");
    await waitFor(() => expect(app.alExpirar).toHaveBeenCalled(), ESPERA);
  });

  test("un error del desglose se muestra y la página sigue usable", async () => {
    const usuario = userEvent.setup();
    evaluacion = () => json({ detalle: "El cálculo falló." }, 500);
    montar();
    await usuario.type(screen.getByLabelText("Código"), "F");
    expect(await screen.findByText("El cálculo falló.", {}, ESPERA)).toBeInTheDocument();
    expect(screen.getByLabelText("Código")).toBeEnabled();
  });

  test("el buscador de referencia agrega la fila completada a su tabla", async () => {
    const usuario = userEvent.setup();
    montar();
    await usuario.type(screen.getByLabelText("Buscar en la referencia MaPreX (materiales)"), "cem");
    expect(await screen.findByText("Referencia MaPreX: REF-FICT-001", {}, ESPERA)).toBeInTheDocument();
    await usuario.click(screen.getByRole("button", { name: "Usar esta fila" }));
    expect(screen.getAllByLabelText("Descripción, fila 1")[0]).toHaveValue("Cemento ficticio");
    expect(screen.getByLabelText("Precio, fila 1")).toHaveValue("9.90");
  });

  test("al teclear la descripción pide las partidas similares del dominio y las lista", async () => {
    const usuario = userEvent.setup();
    montar();
    await usuario.type(screen.getByLabelText("Descripción"), "muro");
    expect(await screen.findByText("FIC-009 · Muro ficticio (similitud 0,91)", {}, ESPERA)).toBeInTheDocument();
    expect(de("/v1/composicion/similares")[0].ruta).toBe("/v1/composicion/similares?dominio=civil&descripcion=muro");
  });

  test("el texto visible no usa jerga interna (UC-10, UC-11, RF-33) ni rayas", async () => {
    montar();
    await screen.findByRole("heading", { name: "Componer una partida" });
    const texto = document.body.textContent ?? "";
    expect(texto).not.toMatch(/UC-\d|RF-\d/);
    expect(texto).not.toContain("—");
  });
});
