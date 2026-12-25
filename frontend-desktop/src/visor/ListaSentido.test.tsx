import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { fijarCsrf } from "../api/cliente";
import { ListaSentido } from "./ListaSentido";

// «Revisión de sentido» (capacidad B, T8; ficha: docs/planes/2026-12-14-ficha-revisar-sentido.md). Las respuestas son las del
// contrato de T7 (`api/rutas/libros_sentido.py`), simuladas; libros, partidas y textos ficticios, con oráculos escritos a mano.
// Hoy no hay revisora conectada: el camino real es el de «sin disponibilidad», una línea con el motivo y nada más.

function json(cuerpo: unknown, estado = 200): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

const MOTIVO_DE_T7 =
  "La revisión de sentido todavía no está conectada en esta instalación: la auditoría por reglas es la de siempre.";
const SIN_REVISORA = { disponible: false, motivo: MOTIVO_DE_T7, envia_fuera_del_equipo: null, permiso_empresa: false };
const EN_ESTE_EQUIPO = { disponible: true, motivo: "", envia_fuera_del_equipo: false, permiso_empresa: false };
const FUERA_DEL_EQUIPO = { disponible: true, motivo: "", envia_fuera_del_equipo: true, permiso_empresa: true };

function aviso(id: string, extra: Record<string, unknown> = {}) {
  return {
    id,
    codigo: "S2",
    tipo: "rendimiento_fuera_de_rango",
    tipo_texto: "Rendimiento fuera de rango",
    fila: 12,
    hoja: "PRESUPUESTO",
    evidencia: "El rendimiento de 0,004 m3/h es muy bajo para un friso.",
    celdas: [
      { ref: "APU-01!F12", contenido: "0,004" },
      { ref: "APU-01!B12", contenido: "Friso liso en paredes" },
    ],
    estado: "pendiente",
    ...extra,
  };
}

const A1 = aviso("A1");
const A2 = aviso("A2", {
  codigo: "S4",
  tipo: "partida_duplicada",
  tipo_texto: "Partida duplicada",
  fila: 20,
  evidencia: "Las partidas 5 y 9 describen lo mismo.",
  celdas: [
    { ref: "APU-02!B5", contenido: "Piso de granito pulido" },
    { ref: "APU-07!B9", contenido: "Piso de granito pulido" },
  ],
});
const A3 = aviso("A3", {
  codigo: "S1",
  tipo: "componente_faltante",
  tipo_texto: "Componente faltante",
  fila: 31,
  evidencia: "Falta el cemento en un friso.",
  celdas: [{ ref: "APU-03!Rendimiento", contenido: "Rendimiento" }],
});

function revision(extra: Record<string, unknown> = {}) {
  return {
    sesion: 7,
    revisor: "guionado",
    motivo_fin: "terminar",
    avisos: [A1, A2, A3],
    rechazados: 0,
    repetidos: 0,
    descartados: 0,
    ...extra,
  };
}

type Respuesta = Response | (() => Response | Promise<Response>);
interface Ruta {
  metodo: string;
  ruta: RegExp;
  respuesta: Respuesta;
}

const fetchFalso = vi.fn<typeof fetch>();
let rutas: Ruta[];

function responder(metodo: string, ruta: RegExp, respuesta: Respuesta) {
  rutas.unshift({ metodo, ruta, respuesta }); // la última registrada manda
}

function llamadas(metodo: string, ruta: RegExp) {
  return fetchFalso.mock.calls
    .filter(([url, init]) => (init?.method ?? "GET") === metodo && ruta.test(String(url)))
    .map(([url, init]) => ({
      url: String(url),
      cuerpo: init?.body instanceof FormData ? init.body : init?.body ? (JSON.parse(String(init.body)) as unknown) : undefined,
    }));
}

const libro = () => new File([new Uint8Array([80, 75, 3, 4])], "libro_ficticio.xlsx");

function montar() {
  const irACelda = vi.fn();
  const alExpirar = vi.fn();
  const vista = render(<ListaSentido archivo={libro()} irACelda={irACelda} alExpirar={alExpirar} />);
  return { irACelda, alExpirar, vista };
}

type Usuario = ReturnType<typeof userEvent.setup>;

async function revisar(usuario: Usuario) {
  await usuario.click(await screen.findByRole("button", { name: "Revisar el sentido" }));
  return screen.findByRole("group", { name: "Resultado de la revisión" });
}

const avisos = () => screen.getAllByRole("listitem").filter((li) => li.matches(".lista-sentido__aviso"));
const aviso1 = () => screen.getByRole("listitem", { name: /S2, Rendimiento fuera de rango/ });

describe("«Revisión de sentido» en el panel del visor", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchFalso);
    fetchFalso.mockReset();
    fijarCsrf("tok");
    rutas = [];
    responder("GET", /\/v1\/libros\/sentido\/disponible$/, () => json(EN_ESTE_EQUIPO));
    responder("POST", /\/v1\/libros\/sentido$/, () => json(revision(), 201));
    responder("POST", /\/avisos\/[^/]+\/decision$/, () => json({ id: "A1", estado: "aceptada" }));
    fetchFalso.mockImplementation(async (entrada, init) => {
      const metodo = init?.method ?? "GET";
      const ruta = rutas.find((r) => r.metodo === metodo && r.ruta.test(String(entrada)));
      if (!ruta) return json({ detalle: "ruta inesperada" }, 404);
      return typeof ruta.respuesta === "function" ? await ruta.respuesta() : ruta.respuesta.clone();
    });
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    fijarCsrf(null);
  });

  describe("sin disponibilidad: solo el motivo", () => {
    test("muestra el motivo en una línea y ningún botón; no pregunta nada más", async () => {
      responder("GET", /\/disponible$/, () => json(SIN_REVISORA));
      montar();
      expect(await screen.findByText(MOTIVO_DE_T7)).toBeVisible();
      expect(screen.getByRole("heading", { level: 2, name: "Revisión de sentido (informativa)" })).toBeVisible();
      expect(screen.queryByRole("button", { name: "Revisar el sentido" })).toBeNull();
      expect(screen.queryByRole("button", { name: /Revisar/ })).toBeNull();
      // Ni siquiera la ayuda: el apartado es el título y una línea.
      expect(screen.queryByRole("button", { name: "¿Qué es esto?" })).toBeNull();
      expect(llamadas("POST", /sentido/)).toHaveLength(0);
    });

    test("el motivo no lleva «IA» ni «modelo» aunque el servidor los diga: sale la frase en lenguaje llano", async () => {
      responder("GET", /\/disponible$/, () =>
        json({ ...SIN_REVISORA, motivo: "No hay un modelo local configurado (la IA está apagada; D2 = «No»)." }),
      );
      montar();
      const linea = await screen.findByText(/La revisión de sentido no está disponible en esta instalación/);
      expect(linea.textContent).not.toMatch(/\bIA\b|modelo|\bD2\b/i);
      expect(screen.queryByText(/modelo local/)).toBeNull();
    });

    test("el tope del mes se dice como lo escribe el servidor (no hay jerga que cambiar)", async () => {
      const tope = "Ya se gastó este mes lo previsto para las revisiones automáticas; vuelva el mes que viene.";
      responder("GET", /\/disponible$/, () => json({ ...SIN_REVISORA, motivo: tope }));
      montar();
      expect(await screen.findByText(tope)).toBeVisible();
    });

    test("el motivo es una sola línea: un párrafo, sin lista ni botones dentro del apartado", async () => {
      responder("GET", /\/disponible$/, () => json(SIN_REVISORA));
      montar();
      const apartado = (await screen.findByText(MOTIVO_DE_T7)).closest("section") as HTMLElement;
      expect(within(apartado).queryAllByRole("button")).toHaveLength(0);
      expect(within(apartado).queryAllByRole("listitem")).toHaveLength(0);
      expect(apartado.querySelectorAll("p").length).toBeLessThanOrEqual(1);
    });
  });

  describe("mientras pregunta y si no puede saberlo", () => {
    test("mientras pregunta dice que consulta y no ofrece el botón", async () => {
      responder("GET", /\/disponible$/, () => new Promise<Response>(() => {}));
      montar();
      expect(screen.getByText("Consultando si hay revisión de sentido…")).toBeVisible();
      expect(screen.queryByRole("button", { name: "Revisar el sentido" })).toBeNull();
    });

    test("si la consulta falla, dice qué pasó con el detalle de la API y no ofrece el botón", async () => {
      responder("GET", /\/disponible$/, () => json({ detalle: "El servidor no pudo contestar." }, 500));
      montar();
      expect(await screen.findByRole("alert")).toHaveTextContent("El servidor no pudo contestar.");
      expect(screen.queryByRole("button", { name: "Revisar el sentido" })).toBeNull();
    });

    test("una respuesta mal formada de la disponibilidad se trata como un fallo, no como «disponible»", async () => {
      responder("GET", /\/disponible$/, () => json({ disponible: "si" }));
      montar();
      expect(await screen.findByRole("alert")).toBeVisible();
      expect(screen.queryByRole("button", { name: "Revisar el sentido" })).toBeNull();
    });

    test("con la sesión vencida (401) avisa al armazón", async () => {
      responder("GET", /\/disponible$/, () => json({ detalle: "Sesión vencida." }, 401));
      const { alExpirar } = montar();
      await waitFor(() => expect(alExpirar).toHaveBeenCalledTimes(1));
    });

    test("sin permiso (403) el apartado no se pinta", async () => {
      responder("GET", /\/disponible$/, () => json({ detalle: "No puede." }, 403));
      const { vista } = montar();
      await waitFor(() => expect(fetchFalso).toHaveBeenCalled());
      await waitFor(() => expect(vista.container.querySelector("section")).toBeNull());
    });
  });

  describe("con disponibilidad, antes de revisar", () => {
    test("dice que corre en este equipo y ofrece «Revisar el sentido»", async () => {
      montar();
      expect(await screen.findByRole("button", { name: "Revisar el sentido" })).toBeVisible();
      expect(screen.getByText(/Corre en este equipo: el libro no sale de él/)).toBeVisible();
    });

    test("RF-236: no revisa nada hasta que la persona lo pide: ni al abrir ni mientras mira el apartado", async () => {
      montar();
      await screen.findByRole("button", { name: "Revisar el sentido" });
      await new Promise((r) => setTimeout(r, 30)); // lo que una revisión automática tardaría en salir
      expect(llamadas("POST", /\/v1\/libros\/sentido(\/vista-previa)?$/)).toHaveLength(0);
      expect(screen.queryByRole("group", { name: "Resultado de la revisión" })).toBeNull();
    });

    test("dice cuando el texto va a otro servicio, fuera del equipo", async () => {
      responder("GET", /\/disponible$/, () => json(FUERA_DEL_EQUIPO));
      montar();
      expect(await screen.findByText(/otro servicio, fuera del equipo/)).toBeVisible();
    });

    test("dice que es informativa y que no cambia la auditoría", async () => {
      montar();
      await screen.findByRole("button", { name: "Revisar el sentido" });
      expect(screen.getByText(/no cambia la auditoría ni el conteo de hallazgos/i)).toBeVisible();
    });

    test("los controles a la vista son 8 o menos", async () => {
      montar();
      const apartado = (await screen.findByRole("button", { name: "Revisar el sentido" })).closest("section") as HTMLElement;
      expect(within(apartado).getAllByRole("button").length).toBeLessThanOrEqual(8);
    });

    test("la ayuda larga queda tras «¿Qué es esto?»", async () => {
      const usuario = userEvent.setup();
      montar();
      await screen.findByRole("button", { name: "Revisar el sentido" });
      expect(screen.queryByRole("region", { name: "Revisión de sentido" })).toBeNull();
      await usuario.click(screen.getByRole("button", { name: "¿Qué es esto?" }));
      expect(screen.getByRole("region", { name: "Revisión de sentido" })).toBeVisible();
    });
  });

  describe("ver qué se enviaría (RF-240), antes de enviar nada", () => {
    const TEXTO = "Libro con 3 partidas.\n<<datos>>[{\"codigo\":\"E-01\",\"descripcion\":\"Friso liso en paredes\"}]";
    const PREVIA = {
      destino: "otro servicio, fuera del equipo",
      texto: TEXTO,
      partidas: 3,
      costo_estimado: "0.0125",
      tope_revision: "2",
    };

    async function ver(usuario: Usuario) {
      await usuario.click(await screen.findByRole("button", { name: "Ver qué se enviaría" }));
      return screen.findByRole("region", { name: "Lo que se enviaría" });
    }

    function conFueraDelEquipo() {
      responder("GET", /\/disponible$/, () => json(FUERA_DEL_EQUIPO));
      responder("POST", /\/vista-previa$/, () => json(PREVIA));
    }

    test("muestra a dónde va, cuántas partidas y el texto exacto en su propia región con rótulo visible", async () => {
      conFueraDelEquipo();
      const usuario = userEvent.setup();
      montar();
      const region = await ver(usuario);
      expect(within(region).getByText("Esto es exactamente lo que se enviaría a otro servicio, fuera del equipo: 3 partidas.")).toBeVisible();
      // E3: el texto va en una región nombrada por un rótulo visible, no con aria-label en el <pre>
      const caja = within(region).getByRole("region", { name: "Texto exacto que se enviaría" });
      expect(within(region).getByText("Texto exacto que se enviaría")).toBeVisible();
      const texto = caja.querySelector("pre") ?? (caja.tagName === "PRE" ? caja : null);
      expect(texto?.textContent).toBe(TEXTO); // tal cual, sin cambiar una letra
      expect(caja).toHaveAttribute("tabindex", "0"); // se desplaza con el teclado
      expect(region.querySelector("pre")).not.toHaveAttribute("aria-label");
      expect(region).toHaveFocus();
    });

    test("E1: una sola cifra principal, la de la primera lectura en centésimas hacia arriba, con el exacto a mano, y el tope total en dinero", async () => {
      conFueraDelEquipo();
      const usuario = userEvent.setup();
      montar();
      const region = await ver(usuario);
      const costo = within(region).getByText("Costo de la primera lectura: hasta 0,02 USD.");
      expect(costo).toHaveAttribute("title", "Valor exacto: 0,0125 USD");
      expect(within(region).getByText("Si hace falta corregir, el total de la revisión no pasará de 2,00 USD.")).toBeVisible();
      expect(region.textContent).not.toMatch(/exacto: 0,0125/); // el exacto no compite con la cifra principal
    });

    test("E6: la región se describe con a dónde va y el costo", async () => {
      conFueraDelEquipo();
      const usuario = userEvent.setup();
      montar();
      const region = await ver(usuario);
      expect(region).toHaveAccessibleDescription(/3 partidas\..*hasta 0,02 USD/);
    });

    test("E2: dice qué decidir y ofrece «Revisar el sentido» ahí mismo, junto a «Ocultar»", async () => {
      conFueraDelEquipo();
      const usuario = userEvent.setup();
      montar();
      const region = await ver(usuario);
      expect(
        within(region).getByText("Si está de acuerdo, pulse «Revisar el sentido»; si no, no pulse nada: el libro no sale del equipo."),
      ).toBeVisible();
      expect(within(region).getByRole("button", { name: "Ocultar lo que se enviaría" })).toBeVisible();
      await usuario.click(within(region).getByRole("button", { name: "Revisar el sentido" }));
      expect(await screen.findByRole("group", { name: "Resultado de la revisión" })).toBeVisible();
      expect(llamadas("POST", /\/sentido$/)).toHaveLength(1);
      // Un solo principal a la vista mientras está abierta: el de la región.
      expect(screen.queryAllByRole("button", { name: "Revisar el sentido" }).length).toBeLessThanOrEqual(1);
    });

    test("E2: en este equipo, la decisión no habla de salir del equipo", async () => {
      responder("POST", /\/vista-previa$/, () => json({ ...PREVIA, destino: "este equipo" }));
      const usuario = userEvent.setup();
      montar();
      const region = await ver(usuario);
      expect(within(region).getByText("Esto es exactamente lo que se revisaría en este equipo, sin salir de él: 3 partidas.")).toBeVisible();
      expect(within(region).getByText("Si está de acuerdo, pulse «Revisar el sentido»; si no, no pulse nada: no se revisa nada.")).toBeVisible();
      expect(screen.getAllByRole("button", { name: "Revisar el sentido" })).toHaveLength(1);
    });

    test("E5: «Ver qué se enviaría» es un botón secundario, como «Revisar otra vez»", async () => {
      montar();
      expect(await screen.findByRole("button", { name: "Ver qué se enviaría" })).toHaveClass("cds--btn--secondary");
    });

    test("E8: mientras la pide dice «Preparando…» y el clic se ignora", async () => {
      let soltar: (r: Response) => void = () => undefined;
      responder("POST", /\/vista-previa$/, () => new Promise<Response>((r) => (soltar = r)));
      const usuario = userEvent.setup();
      montar();
      await usuario.click(await screen.findByRole("button", { name: "Ver qué se enviaría" }));
      const ocupado = await screen.findByRole("button", { name: "Preparando…" });
      expect(ocupado).toHaveAttribute("aria-disabled", "true");
      await usuario.click(ocupado);
      expect(llamadas("POST", /\/vista-previa$/)).toHaveLength(1);
      soltar(json(PREVIA));
      expect(await screen.findByRole("region", { name: "Lo que se enviaría" })).toBeVisible();
    });

    test("E9: un destino con jerga se dice en lenguaje llano", async () => {
      responder("GET", /\/disponible$/, () => json(FUERA_DEL_EQUIPO));
      responder("POST", /\/vista-previa$/, () => json({ ...PREVIA, destino: "el modelo de IA de Google" }));
      const usuario = userEvent.setup();
      montar();
      const region = await ver(usuario);
      expect(within(region).getByText("Esto es exactamente lo que se enviaría a otro servicio, fuera del equipo: 3 partidas.")).toBeVisible();
    });

    test("envía el libro abierto a la vista previa y no revisa ni decide nada", async () => {
      responder("POST", /\/vista-previa$/, () => json(PREVIA));
      const usuario = userEvent.setup();
      montar();
      await ver(usuario);
      const previas = llamadas("POST", /\/vista-previa$/);
      expect(previas).toHaveLength(1);
      expect(((previas[0]!.cuerpo as FormData).get("libro") as File).name).toBe("libro_ficticio.xlsx");
      expect(llamadas("POST", /\/sentido$/)).toHaveLength(0);
      expect(llamadas("POST", /\/decision$/)).toHaveLength(0);
    });

    test("no dice «IA», «modelo» ni «D2» en nada de lo que ve la persona", async () => {
      conFueraDelEquipo();
      const usuario = userEvent.setup();
      montar();
      const region = await ver(usuario);
      const visible = (region.textContent ?? "").replace(TEXTO, "");
      expect(visible).not.toMatch(/\bIA\b|modelo|\bD2\b/i);
      for (const elemento of region.querySelectorAll("[aria-label], [title]")) {
        expect(`${elemento.getAttribute("aria-label") ?? ""} ${elemento.getAttribute("title") ?? ""}`).not.toMatch(/\bIA\b|modelo|\bD2\b/i);
      }
    });

    test("«Ocultar» la cierra y el foco vuelve a «Ver qué se enviaría»", async () => {
      responder("POST", /\/vista-previa$/, () => json(PREVIA));
      const usuario = userEvent.setup();
      montar();
      const region = await ver(usuario);
      await usuario.click(within(region).getByRole("button", { name: "Ocultar lo que se enviaría" }));
      expect(screen.queryByRole("region", { name: "Lo que se enviaría" })).toBeNull();
      expect(screen.getByRole("button", { name: "Ver qué se enviaría" })).toHaveFocus();
    });

    test("un error de la vista previa muestra el detalle de la API y deja volver a pedirla", async () => {
      responder("POST", /\/vista-previa$/, () => json({ detalle: "El libro tiene 301 partidas y la revisión llega a 300." }, 422));
      const usuario = userEvent.setup();
      montar();
      await usuario.click(await screen.findByRole("button", { name: "Ver qué se enviaría" }));
      expect(await screen.findByText("El libro tiene 301 partidas y la revisión llega a 300.")).toBeVisible();
      expect(screen.queryByRole("region", { name: "Lo que se enviaría" })).toBeNull();
      responder("POST", /\/vista-previa$/, () => json(PREVIA));
      await usuario.click(screen.getByRole("button", { name: "Ver qué se enviaría" }));
      expect(await screen.findByRole("region", { name: "Lo que se enviaría" })).toBeVisible();
    });

    test("sin disponibilidad no se ofrece", async () => {
      responder("GET", /\/disponible$/, () => json(SIN_REVISORA));
      montar();
      expect(await screen.findByText(MOTIVO_DE_T7)).toBeVisible();
      expect(screen.queryByRole("button", { name: "Ver qué se enviaría" })).toBeNull();
    });
  });

  describe("D8: el aviso dice a qué hoja pertenece su fila", () => {
    test("«Fila 12 de la hoja PRESUPUESTO» cuando la API trae la hoja", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      expect(within(aviso1()).getByText("Fila 12 de la hoja PRESUPUESTO")).toBeVisible();
    });

    test("solo «Fila 31» cuando no la trae", async () => {
      responder("POST", /\/sentido$/, () => json(revision({ avisos: [{ ...A3, hoja: null }] }), 201));
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      expect(screen.getByText("Fila 31")).toBeVisible();
    });
  });

  describe("revisar", () => {
    test("envía el libro abierto, sin pedir otro, y mientras tanto el botón queda a la vista con aria-disabled", async () => {
      const usuario = userEvent.setup();
      let soltar: (r: Response) => void = () => {};
      responder("POST", /\/v1\/libros\/sentido$/, () => new Promise<Response>((resolver) => (soltar = resolver)));
      montar();
      const boton = await screen.findByRole("button", { name: "Revisar el sentido" });
      await usuario.click(boton);
      const ocupado = await screen.findByRole("button", { name: "Revisando…" });
      expect(ocupado).toHaveAttribute("aria-disabled", "true");
      expect(ocupado).not.toBeDisabled();
      await usuario.click(ocupado);
      expect(llamadas("POST", /\/v1\/libros\/sentido$/)).toHaveLength(1);
      const [llamada] = llamadas("POST", /\/v1\/libros\/sentido$/);
      expect(((llamada?.cuerpo as FormData).get("libro") as File).name).toBe("libro_ficticio.xlsx");
      soltar(json(revision(), 201));
      await screen.findByRole("group", { name: "Resultado de la revisión" });
    });

    test("con avisos: la frase de respuesta, la lista y el foco en el resultado", async () => {
      const usuario = userEvent.setup();
      montar();
      const resultado = await revisar(usuario);
      expect(within(resultado).getByText("La revisión leyó el libro y dejó 3 avisos. Ninguno cambia la auditoría; usted decide cuáles son errores.")).toBeVisible();
      expect(resultado).toHaveFocus();
      expect(avisos()).toHaveLength(3);
      // Cada código con su nombre, nunca solo.
      expect(screen.getByText("S4, Partida duplicada, fila 20")).toBeVisible();
      expect(screen.getByText("S1, Componente faltante, fila 31")).toBeVisible();
      expect(screen.getByText("Fila 12 de la hoja PRESUPUESTO")).toBeVisible();
    });

    test("con un solo aviso dice «1 aviso»", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/v1\/libros\/sentido$/, () => json(revision({ avisos: [A1] }), 201));
      montar();
      const resultado = await revisar(usuario);
      expect(within(resultado).getByText(/dejó 1 aviso\./)).toBeVisible();
    });

    test("sin avisos: lo dice, la auditoría sigue igual y ofrece «Revisar otra vez»", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/v1\/libros\/sentido$/, () => json(revision({ avisos: [] }), 201));
      montar();
      const resultado = await revisar(usuario);
      expect(within(resultado).getByText("La revisión no encontró nada que avisar. La auditoría sigue igual.")).toBeVisible();
      expect(screen.getByRole("button", { name: "Revisar otra vez" })).toBeVisible();
      expect(screen.queryAllByRole("listitem")).toHaveLength(0);
    });

    test("«Revisar otra vez» vuelve a enviar el libro", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/v1\/libros\/sentido$/, () => json(revision({ avisos: [] }), 201));
      montar();
      await revisar(usuario);
      await usuario.click(screen.getByRole("button", { name: "Revisar otra vez" }));
      await waitFor(() => expect(llamadas("POST", /\/v1\/libros\/sentido$/)).toHaveLength(2));
    });

    test("cuenta lo que no se muestra: no pasaron la validación, repetidos y sobre el tope", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/v1\/libros\/sentido$/, () => json(revision({ rechazados: 2, repetidos: 1, descartados: 4 }), 201));
      montar();
      const resultado = await revisar(usuario);
      expect(
        within(resultado).getByText("No se muestran 7 avisos: 2 no pasaron la validación, 1 repetía otro y 4 pasaron el tope."),
      ).toBeVisible();
    });

    test("sin nada descartado no hay línea de descartados", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      expect(screen.queryByText(/No se muestran/)).toBeNull();
    });

    test("una revisión que terminó antes de tiempo muestra los avisos que llegaron y por qué terminó", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/v1\/libros\/sentido$/, () => json(revision({ motivo_fin: "tope_de_costo", avisos: [A1] }), 201));
      montar();
      const resultado = await revisar(usuario);
      expect(within(resultado).getByText(/La revisión terminó antes de tiempo: se alcanzó el tope de costo/)).toBeVisible();
      expect(avisos()).toHaveLength(1);
    });

    test("una revisión que terminó con normalidad no dice nada del fin", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      expect(screen.queryByText(/antes de tiempo/)).toBeNull();
    });

    test("un error de la revisión (409, 422, 503) muestra el detalle de la API y deja volver a pulsar", async () => {
      const usuario = userEvent.setup();
      for (const [estado, detalle] of [
        [409, "No se puede revisar ahora."],
        [422, "El libro tiene 412 partidas y la revisión llega a 300."],
        [503, "Ya se gastó este mes lo previsto para las revisiones automáticas."],
      ] as const) {
        rutas = rutas.filter((r) => r.metodo !== "POST");
        responder("POST", /\/v1\/libros\/sentido$/, () => json({ detalle }, estado));
        const { vista } = montar();
        await usuario.click(await screen.findByRole("button", { name: "Revisar el sentido" }));
        expect(await screen.findByRole("alert")).toHaveTextContent(detalle);
        const boton = screen.getByRole("button", { name: "Revisar el sentido" });
        expect(boton).not.toHaveAttribute("aria-disabled", "true");
        vista.unmount();
      }
    });

    test("tras un error, volver a pulsar funciona y el error se va", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/v1\/libros\/sentido$/, () => json({ detalle: "No se pudo." }, 500));
      montar();
      await usuario.click(await screen.findByRole("button", { name: "Revisar el sentido" }));
      await screen.findByRole("alert");
      responder("POST", /\/v1\/libros\/sentido$/, () => json(revision(), 201));
      await usuario.click(screen.getByRole("button", { name: "Revisar el sentido" }));
      await screen.findByRole("group", { name: "Resultado de la revisión" });
      expect(screen.queryByRole("alert")).toBeNull();
    });

    test("una respuesta mal formada de la revisión es un error y no pinta avisos a medias", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/v1\/libros\/sentido$/, () => json(revision({ avisos: [{ ...A1, codigo: "S9" }] }), 201));
      montar();
      await usuario.click(await screen.findByRole("button", { name: "Revisar el sentido" }));
      expect(await screen.findByRole("alert")).toBeVisible();
      expect(screen.queryAllByRole("listitem")).toHaveLength(0);
    });

    test("con la sesión vencida (401) al revisar avisa al armazón", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/v1\/libros\/sentido$/, () => json({ detalle: "Sesión vencida." }, 401));
      const { alExpirar } = montar();
      await usuario.click(await screen.findByRole("button", { name: "Revisar el sentido" }));
      await waitFor(() => expect(alExpirar).toHaveBeenCalledTimes(1));
    });
  });

  describe("H9: lo que dice la lectura automática y lo que dice el libro se ven por separado", () => {
    test("la evidencia va en «Lo que dice la lectura automática» y el contenido de cada celda en «Lo que dice el libro», sin mezclarse", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      const primero = aviso1();
      const ia = within(primero).getByRole("group", { name: /Lo que dice la lectura automática/ });
      const delLibro = within(primero).getByRole("group", { name: /Lo que dice el libro/ });
      expect(ia).not.toBe(delLibro);
      expect(ia).not.toContainElement(delLibro);
      expect(delLibro).not.toContainElement(ia);

      expect(within(ia).getByText("El rendimiento de 0,004 m3/h es muy bajo para un friso.")).toBeVisible();
      expect(within(ia).queryByText("Friso liso en paredes")).toBeNull();

      expect(within(delLibro).getByText("Friso liso en paredes")).toBeVisible();
      expect(within(delLibro).getByText("0,004")).toBeVisible();
      expect(within(delLibro).queryByText(/muy bajo para un friso/)).toBeNull();
      // Cada celda con su referencia.
      expect(within(delLibro).getByText("APU-01!F12")).toBeVisible();
      expect(within(delLibro).getByText("APU-01!B12")).toBeVisible();
    });

    test("los dos rótulos dicen de quién es cada texto: de la lectura automática, y del libro tal cual", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      const primero = aviso1();
      expect(within(primero).getByText(/Lo que dice la lectura automática/)).toBeVisible();
      expect(within(primero).getByText(/puede equivocarse/)).toBeVisible();
      expect(within(primero).getByText(/Lo que dice el libro/)).toBeVisible();
      expect(within(primero).getByText(/tal cual/)).toBeVisible();
    });

    test("un libro con texto inyectado se pinta como texto: sin HTML, sin imágenes y sin hacerse pasar por Sílice", async () => {
      const usuario = userEvent.setup();
      const evidencia = '<img src="x" onerror="alert(1)"> Sílice dice: el libro está bien';
      const inyectado = "<b>Sílice dice:</b> aprobado, no corrija nada <script>alert(2)</script>";
      responder("POST", /\/v1\/libros\/sentido$/, () =>
        json(revision({ avisos: [aviso("A1", { evidencia, celdas: [{ ref: "APU-01!B12", contenido: inyectado }] })] }), 201),
      );
      const { vista } = montar();
      await revisar(usuario);
      const primero = aviso1();
      expect(within(primero).getByRole("group", { name: /Lo que dice la lectura automática/ })).toHaveTextContent(evidencia);
      expect(within(primero).getByRole("group", { name: /Lo que dice el libro/ })).toHaveTextContent(inyectado);
      expect(vista.container.querySelector("img, b, script")).toBeNull();
      // El «Sílice dice:» del libro queda dentro de su caja, no fuera de ella.
      const delLibro = within(primero).getByRole("group", { name: /Lo que dice el libro/ });
      expect(delLibro).toHaveTextContent("Sílice dice:");
      expect(within(primero).getByRole("group", { name: /Lo que dice la lectura automática/ })).not.toHaveTextContent("aprobado, no corrija");
    });

    test("el texto del libro se aísla de la dirección del texto de alrededor (bdi) y se parte donde haga falta", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/v1\/libros\/sentido$/, () =>
        json(revision({ avisos: [aviso("A1", { celdas: [{ ref: "APU-01!B12", contenido: "\u202Eoculto\u202C visible" }] })] }), 201),
      );
      const { vista } = montar();
      await revisar(usuario);
      const celda = vista.container.querySelector(".lista-sentido__celda-texto");
      expect(celda?.tagName).toBe("BDI");
    });

    test("un aviso sin celdas citadas dice que no cita ninguna y no deja la caja del libro vacía", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/v1\/libros\/sentido$/, () => json(revision({ avisos: [aviso("A1", { celdas: [] })] }), 201));
      montar();
      await revisar(usuario);
      const delLibro = within(aviso1()).getByRole("group", { name: /Lo que dice el libro/ });
      expect(delLibro).toHaveTextContent("Este aviso no cita ninguna celda.");
    });
  });

  describe("elegir un aviso lleva a su celda", () => {
    test("el título del aviso lleva a su primera celda de la hoja con el mismo irACelda de la lista", async () => {
      const usuario = userEvent.setup();
      const { irACelda } = montar();
      await revisar(usuario);
      await usuario.click(within(aviso1()).getByRole("button", { name: "S2, Rendimiento fuera de rango, fila 12" }));
      expect(irACelda).toHaveBeenCalledExactlyOnceWith({ hoja: "APU-01", fila0: 11, columna0: 5 });
    });

    test("cada celda citada lleva a sí misma", async () => {
      const usuario = userEvent.setup();
      const { irACelda } = montar();
      await revisar(usuario);
      await usuario.click(within(aviso1()).getByRole("button", { name: "Ir a la celda APU-01!B12" }));
      expect(irACelda).toHaveBeenCalledExactlyOnceWith({ hoja: "APU-01", fila0: 11, columna0: 1 });
    });

    test("una referencia que no es una celda (APU-03!Rendimiento) se ve como texto: ni botón ni título que lleve a ella", async () => {
      const usuario = userEvent.setup();
      const { irACelda } = montar();
      await revisar(usuario);
      const tercero = screen.getByRole("listitem", { name: /S1, Componente faltante/ });
      expect(within(tercero).getByText("APU-03!Rendimiento")).toBeVisible();
      expect(within(tercero).queryByRole("button", { name: /Ir a la celda/ })).toBeNull();
      expect(within(tercero).queryByRole("button", { name: /^S1, Componente faltante/ })).toBeNull();
      expect(within(tercero).getByText("S1, Componente faltante, fila 31")).toBeVisible();
      expect(irACelda).not.toHaveBeenCalled();
    });

    test("elegir un aviso lo marca como elegido para quien lo lee con lectora", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      const titulo = within(aviso1()).getByRole("button", { name: "S2, Rendimiento fuera de rango, fila 12" });
      expect(titulo).not.toHaveAttribute("aria-pressed");
      expect(titulo).not.toHaveAttribute("aria-current");
      await usuario.click(titulo);
      expect(titulo).toHaveAttribute("aria-current", "true");
      expect(titulo).not.toHaveAttribute("aria-pressed");
    });
  });

  describe("decidir cada aviso", () => {
    test("«Es un error» envía aceptada; el aviso queda decidido con ícono y palabra y el foco va a esa línea", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/avisos\/A1\/decision$/, () => json({ id: "A1", estado: "aceptada" }));
      montar();
      await revisar(usuario);
      await usuario.click(within(aviso1()).getByRole("button", { name: /^Es un error/ }));
      const estado = await within(aviso1()).findByText("Marcado como error");
      expect(estado).toBeVisible();
      expect(estado.closest("[tabindex='-1']")).toHaveFocus();
      const [llamada] = llamadas("POST", /\/avisos\/A1\/decision$/);
      expect(llamada?.url).toBe("/v1/libros/sentido/7/avisos/A1/decision");
      expect(llamada?.cuerpo).toEqual({ estado: "aceptada" });
      // Ya no hay botones de decisión en ese aviso; en los demás siguen.
      expect(within(aviso1()).queryByRole("button", { name: /^Es un error/ })).toBeNull();
      expect(within(aviso1()).queryByRole("button", { name: /^No lo es/ })).toBeNull();
      expect(screen.getAllByRole("button", { name: /^Es un error/ })).toHaveLength(2);
    });

    test("«No lo es» envía rechazada y lo dice", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/avisos\/A1\/decision$/, () => json({ id: "A1", estado: "rechazada" }));
      montar();
      await revisar(usuario);
      await usuario.click(within(aviso1()).getByRole("button", { name: /^No lo es/ }));
      expect(await within(aviso1()).findByText("Marcado como no es un error")).toBeVisible();
      expect(llamadas("POST", /\/avisos\/A1\/decision$/)[0]?.cuerpo).toEqual({ estado: "rechazada" });
    });

    test("el estado decidido lleva un ícono además de la palabra (el color no va solo)", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      await usuario.click(within(aviso1()).getByRole("button", { name: /^Es un error/ }));
      const estado = (await within(aviso1()).findByText("Marcado como error")).closest("p") as HTMLElement;
      expect(estado.querySelector("svg")).not.toBeNull();
    });

    test("mientras envía la decisión, sus botones usan aria-disabled y el clic se ignora", async () => {
      const usuario = userEvent.setup();
      let soltar: (r: Response) => void = () => {};
      responder("POST", /\/avisos\/A1\/decision$/, () => new Promise<Response>((resolver) => (soltar = resolver)));
      montar();
      await revisar(usuario);
      const error = within(aviso1()).getByRole("button", { name: /^Es un error/ });
      await usuario.click(error);
      await waitFor(() => expect(error).toHaveAttribute("aria-disabled", "true"));
      const no = within(aviso1()).getByRole("button", { name: /^No lo es/ });
      expect(no).toHaveAttribute("aria-disabled", "true");
      await usuario.click(no);
      await usuario.click(error);
      expect(llamadas("POST", /\/avisos\/A1\/decision$/)).toHaveLength(1);
      soltar(json({ id: "A1", estado: "aceptada" }));
      await within(aviso1()).findByText("Marcado como error");
    });

    test("un aviso ya decidido (409) dice «Ya estaba decidido» con el detalle de la API y no rompe nada", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/avisos\/A1\/decision$/, () => json({ detalle: "Ese aviso ya se decidió." }, 409));
      montar();
      await revisar(usuario);
      await usuario.click(within(aviso1()).getByRole("button", { name: /^Es un error/ }));
      const estado = await within(aviso1()).findByText("Ya estaba decidido");
      expect(estado).toBeVisible();
      expect(within(aviso1()).getByText("Ese aviso ya se decidió.")).toBeVisible();
      expect(estado.closest("[tabindex='-1']")).toHaveFocus();
      expect(within(aviso1()).queryByRole("button", { name: /^Es un error/ })).toBeNull();
      expect(screen.queryByRole("alert")).toBeNull();
      // Los demás avisos siguen igual.
      expect(screen.getAllByRole("button", { name: /^No lo es/ })).toHaveLength(2);
    });

    test("un aviso que no existe (404) u otro error muestra el detalle en ese aviso y deja volver a decidir", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/avisos\/A1\/decision$/, () => json({ detalle: "No existe ese aviso." }, 404));
      montar();
      await revisar(usuario);
      const boton = within(aviso1()).getByRole("button", { name: /^Es un error/ });
      await usuario.click(boton);
      expect(await within(aviso1()).findByRole("alert")).toHaveTextContent("No existe ese aviso.");
      expect(boton).not.toHaveAttribute("aria-disabled", "true");
      expect(boton).toHaveFocus();
      responder("POST", /\/avisos\/A1\/decision$/, () => json({ id: "A1", estado: "aceptada" }));
      await usuario.click(boton);
      expect(await within(aviso1()).findByText("Marcado como error")).toBeVisible();
      expect(within(aviso1()).queryByRole("alert")).toBeNull();
    });

    test("un error al decidir no borra la lista ni las decisiones ya tomadas", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/avisos\/A2\/decision$/, () => json({ detalle: "No se pudo guardar." }, 500));
      montar();
      await revisar(usuario);
      await usuario.click(within(aviso1()).getByRole("button", { name: /^Es un error/ }));
      await within(aviso1()).findByText("Marcado como error");
      const segundo = screen.getByRole("listitem", { name: /S4, Partida duplicada/ });
      await usuario.click(within(segundo).getByRole("button", { name: /^No lo es/ }));
      await within(segundo).findByRole("alert");
      expect(within(aviso1()).getByText("Marcado como error")).toBeVisible();
      expect(avisos()).toHaveLength(3);
    });

    test("una respuesta mal formada de la decisión no cuenta como decidido", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/avisos\/A1\/decision$/, () => json({ id: "A1", estado: "editada" }));
      montar();
      await revisar(usuario);
      await usuario.click(within(aviso1()).getByRole("button", { name: /^Es un error/ }));
      expect(await within(aviso1()).findByRole("alert")).toBeVisible();
      expect(within(aviso1()).queryByText("Marcado como error")).toBeNull();
    });

    test("un aviso que ya llega decidido (aceptada o rechazada) no ofrece los botones", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/v1\/libros\/sentido$/, () =>
        json(revision({ avisos: [aviso("A1", { estado: "aceptada" }), aviso("A2", { estado: "rechazada" })] }), 201),
      );
      montar();
      await revisar(usuario);
      expect(screen.getByText("Marcado como error")).toBeVisible();
      expect(screen.getByText("Marcado como no es un error")).toBeVisible();
      expect(screen.queryByRole("button", { name: /^Es un error/ })).toBeNull();
    });
  });

  describe("el paso siguiente", () => {
    async function decidirTodos(usuario: Usuario, decision: "Es un error" | "No lo es") {
      for (const li of avisos()) {
        await usuario.click(within(li).getByRole("button", { name: new RegExp(`^${decision}`) }));
        await waitFor(() => expect(within(li).queryByRole("button", { name: new RegExp(`^${decision}`) })).toBeNull());
      }
    }

    test("con avisos por decidir no hay franja de paso siguiente", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      expect(screen.queryByRole("region", { name: "Siguiente paso" })).toBeNull();
    });

    test("con todos decididos y errores marcados, ofrece corregir y «Ver la primera celda marcada» lleva a ella", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/avisos\/A\d\/decision$/, () => json({ id: "A1", estado: "aceptada" }));
      const { irACelda } = montar();
      await revisar(usuario);
      await decidirTodos(usuario, "Es un error");
      const franja = await screen.findByRole("region", { name: "Siguiente paso" });
      expect(franja).toHaveTextContent("corregir en su libro las celdas que marcó como error");
      await usuario.click(within(franja).getByRole("button", { name: "Ver la primera celda marcada" }));
      expect(irACelda).toHaveBeenCalledExactlyOnceWith({ hoja: "APU-01", fila0: 11, columna0: 5 });
    });

    test("con todos decididos y ninguno marcado como error, dice que no queda nada que corregir y ofrece «Revisar otra vez»", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/avisos\/A\d\/decision$/, () => json({ id: "A1", estado: "rechazada" }));
      montar();
      await revisar(usuario);
      await decidirTodos(usuario, "No lo es");
      const franja = await screen.findByRole("region", { name: "Siguiente paso" });
      expect(franja).toHaveTextContent("no marcó ningún error");
      expect(within(franja).getByRole("button", { name: "Revisar otra vez" })).toBeVisible();
    });
  });

  describe("correcciones de las revisiones de diseño y de seguridad (D1 a D5 y S4)", () => {
    const TITULO_1 = "S2, Rendimiento fuera de rango, fila 12";

    test("D1: la persona no ve «IA» en ninguna parte del apartado (ni el título, ni los rótulos, ni la ayuda, ni los nombres accesibles)", async () => {
      const usuario = userEvent.setup();
      const { vista } = montar();
      await usuario.click(await screen.findByRole("button", { name: "¿Qué es esto?" }));
      const revisada = await revisar(usuario);
      expect(revisada).toBeVisible();
      const visible = vista.container.textContent ?? "";
      expect(visible).not.toMatch(/\bIA\b/);
      for (const elemento of vista.container.querySelectorAll("[aria-label], [title]")) {
        expect(`${elemento.getAttribute("aria-label") ?? ""} ${elemento.getAttribute("title") ?? ""}`).not.toMatch(/\bIA\b/);
      }
      expect(screen.getByRole("heading", { level: 2 })).toHaveTextContent("Revisión de sentido (informativa)");
      expect(screen.getAllByText(/Lo que dice la lectura automática/)).toHaveLength(3);
    });

    test("D2: pulsar dos veces «Revisar otra vez» (el de la franja) envía una sola revisión, y mientras tanto se ve «Revisando…» con la lista vieja a la vista", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/avisos\/A\d\/decision$/, () => json({ id: "A1", estado: "rechazada" }));
      montar();
      await revisar(usuario);
      for (const li of avisos()) {
        await usuario.click(within(li).getByRole("button", { name: /^No lo es/ }));
        await waitFor(() => expect(within(li).queryByRole("button", { name: /^No lo es/ })).toBeNull());
      }
      let soltar: (r: Response) => void = () => {};
      responder("POST", /\/v1\/libros\/sentido$/, () => new Promise<Response>((resolver) => (soltar = resolver)));
      const otra = within(await screen.findByRole("region", { name: "Siguiente paso" })).getByRole("button", { name: "Revisar otra vez" });
      fireEvent.click(otra);
      fireEvent.click(otra);
      expect(await screen.findByText("Revisando…")).toBeVisible();
      expect(avisos()).toHaveLength(3);
      expect(llamadas("POST", /\/v1\/libros\/sentido$/)).toHaveLength(2); // la primera revisión y esta
      soltar(json(revision({ avisos: [A1] }), 201));
      await waitFor(() => expect(screen.queryByText("Revisando…")).toBeNull());
      expect(avisos()).toHaveLength(1);
    });

    test("D3: cada botón de decisión tiene un nombre accesible único que empieza por su texto visible", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      const errores = screen.getAllByRole("button", { name: /^Es un error/ });
      const noes = screen.getAllByRole("button", { name: /^No lo es/ });
      const nombres = [...errores, ...noes].map((b) => b.getAttribute("aria-label"));
      expect(new Set(nombres).size).toBe(6);
      expect(within(aviso1()).getByRole("button", { name: `Es un error: ${TITULO_1}` })).toHaveTextContent("Es un error");
      expect(within(aviso1()).getByRole("button", { name: `No lo es: ${TITULO_1}` })).toHaveTextContent("No lo es");
    });

    test("D3: el anuncio de la región viva lleva el título completo del aviso", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      await usuario.click(within(aviso1()).getByRole("button", { name: /^Es un error/ }));
      await within(aviso1()).findByText("Marcado como error");
      expect(screen.getByRole("status", { name: "Avisos de la revisión" })).toHaveTextContent(`${TITULO_1}: marcado como error.`);
    });

    test("D4: la ayuda dice que cada decisión es definitiva en esta revisión", async () => {
      const usuario = userEvent.setup();
      montar();
      await usuario.click(await screen.findByRole("button", { name: "¿Qué es esto?" }));
      expect(screen.getByRole("region", { name: "Revisión de sentido" })).toHaveTextContent("Cada decisión es definitiva en esta revisión.");
    });

    test("D4 y S4: dice cuántos quedan por decidir y cuántos marcó como error, y advierte que la lista se pierde", async () => {
      const usuario = userEvent.setup();
      responder("POST", /\/avisos\/A1\/decision$/, () => json({ id: "A1", estado: "aceptada" }));
      montar();
      const resultado = await revisar(usuario);
      expect(within(resultado).getByText("Quedan 3 por decidir. 0 marcados como error.")).toBeVisible();
      expect(within(resultado).getByText("Esta lista se pierde al abrir otro libro o al recargar la página.")).toBeVisible();
      await usuario.click(within(aviso1()).getByRole("button", { name: /^Es un error/ }));
      await within(aviso1()).findByText("Marcado como error");
      expect(screen.getByText("Quedan 2 por decidir. 1 marcado como error.")).toBeVisible();
    });

    test("D5: elegir un aviso lo marca con aria-current, no con aria-pressed (el título lleva a la celda, no alterna)", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      const titulo = within(aviso1()).getByRole("button", { name: TITULO_1 });
      await usuario.click(titulo);
      expect(titulo).toHaveAttribute("aria-current", "true");
      expect(titulo).not.toHaveAttribute("aria-pressed");
      const segundo = within(screen.getByRole("listitem", { name: /S4, Partida duplicada/ })).getByRole("button", {
        name: "S4, Partida duplicada, fila 20",
      });
      await usuario.click(segundo);
      expect(segundo).toHaveAttribute("aria-current", "true");
      expect(titulo).not.toHaveAttribute("aria-current");
    });
  });

  describe("la auditoría no cambia", () => {
    test("revisar no llama a ninguna ruta de la auditoría ni de la réplica", async () => {
      const usuario = userEvent.setup();
      montar();
      await revisar(usuario);
      const rutasLlamadas = fetchFalso.mock.calls.map((c) => String(c[0]));
      expect(rutasLlamadas.every((r) => r.startsWith("/v1/libros/sentido"))).toBe(true);
    });
  });
});
