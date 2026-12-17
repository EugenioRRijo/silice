import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { fijarCsrf } from "../../api/cliente";
import type { SesionRespuesta } from "../../api/tipos";
import { ContextoAplicacion } from "../../shell/contexto";
import type { Aplicacion } from "../../shell/contexto";
import { olvidarFormularios } from "../../shell/sucio";
import { LeerCotizacion } from "./LeerCotizacion";
import { hoyIso } from "./logica";

// «Leer cotización» (capacidad A, T10; ficha: docs/planes/2026-12-13-ficha-leer-cotizacion.md). Las respuestas son las del
// contrato de T9 (`api/rutas/cotizaciones.py`: precios como texto con punto), simuladas; proveedores, insumos y cifras
// ficticios, con oráculos escritos a mano. Con D2 = «No» la lectura automática no tiene proveedor: el camino real es teclear.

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

const TOPES = { bytes: 10485760, paginas: 5, caracteres: 20000, lineas: 60 };

const DISPONIBLE = {
  disponible: true,
  categoria: null,
  motivo: "",
  proveedor: "ollama",
  modelo: "modelo-local-ficticio",
  envia_fuera_del_equipo: false,
  destino: "este equipo",
  formatos: ["texto", "pdf", "png", "jpeg"],
  topes: TOPES,
};

const SIN_IA = {
  disponible: false,
  categoria: "no_autorizado",
  motivo: "La empresa no autorizo que sus cotizaciones salgan del equipo.",
  proveedor: null,
  modelo: null,
  envia_fuera_del_equipo: null,
  destino: null,
  formatos: ["texto", "pdf"],
  topes: TOPES,
};

const INSUMOS = [
  { codigo: "CEM-GRIS", descripcion: "Cemento gris ficticio, saco de 42,5 kg", tipo: "material", unidad: "saco", precio_vigente: "18.00" },
  { codigo: "ARE-LAV", descripcion: "Arena lavada ficticia", tipo: "material", unidad: "m3", precio_vigente: "25.00" },
];

function propuesta(id: string, extra: Record<string, unknown> = {}) {
  return {
    id,
    estado: "pendiente",
    insumo: "Cemento gris 42,5 kg",
    // Por omisión coincide con la unidad del insumo CEM-GRIS («saco»); los casos de otra unidad usan `conUnidadKg()`.
    unidad: "saco",
    precio: "1250.00",
    moneda: "Bs",
    tasa_declarada: null,
    fecha: "2026-12-10",
    validez_dias: 15,
    proveedor: "Ferretería Demo, C.A.",
    iva_incluido: false,
    flete_aparte: true,
    condiciones: "pago de contado",
    cita: { fragmento: "Cemento gris 42,5 kg: Bs 1.250,00 c/u", fragmento_moneda: null, fragmento_tasa: null },
    aviso_de_tasa: null,
    ...extra,
  };
}

function lectura(extra: Record<string, unknown> = {}) {
  return {
    sesion_id: 9,
    estado: "completa",
    motivo: "fin_del_modelo",
    mensaje: "Lectura terminada.",
    propuestas: [propuesta("P1"), propuesta("P2", { insumo: "Arena lavada", unidad: "m3", precio: "30.50", cita: { fragmento: "Arena lavada m3 a 30,50 Bs", fragmento_moneda: null, fragmento_tasa: null } })],
    rechazos: [{ insumo: "Cabilla", precio: "12,50", fragmento: "Cabilla 1/2 a 12,50 o menos", causa: "precio_no_literal", motivo: "El precio no aparece tal cual en la cotización." }],
    ilegibles: [{ fragmento: "Mezcladora: precio a convenir", motivo: "El precio no es un número." }],
    rechazo_de_la_lectura: null,
    segundos: 4,
    ...extra,
  };
}

type Respuesta = Response | (() => Response);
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

function montar() {
  const alTeclear = vi.fn();
  const alVerEstudio = vi.fn();
  const valor: Aplicacion = {
    sesion: SESION,
    proyecto: null,
    caso: { nombre: "clinica", ruta_relativa: "data/clinica.db" },
    recargarProyectos: vi.fn(),
    alExpirar: vi.fn(),
  };
  render(
    <ContextoAplicacion.Provider value={valor}>
      <LeerCotizacion alTeclear={alTeclear} alVerEstudio={alVerEstudio} />
    </ContextoAplicacion.Provider>,
  );
  return { alTeclear, alVerEstudio, alExpirar: valor.alExpirar };
}

type Usuario = ReturnType<typeof userEvent.setup>;

async function pegarYLeer(u: Usuario, texto = "Cemento gris 42,5 kg: Bs 1.250,00 c/u") {
  const campo = await screen.findByRole("textbox", { name: "Texto de la cotización" });
  await u.click(campo);
  await u.paste(texto);
  await u.click(screen.getByRole("button", { name: "Leer la cotización" }));
}

const linea = (n: number) => screen.getByRole("listitem", { name: new RegExp(`^Línea ${n}:`) });

// La cotización dice «kg» y el insumo CEM-GRIS se mide en «saco»: las dos unidades se conocen y no coinciden.
function conUnidadKg() {
  responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () => json(lectura({ propuestas: [propuesta("P1", { unidad: "kg" })] }), 201));
}

const PIDE_CONFIRMAR = "Entiendo que el precio entra sin convertir";
// La fecha que se escribe en la línea cuando la cotización no la trae (la de «Editar» se llama «Fecha»).
const FECHA_DE_LA_LINEA = /^Fecha de la cotización/;

async function elegirInsumo(u: Usuario, n: number, busqueda: string, opcion: RegExp) {
  await u.type(screen.getByRole("combobox", { name: `Su insumo para la línea ${n}` }), busqueda);
  await u.click(await screen.findByRole("option", { name: opcion }));
}

describe("Leer cotización", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchFalso);
    fetchFalso.mockReset();
    fijarCsrf("tok");
    rutas = [];
    responder("GET", /^\/v1\/cotizaciones\/lectura\/disponible$/, () => json(DISPONIBLE));
    responder("GET", /^\/insumos$/, () => json(INSUMOS));
    responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () => json(lectura(), 201));
    fetchFalso.mockImplementation(async (url, init) => {
      const metodo = init?.method ?? "GET";
      const ruta = rutas.find((r) => r.metodo === metodo && r.ruta.test(String(url)));
      if (!ruta) return json({ detail: `Ruta no simulada: ${metodo} ${String(url)}` }, 404);
      return typeof ruta.respuesta === "function" ? ruta.respuesta() : ruta.respuesta;
    });
  });
  afterEach(() => {
    olvidarFormularios();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  describe("sin lectura automática (D2 = «No»): se explica y se puede teclear", () => {
    beforeEach(() => responder("GET", /^\/v1\/cotizaciones\/lectura\/disponible$/, () => json(SIN_IA)));

    test("el botón dice por qué no lee y «Teclear la observación» lleva a teclear", async () => {
      const u = userEvent.setup();
      const { alTeclear } = montar();
      await screen.findByText(
        "La empresa no autorizó enviar sus cotizaciones fuera de este equipo, y Sílice todavía no puede leerlas aquí. Teclee la observación.",
      );
      const leer = screen.getByRole("button", { name: "Leer la cotización" });
      expect(leer).toHaveAttribute("aria-disabled", "true");
      await u.click(leer);
      expect(leer).toHaveAttribute("aria-expanded", "true");
      expect(llamadas("POST", /lecturas$/)).toHaveLength(0);
      await u.click(screen.getByRole("button", { name: "Teclear la observación" }));
      expect(alTeclear).toHaveBeenCalledTimes(1);
    });

    test("no pinta un formulario que no puede usarse ni un error: la pantalla no queda rota", async () => {
      montar();
      await screen.findByText(/no autorizó/);
      expect(screen.queryByRole("textbox", { name: "Texto de la cotización" })).toBeNull();
      expect(screen.queryByRole("alert")).toBeNull();
      expect(screen.getByRole("heading", { level: 2, name: "Leer cotización" })).toBeInTheDocument();
    });

    test("la causa cambia según la categoría (asistente apagado)", async () => {
      responder("GET", /^\/v1\/cotizaciones\/lectura\/disponible$/, () => json({ ...SIN_IA, categoria: "apagado" }));
      montar();
      expect(await screen.findByText(/La lectura de cotizaciones está apagada/)).toBeInTheDocument();
    });

    test("solo hay un botón principal: «Teclear la observación»", async () => {
      montar();
      await screen.findByText(/no autorizó/);
      const principal = screen.getAllByRole("button").filter((b) => b.className.includes("cds--btn--primary"));
      expect(principal.map((b) => b.textContent)).toEqual(["Teclear la observación"]);
    });
  });

  test("mientras pregunta si hay lectura, lo dice sin pintar nada que falle", async () => {
    responder("GET", /^\/v1\/cotizaciones\/lectura\/disponible$/, () => new Promise<Response>(() => {}) as unknown as Response);
    montar();
    expect(await screen.findByText("Revisando si Sílice puede leer cotizaciones…")).toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "Texto de la cotización" })).toBeNull();
  });

  test("si la pregunta falla, dice el error y deja teclear", async () => {
    responder("GET", /^\/v1\/cotizaciones\/lectura\/disponible$/, () => json({ detail: "No se pudo consultar." }, 500));
    const u = userEvent.setup();
    const { alTeclear } = montar();
    expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo consultar.");
    await u.click(screen.getByRole("button", { name: "Teclear la observación" }));
    expect(alTeclear).toHaveBeenCalledTimes(1);
  });

  describe("la entrada", () => {
    test("dice a dónde va el documento antes de enviarlo y cuánto cabe, con punto de miles", async () => {
      montar();
      await screen.findByRole("textbox", { name: "Texto de la cotización" });
      expect(screen.getByText("La cotización se lee en este equipo y no sale de él.")).toBeInTheDocument();
      expect(screen.getByText("Hasta 20.000 caracteres.")).toBeInTheDocument();
    });

    test("si el servicio está fuera del equipo, lo dice", async () => {
      responder("GET", /^\/v1\/cotizaciones\/lectura\/disponible$/, () =>
        json({ ...DISPONIBLE, destino: "Servicio Ficticio de IA", envia_fuera_del_equipo: true }),
      );
      montar();
      expect(await screen.findByText("La cotización se envía a Servicio Ficticio de IA y sale de este equipo.")).toBeInTheDocument();
    });

    test("dos entradas excluyentes: pegar el texto (por omisión) o subir un archivo", async () => {
      const u = userEvent.setup();
      montar();
      const pegar = await screen.findByRole("radio", { name: "Pegar el texto" });
      const subir = screen.getByRole("radio", { name: "Subir un archivo (PDF, PNG o JPEG)" });
      expect(pegar).toBeChecked();
      await u.click(subir);
      expect(subir).toBeChecked();
      expect(screen.queryByRole("textbox", { name: "Texto de la cotización" })).toBeNull();
      expect(screen.getByRole("button", { name: /Suelte aquí la cotización/ })).toBeInTheDocument();
    });

    test("«Leer la cotización» no se deshabilita: sin texto dice qué falta, lleva el foco al campo y no envía", async () => {
      const u = userEvent.setup();
      montar();
      const campo = await screen.findByRole("textbox", { name: "Texto de la cotización" });
      await u.click(screen.getByRole("button", { name: "Leer la cotización" }));
      expect(screen.getByText("Pegue el texto de la cotización o suba un archivo.")).toBeInTheDocument();
      expect(campo).toHaveFocus();
      expect(campo).toHaveAttribute("aria-invalid", "true");
      expect(llamadas("POST", /lecturas$/)).toHaveLength(0);
    });

    test("pegar el texto lo envía como `texto` y muestra la lectura con su frase de respuesta", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      expect(await screen.findByRole("heading", { level: 3, name: "Líneas leídas" })).toBeInTheDocument();
      const [pedido] = llamadas("POST", /lecturas$/);
      expect((pedido!.cuerpo as FormData).get("texto")).toBe("Cemento gris 42,5 kg: Bs 1.250,00 c/u");
      expect((pedido!.cuerpo as FormData).get("archivo")).toBeNull();
      expect(screen.getByText("Sílice leyó 2 líneas; revise cada una y elija su insumo: ninguna se anota sola.")).toBeInTheDocument();
    });

    test("subir un archivo lo envía como `archivo`", async () => {
      const u = userEvent.setup();
      montar();
      await u.click(await screen.findByRole("radio", { name: /Subir un archivo/ }));
      const archivo = new File(["%PDF-1.4 ficticio"], "cotizacion.pdf", { type: "application/pdf" });
      await u.upload(document.querySelector('input[type="file"]') as HTMLInputElement, archivo);
      expect(await screen.findByText("cotizacion.pdf")).toBeInTheDocument();
      await u.click(screen.getByRole("button", { name: "Leer la cotización" }));
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      expect((llamadas("POST", /lecturas$/)[0]!.cuerpo as FormData).get("archivo")).toBe(archivo);
    });

    test("con una imagen, la muestra junto a las líneas leídas", async () => {
      const crearUrl = vi.fn(() => "blob:imagen-falsa");
      Object.defineProperty(URL, "createObjectURL", { value: crearUrl, configurable: true });
      Object.defineProperty(URL, "revokeObjectURL", { value: vi.fn(), configurable: true });
      const u = userEvent.setup();
      montar();
      await u.click(await screen.findByRole("radio", { name: /Subir un archivo/ }));
      await u.upload(document.querySelector('input[type="file"]') as HTMLInputElement, new File(["x"], "foto.png", { type: "image/png" }));
      await u.click(screen.getByRole("button", { name: "Leer la cotización" }));
      const imagen = await screen.findByRole("img", { name: "La cotización que se envió, para comparar con lo que se leyó" });
      expect(imagen).toHaveAttribute("src", "blob:imagen-falsa");
    });
  });

  describe("cada línea pide el insumo", () => {
    test("«Aceptar» sin insumo dice qué falta, lleva el foco al campo y no envía nada", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await u.click(within(linea(1)).getByRole("button", { name: /^Aceptar/ }));
      expect(within(linea(1)).getByText("Elija el insumo de su carpeta para esta línea.")).toBeInTheDocument();
      expect(screen.getByRole("combobox", { name: "Su insumo para la línea 1" })).toHaveFocus();
      expect(llamadas("POST", /aceptar$/)).toHaveLength(0);
    });

    test("«Editar» y luego aceptar sin insumo tampoco envía", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await u.click(within(linea(1)).getByRole("button", { name: /^Editar/ }));
      await u.click(within(linea(1)).getByRole("button", { name: "Aceptar con estos cambios" }));
      expect(within(linea(1)).getByText("Elija el insumo de su carpeta para esta línea.")).toBeInTheDocument();
      expect(llamadas("POST", /aceptar$/)).toHaveLength(0);
    });

    test("el modelo no elige: el campo del insumo arranca vacío y dice lo que leyó la cotización", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      expect(screen.getByRole("combobox", { name: "Su insumo para la línea 1" })).toHaveValue("");
      expect(screen.getByText(/La cotización dice «Cemento gris 42,5 kg»/)).toBeInTheDocument();
    });
  });

  describe("lo que se lee de cada línea", () => {
    test("el fragmento con el precio resaltado y lo leído en es-VE", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      const fila = within(linea(1));
      const marca = fila.getByText("1.250,00");
      expect(marca.tagName).toBe("MARK");
      expect(fila.getByText(/Cemento gris 42,5 kg: Bs/)).toBeInTheDocument();
      expect(fila.getByText("1.250,00 Bs")).toBeInTheDocument(); // el precio leído
      expect(fila.getByText("10/12/2026")).toBeInTheDocument();
      expect(fila.getByText("Ferretería Demo, C.A.")).toBeInTheDocument();
      expect(fila.getByText("15 días")).toBeInTheDocument();
      expect(fila.getByText("IVA no incluido")).toBeInTheDocument();
      expect(fila.getByText("Flete aparte")).toBeInTheDocument();
      expect(fila.getByText("pago de contado")).toBeInTheDocument();
      expect(linea(1)).not.toHaveTextContent("1250.00");
    });

    test("el aviso de la tasa se ve y no bloquea la decisión", async () => {
      const aviso = "La cotización declara 40,00 Bs/USD; la del BCV del 10/12/2026 es 36,50. Sílice usa la del BCV.";
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () =>
        json(lectura({ propuestas: [propuesta("P1", { moneda: "USD", precio: "10.00", tasa_declarada: "40.00", aviso_de_tasa: aviso })], rechazos: [], ilegibles: [] }), 201),
      );
      responder("POST", /\/aceptar$/, () => json({ observacion_id: 5, estado: "aceptada", aviso_de_tasa: aviso }, 201));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      expect(await screen.findByText(aviso)).toBeInTheDocument();
      expect(within(linea(1)).getByText("40,00 Bs por USD")).toBeInTheDocument();
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      await u.click(within(linea(1)).getByRole("button", { name: /^Aceptar/ }));
      expect(await within(linea(1)).findByText(/Observación n\.º 5 anotada/)).toBeInTheDocument();
      expect(llamadas("POST", /aceptar$/)).toHaveLength(1);
    });
  });

  describe("la unidad del insumo junto a la de la propuesta", () => {
    test("antes de elegir dice la de la cotización; al elegir uno con otra unidad, avisa que entra sin convertir", async () => {
      conUnidadKg();
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      expect(within(linea(1)).getByText("Unidad de la cotización: kg. Al elegir el insumo verá la suya.")).toBeInTheDocument();
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      const aviso = await within(linea(1)).findByText(
        "La cotización dice «kg» y su insumo se mide en «saco»: el precio entra sin convertir. Revise antes de aceptar.",
      );
      // El color no va solo: el aviso tiene el ícono con su nombre y, como cambia al elegir, vive en una región que se anuncia.
      expect(aviso.closest("[role='status']")).not.toBeNull();
      expect(within(linea(1)).getByText("Advertencia:")).toBeInTheDocument();
    });

    test("sin advertencia el párrafo de unidades no es una región viva: nada se anuncia dos veces (H4)", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      // (el buscador del insumo trae su propia región viva: se mira el párrafo de unidades, no toda la línea)
      const antes = within(linea(1)).getByText(/Unidad de la cotización: saco/);
      expect(antes.closest("p")).not.toHaveAttribute("role");
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      const despues = await within(linea(1)).findByText(/igual en la cotización y en su insumo/);
      expect(despues.closest("p")).not.toHaveAttribute("role");
    });

    test("con la misma unidad no hay advertencia", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 2, "arena", /Arena lavada ficticia/);
      expect(await within(linea(2)).findByText("Unidad: m³, igual en la cotización y en su insumo.")).toBeInTheDocument();
      expect(within(linea(2)).queryByText("Advertencia:")).toBeNull();
    });

    // H1 (a), supuesto S2 resuelto el 2026-12-13: con otra unidad, «Aceptar» no anota a ciegas; pide confirmar en la misma línea.
    test("con otra unidad «Aceptar» no anota: pide confirmar en la línea, con el foco, y solo al confirmar envía el precio leído", async () => {
      conUnidadKg();
      responder("POST", /\/aceptar$/, () => json({ observacion_id: 8, estado: "aceptada", aviso_de_tasa: null }, 201));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      await u.click(within(linea(1)).getByRole("button", { name: /^Aceptar/ }));
      const confirmar = within(linea(1)).getByRole("button", { name: PIDE_CONFIRMAR });
      expect(confirmar).toHaveFocus();
      expect(confirmar).toHaveAccessibleDescription(/el precio entra sin convertir/);
      expect(llamadas("POST", /aceptar$/)).toHaveLength(0);
      await u.click(confirmar);
      await within(linea(1)).findByText(/Observación n\.º 8 anotada/);
      expect(llamadas("POST", /aceptar$/)).toHaveLength(1);
      expect((llamadas("POST", /aceptar$/)[0]!.cuerpo as { precio: string }).precio).toBe("1.250,00");
    });

    test("cancelar la confirmación no envía nada y devuelve el foco a «Aceptar»", async () => {
      conUnidadKg();
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      const aceptar = within(linea(1)).getByRole("button", { name: /^Aceptar/ });
      await u.click(aceptar);
      await u.click(within(linea(1)).getByRole("button", { name: "Cancelar" }));
      expect(within(linea(1)).queryByRole("button", { name: PIDE_CONFIRMAR })).toBeNull();
      expect(aceptar).toHaveFocus();
      expect(llamadas("POST", /aceptar$/)).toHaveLength(0);
    });

    test("si se cambia el insumo, la confirmación se retira: lo confirmado era para el otro insumo", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      // La cotización dice «saco»; la arena se mide en «m³».
      await elegirInsumo(u, 1, "arena", /Arena lavada ficticia/);
      await u.click(within(linea(1)).getByRole("button", { name: /^Aceptar/ }));
      within(linea(1)).getByRole("button", { name: PIDE_CONFIRMAR });
      const campo = screen.getByRole("combobox", { name: "Su insumo para la línea 1" });
      await u.clear(campo);
      await u.type(campo, "cemento");
      await u.click(await screen.findByRole("option", { name: /Cemento gris ficticio/ }));
      expect(within(linea(1)).queryByRole("button", { name: PIDE_CONFIRMAR })).toBeNull();
      expect(llamadas("POST", /aceptar$/)).toHaveLength(0);
    });

    test("con la misma unidad no pide confirmar: «Aceptar» anota de una vez", async () => {
      responder("POST", /\/aceptar$/, () => json({ observacion_id: 10, estado: "aceptada", aviso_de_tasa: null }, 201));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      await u.click(within(linea(1)).getByRole("button", { name: /^Aceptar/ }));
      await within(linea(1)).findByText(/Observación n\.º 10 anotada/);
      expect(within(linea(1)).queryByRole("button", { name: PIDE_CONFIRMAR })).toBeNull();
    });
  });

  describe("aceptar, editar y rechazar con las rutas de T9", () => {
    test("aceptar envía el insumo y lo leído (precio con coma, moneda, fecha) y deja ver el estudio del insumo", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas\/9\/propuestas\/P1\/aceptar$/, () =>
        json({ observacion_id: 77, estado: "aceptada", aviso_de_tasa: null }, 201),
      );
      const u = userEvent.setup();
      const { alVerEstudio } = montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      await u.click(within(linea(1)).getByRole("button", { name: /^Aceptar/ }));
      const siguiente = await within(linea(1)).findByRole("button", { name: "Ver el estudio de Cemento gris ficticio, saco de 42,5 kg" });
      expect(llamadas("POST", /P1\/aceptar$/)[0]!.cuerpo).toEqual({
        codigo: "CEM-GRIS",
        precio: "1.250,00",
        moneda: "Bs",
        fecha: "2026-12-10",
        nota: null,
      });
      expect(within(linea(1)).getByText(/Aceptada\. Observación n\.º 77 anotada/)).toBeInTheDocument();
      // El éxito se queda en pantalla y el foco va al paso siguiente.
      expect(siguiente).toHaveFocus();
      await u.click(siguiente);
      expect(alVerEstudio).toHaveBeenCalledWith({ codigo: "CEM-GRIS", descripcion: "Cemento gris ficticio, saco de 42,5 kg" });
    });

    // H1 (b), supuesto S1 resuelto el 2026-12-13: sin fecha en la cotización no se inventa «hoy»: la persona la escribe.
    describe("sin fecha en la cotización", () => {
      beforeEach(() => {
        responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () =>
          json(lectura({ propuestas: [propuesta("P1", { fecha: null })], rechazos: [], ilegibles: [] }), 201),
        );
        responder("POST", /P1\/aceptar$/, () => json({ observacion_id: 3, estado: "aceptada", aviso_de_tasa: null }, 201));
      });

      test("el campo de fecha está abierto en la línea (fuera de «Editar»), vacío y no con la de hoy", async () => {
        const u = userEvent.setup();
        montar();
        await pegarYLeer(u);
        await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
        const campo = within(linea(1)).getByLabelText(FECHA_DE_LA_LINEA);
        expect(campo).toHaveValue("");
        expect(campo).toHaveAttribute("aria-required", "true");
        expect(within(linea(1)).getByText(/La cotización no trae fecha/)).toBeInTheDocument();
        expect(within(linea(1)).queryByRole("button", { name: "Aceptar con estos cambios" })).toBeNull();
      });

      test("sin fecha no se acepta: dice qué falta, lleva el foco al campo y no envía", async () => {
        const u = userEvent.setup();
        montar();
        await pegarYLeer(u);
        await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
        await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
        await u.click(within(linea(1)).getByRole("button", { name: /^Aceptar/ }));
        const campo = within(linea(1)).getByLabelText(FECHA_DE_LA_LINEA);
        expect(within(linea(1)).getByText("Escriba la fecha de la cotización.")).toBeInTheDocument();
        expect(campo).toHaveFocus();
        expect(campo).toHaveAttribute("aria-invalid", "true");
        expect(llamadas("POST", /aceptar$/)).toHaveLength(0);
      });

      test("con la fecha escrita se acepta con esa fecha, nunca con la de hoy", async () => {
        const u = userEvent.setup();
        montar();
        await pegarYLeer(u);
        await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
        await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
        await u.type(within(linea(1)).getByLabelText(FECHA_DE_LA_LINEA), "2026-12-09");
        await u.click(within(linea(1)).getByRole("button", { name: /^Aceptar/ }));
        await within(linea(1)).findByText(/Observación n\.º 3 anotada/);
        expect((llamadas("POST", /P1\/aceptar$/)[0]!.cuerpo as { fecha: string }).fecha).toBe("2026-12-09");
        expect(hoyIso()).not.toBe("2026-12-09");
      });

      test("«Editar» abre el formulario con la fecha vacía (o la ya escrita) y tampoco acepta sin fecha", async () => {
        const u = userEvent.setup();
        montar();
        await pegarYLeer(u);
        await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
        await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
        await u.click(within(linea(1)).getByRole("button", { name: /^Editar/ }));
        const fecha = within(linea(1)).getByLabelText("Fecha");
        expect(fecha).toHaveValue("");
        // La fecha vive en un solo campo a la vez: el de la línea se pliega mientras «Editar» está abierto.
        expect(within(linea(1)).queryByLabelText(FECHA_DE_LA_LINEA)).toBeNull();
        await u.click(within(linea(1)).getByRole("button", { name: "Aceptar con estos cambios" }));
        expect(await within(linea(1)).findByText("Escriba la fecha en que vio el precio.")).toBeInTheDocument();
        expect(fecha).toHaveFocus();
        expect(llamadas("POST", /aceptar$/)).toHaveLength(0);
        await u.type(fecha, "2026-12-08");
        await u.click(within(linea(1)).getByRole("button", { name: "Aceptar con estos cambios" }));
        await within(linea(1)).findByText(/Observación n\.º 3 anotada/);
        expect((llamadas("POST", /P1\/aceptar$/)[0]!.cuerpo as { fecha: string }).fecha).toBe("2026-12-08");
      });
    });

    test("editar abre el formulario de teclear ya lleno (precio con coma) y envía lo cambiado como editada", async () => {
      responder("POST", /P1\/aceptar$/, () => json({ observacion_id: 12, estado: "editada", aviso_de_tasa: null }, 201));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      await u.click(within(linea(1)).getByRole("button", { name: /^Editar/ }));
      const fila = within(linea(1));
      const precio = fila.getByRole("textbox", { name: "Precio (Bs)" });
      expect(precio).toHaveValue("1.250,00");
      expect(fila.getByLabelText("Fecha")).toHaveValue("2026-12-10");
      expect(fila.getByRole("radio", { name: "Bolívares (Bs)" })).toBeChecked();
      await u.clear(precio);
      await u.type(precio, "1.300,50");
      await u.click(fila.getByRole("radio", { name: "Dólares (USD)" }));
      await u.type(fila.getByRole("textbox", { name: "Nota (opcional)" }), "Con descuento");
      await u.click(fila.getByRole("button", { name: "Aceptar con estos cambios" }));
      expect(await fila.findByText(/Editada\. Observación n\.º 12 anotada/)).toBeInTheDocument();
      expect(llamadas("POST", /P1\/aceptar$/)[0]!.cuerpo).toEqual({
        codigo: "CEM-GRIS",
        precio: "1.300,50",
        moneda: "USD",
        fecha: "2026-12-10",
        nota: "Con descuento",
      });
    });

    test("un precio mal escrito en «Editar» se dice en el campo y no envía; lo escrito se queda", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      await u.click(within(linea(1)).getByRole("button", { name: /^Editar/ }));
      const precio = within(linea(1)).getByRole("textbox", { name: "Precio (Bs)" });
      await u.clear(precio);
      await u.type(precio, "12.5");
      await u.click(within(linea(1)).getByRole("button", { name: "Aceptar con estos cambios" }));
      expect(await within(linea(1)).findByText(/Use la coma para los decimales/)).toBeInTheDocument();
      expect(precio).toHaveValue("12.5");
      expect(llamadas("POST", /aceptar$/)).toHaveLength(0);
    });

    test("un rechazo de la API al aceptar (422) se dice con su mensaje y la línea sigue pendiente", async () => {
      responder("POST", /P1\/aceptar$/, () => json({ detail: "La fecha no puede ser posterior a hoy." }, 422));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      await u.click(within(linea(1)).getByRole("button", { name: /^Aceptar/ }));
      expect(await within(linea(1)).findByText("La fecha no puede ser posterior a hoy.")).toBeInTheDocument();
      expect(within(linea(1)).getByRole("button", { name: /^Aceptar/ })).toBeInTheDocument();
    });

    test("rechazar llama a la ruta y deja la línea marcada, sin anotar nada", async () => {
      responder("POST", /P2\/rechazar$/, () => json({ estado: "rechazada" }));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await u.click(within(linea(2)).getByRole("button", { name: /^Rechazar/ }));
      expect(await within(linea(2)).findByText("Rechazada: no se anotó nada.")).toBeInTheDocument();
      expect(llamadas("POST", /P2\/rechazar$/)).toHaveLength(1);
      expect(llamadas("POST", /aceptar$/)).toHaveLength(0);
      expect(within(linea(2)).queryByRole("button", { name: /^Aceptar/ })).toBeNull();
    });

    test("el 409 se muestra como «Ya se decidió», con el estado que quedó, sin romper la pantalla", async () => {
      responder("POST", /P1\/aceptar$/, () => json({ detail: "La propuesta P1 de la lectura de cotización n.º 9 ya está aceptada." }, 409));
      responder("GET", /^\/v1\/cotizaciones\/lecturas\/9$/, () =>
        json(lectura({ propuestas: [propuesta("P1", { estado: "aceptada" }), propuesta("P2")] })),
      );
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      await u.click(within(linea(1)).getByRole("button", { name: /^Aceptar/ }));
      expect(await within(linea(1)).findByText("Ya se decidió")).toBeInTheDocument();
      expect(within(linea(1)).getByText(/quedó aceptada/)).toBeInTheDocument();
      expect(within(linea(1)).queryByRole("button", { name: /^Aceptar/ })).toBeNull();
      // Las demás siguen a mano.
      expect(within(linea(2)).getByRole("button", { name: /^Aceptar/ })).toBeInTheDocument();
    });

    test("un 409 de otra causa (carpeta sin moneda) no se llama «ya se decidió»: dice su mensaje y la línea sigue pendiente", async () => {
      responder("POST", /P1\/aceptar$/, () => json({ detail: "La carpeta no tiene moneda declarada." }, 409));
      responder("GET", /^\/v1\/cotizaciones\/lecturas\/9$/, () => json(lectura()));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      await u.click(within(linea(1)).getByRole("button", { name: /^Aceptar/ }));
      expect(await within(linea(1)).findByText("La carpeta no tiene moneda declarada.")).toBeInTheDocument();
      expect(within(linea(1)).queryByText("Ya se decidió")).toBeNull();
      expect(within(linea(1)).getByRole("button", { name: /^Aceptar/ })).toBeInTheDocument();
    });

    test("el 409 sin poder leer la lectura de nuevo dice el mensaje de la API, sin romper", async () => {
      responder("POST", /P1\/rechazar$/, () => json({ detail: "La propuesta P1 ya se decidió." }, 409));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await u.click(within(linea(1)).getByRole("button", { name: /^Rechazar/ }));
      expect(await within(linea(1)).findByText("La propuesta P1 ya se decidió.")).toBeInTheDocument();
    });
  });

  describe("las líneas rechazadas y las ilegibles ofrecen teclear", () => {
    test("cada una muestra su motivo y su fragmento, y «Teclear esta línea»", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      expect(screen.getByRole("heading", { level: 3, name: "Líneas que Sílice no pudo usar" })).toBeInTheDocument();
      const rechazada = screen.getByRole("listitem", { name: "Línea rechazada 1" });
      expect(within(rechazada).getByText("El precio no aparece tal cual en la cotización.")).toBeInTheDocument();
      expect(within(rechazada).getByText("Cabilla 1/2 a 12,50 o menos")).toBeInTheDocument();
      const ilegible = screen.getByRole("listitem", { name: "Línea ilegible 1" });
      expect(within(ilegible).getByText("El precio no es un número.")).toBeInTheDocument();
      expect(within(ilegible).getByText("Mezcladora: precio a convenir")).toBeInTheDocument();
      expect(within(rechazada).getByRole("button", { name: "Teclear esta línea (rechazada 1)" })).toBeInTheDocument();
      expect(within(ilegible).getByRole("button", { name: "Teclear esta línea (ilegible 1)" })).toBeInTheDocument();
    });

    test("teclear una rechazada abre el formulario ya lleno con lo que escribió el modelo y la anota por la puerta de siempre", async () => {
      responder("POST", /^\/v1\/mercado\/observaciones$/, () => json({ id: 31 }, 201));
      const u = userEvent.setup();
      const { alVerEstudio } = montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      const fila = within(screen.getByRole("listitem", { name: "Línea rechazada 1" }));
      await u.click(fila.getByRole("button", { name: "Teclear esta línea (rechazada 1)" }));
      expect(fila.getByRole("textbox", { name: "Precio" })).toHaveValue("12,50");
      expect(fila.getByRole("combobox", { name: "De dónde sale" })).toHaveValue("cotizacion");
      await u.click(fila.getByRole("radio", { name: "Bolívares (Bs)" }));
      await u.type(fila.getByRole("textbox", { name: "Fuente" }), "Ferretería Demo, C.A.");
      await u.type(fila.getByRole("combobox", { name: "Su insumo para la línea rechazada 1" }), "arena");
      await u.click(await screen.findByRole("option", { name: /Arena lavada ficticia/ }));
      await u.click(fila.getByRole("button", { name: "Anotar observación" }));
      expect(await fila.findByText(/Observación n\.º 31 anotada/)).toBeInTheDocument();
      expect(llamadas("POST", /observaciones$/)[0]!.cuerpo).toEqual({
        lado: "compra",
        codigo: "ARE-LAV",
        fuente_tipo: "cotizacion",
        fuente: "Ferretería Demo, C.A.",
        fecha: hoyIso(),
        precio: "12,50",
        moneda: "Bs",
        nota: "",
      });
      await u.click(fila.getByRole("button", { name: "Ver el estudio de Arena lavada ficticia" }));
      expect(alVerEstudio).toHaveBeenCalledWith({ codigo: "ARE-LAV", descripcion: "Arena lavada ficticia" });
    });

    test("teclear una ilegible abre el formulario sin precio y pide el insumo", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      const fila = within(screen.getByRole("listitem", { name: "Línea ilegible 1" }));
      await u.click(fila.getByRole("button", { name: "Teclear esta línea (ilegible 1)" }));
      expect(fila.getByRole("textbox", { name: "Precio" })).toHaveValue("");
      await u.type(fila.getByRole("textbox", { name: "Precio" }), "5,00");
      await u.click(fila.getByRole("radio", { name: "Bolívares (Bs)" }));
      await u.click(fila.getByRole("button", { name: "Anotar observación" }));
      expect(await fila.findByText("Elija el insumo de su carpeta para esta línea.")).toBeInTheDocument();
      expect(llamadas("POST", /observaciones$/)).toHaveLength(0);
      expect(fila.getByRole("textbox", { name: "Precio (Bs)" })).toHaveValue("5,00");
    });

    test("un error al anotar no borra lo escrito", async () => {
      responder("POST", /^\/v1\/mercado\/observaciones$/, () => json({ detail: "La fecha no puede ser posterior a hoy." }, 422));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      const fila = within(screen.getByRole("listitem", { name: "Línea rechazada 1" }));
      await u.click(fila.getByRole("button", { name: "Teclear esta línea (rechazada 1)" }));
      await u.click(fila.getByRole("radio", { name: "Bolívares (Bs)" }));
      await u.type(fila.getByRole("textbox", { name: "Fuente" }), "Ferretería Demo, C.A.");
      await u.type(fila.getByRole("combobox", { name: "Su insumo para la línea rechazada 1" }), "arena");
      await u.click(await screen.findByRole("option", { name: /Arena lavada ficticia/ }));
      await u.click(fila.getByRole("button", { name: "Anotar observación" }));
      expect(await fila.findByText("La fecha no puede ser posterior a hoy.")).toBeInTheDocument();
      expect(fila.getByRole("textbox", { name: "Fuente" })).toHaveValue("Ferretería Demo, C.A.");
      expect(fila.getByRole("textbox", { name: "Precio (Bs)" })).toHaveValue("12,50");
    });

    // H1 (c), supuesto S3 resuelto el 2026-12-13: la línea rechazada no trae moneda y no se supone bolívares.
    test("la moneda arranca sin elegir y es obligatoria: sin ella no se anota, dice qué falta y lleva el foco", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      const fila = within(screen.getByRole("listitem", { name: "Línea rechazada 1" }));
      await u.click(fila.getByRole("button", { name: "Teclear esta línea (rechazada 1)" }));
      expect(fila.getByRole("radio", { name: "Bolívares (Bs)" })).not.toBeChecked();
      expect(fila.getByRole("radio", { name: "Dólares (USD)" })).not.toBeChecked();
      await u.type(fila.getByRole("combobox", { name: "Su insumo para la línea rechazada 1" }), "arena");
      await u.click(await screen.findByRole("option", { name: /Arena lavada ficticia/ }));
      await u.click(fila.getByRole("button", { name: "Anotar observación" }));
      expect(await fila.findByText("Elija la moneda del precio.")).toBeInTheDocument();
      expect(fila.getByRole("radio", { name: "Bolívares (Bs)" })).toHaveFocus();
      expect(llamadas("POST", /observaciones$/)).toHaveLength(0);
      // Lo escrito se queda.
      expect(fila.getByRole("textbox", { name: "Precio" })).toHaveValue("12,50");
    });

    test("una línea rechazada con «USD 12» arranca en dólares y no se anota como bolívares", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () =>
        json(
          lectura({
            propuestas: [],
            rechazos: [{ insumo: "Cabilla", precio: "USD 12", fragmento: "Cabilla 1/2 a USD 12 c/u", causa: "precio_no_literal", motivo: "El precio no aparece tal cual." }],
            ilegibles: [],
          }),
          201,
        ),
      );
      responder("POST", /^\/v1\/mercado\/observaciones$/, () => json({ id: 40 }, 201));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      const fila = within(await screen.findByRole("listitem", { name: "Línea rechazada 1" }));
      await u.click(fila.getByRole("button", { name: "Teclear esta línea (rechazada 1)" }));
      expect(fila.getByRole("radio", { name: "Dólares (USD)" })).toBeChecked();
      expect(fila.getByRole("radio", { name: "Bolívares (Bs)" })).not.toBeChecked();
      await u.type(fila.getByRole("textbox", { name: "Precio (USD)" }), "12");
      await u.type(fila.getByRole("combobox", { name: "Su insumo para la línea rechazada 1" }), "arena");
      await u.click(await screen.findByRole("option", { name: /Arena lavada ficticia/ }));
      await u.click(fila.getByRole("button", { name: "Anotar observación" }));
      await fila.findByText(/Observación n\.º 40 anotada/);
      expect(llamadas("POST", /observaciones$/)[0]!.cuerpo).toMatchObject({ precio: "12", moneda: "USD" });
    });

    test("si el fragmento nombra las dos monedas no se adivina: queda sin elegir", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () =>
        json(
          lectura({
            propuestas: [],
            rechazos: [{ insumo: "Cabilla", precio: null, fragmento: "Cabilla 1/2: Bs 1.200 (USD 30)", causa: "precio_no_literal", motivo: "Dos precios." }],
            ilegibles: [],
          }),
          201,
        ),
      );
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      const fila = within(await screen.findByRole("listitem", { name: "Línea rechazada 1" }));
      await u.click(fila.getByRole("button", { name: "Teclear esta línea (rechazada 1)" }));
      expect(fila.getByRole("radio", { name: "Bolívares (Bs)" })).not.toBeChecked();
      expect(fila.getByRole("radio", { name: "Dólares (USD)" })).not.toBeChecked();
    });
  });

  describe("los estados de la lectura (§3.3)", () => {
    test("completa: cuenta las líneas y dice qué hacer", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      const aviso = await screen.findByText("Lectura terminada: 2 líneas para revisar.");
      expect(aviso.closest(".cds--inline-notification")).toHaveClass("cds--inline-notification--success");
    });

    test("incompleta: dice el mensaje de la API, muestra lo leído y deja teclear lo que falte", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () =>
        json(
          lectura({
            estado: "incompleta",
            motivo: "limite_de_salida",
            mensaje: "La respuesta se cortó por su largo; teclee las líneas que falten.",
            propuestas: [propuesta("P1")],
          }),
          201,
        ),
      );
      const u = userEvent.setup();
      const { alTeclear } = montar();
      await pegarYLeer(u);
      const aviso = await screen.findByText("La respuesta se cortó por su largo; teclee las líneas que falten.");
      expect(aviso.closest(".cds--inline-notification")).toHaveClass("cds--inline-notification--warning");
      expect(screen.getByText("Lectura incompleta")).toBeInTheDocument();
      expect(linea(1)).toBeInTheDocument();
      await u.click(screen.getByRole("button", { name: "Teclear la observación" }));
      expect(alTeclear).toHaveBeenCalledTimes(1);
    });

    test("fallida: es un error con alerta, sin líneas, con «Teclear la observación» y «Leer otra vez» que conserva el texto", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () =>
        json(
          lectura({
            estado: "fallida",
            motivo: "rehusado",
            mensaje: "La lectura automática rechazó el pedido; teclee la cotización.",
            propuestas: [],
            rechazos: [],
            ilegibles: [],
          }),
          201,
        ),
      );
      const u = userEvent.setup();
      const { alTeclear } = montar();
      await pegarYLeer(u, "Texto ficticio de la cotización");
      expect(await screen.findByRole("alert")).toHaveTextContent("La lectura automática rechazó el pedido; teclee la cotización.");
      expect(screen.queryByRole("heading", { name: "Líneas leídas" })).toBeNull();
      await u.click(screen.getByRole("button", { name: "Teclear la observación" }));
      expect(alTeclear).toHaveBeenCalledTimes(1);
      await u.click(screen.getByRole("button", { name: "Leer otra vez" }));
      expect(await screen.findByRole("textbox", { name: "Texto de la cotización" })).toHaveValue("Texto ficticio de la cotización");
    });

    test("en curso: lo dice y «Ver si ya terminó» vuelve a leer la lectura por su número", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () =>
        json(lectura({ estado: "en_curso", motivo: null, mensaje: "La lectura todavía no terminó.", propuestas: [], rechazos: [], ilegibles: [] }), 201),
      );
      responder("GET", /^\/v1\/cotizaciones\/lecturas\/9$/, () => json(lectura()));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      expect(await screen.findByText("La lectura todavía no terminó.")).toBeInTheDocument();
      await u.click(screen.getByRole("button", { name: "Ver si ya terminó" }));
      expect(await screen.findByRole("heading", { level: 3, name: "Líneas leídas" })).toBeInTheDocument();
      expect(llamadas("GET", /lecturas\/9$/)).toHaveLength(1);
    });

    test("completa sin ninguna línea utilizable: lo dice y deja teclear cada rechazada", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () => json(lectura({ propuestas: [] }), 201));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      expect(await screen.findByText("Sílice no dejó ninguna línea lista para aceptar.")).toBeInTheDocument();
      expect(screen.getByRole("listitem", { name: "Línea rechazada 1" })).toBeInTheDocument();
    });

    test("un rechazo de toda la lectura (fuera del esquema) se dice con su motivo", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () =>
        json(
          lectura({
            estado: "incompleta",
            motivo: "esquema_invalido",
            mensaje: "La respuesta no cumplió el formato; teclee la cotización.",
            propuestas: [],
            rechazos: [],
            ilegibles: [],
            rechazo_de_la_lectura: { causa: "json_fuera_de_esquema", motivo: "La respuesta no es una lista de líneas." },
          }),
          201,
        ),
      );
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      expect(await screen.findByText("La respuesta no es una lista de líneas.")).toBeInTheDocument();
    });

    test("una falla del servicio de IA (503 con categoría) deja el texto escrito y manda a teclear", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () => json({ detail: "sin conexión", categoria: "sin_conexion" }, 503));
      const u = userEvent.setup();
      const { alTeclear } = montar();
      await pegarYLeer(u, "Texto ficticio");
      expect(await screen.findByText(/no hay conexión/i)).toBeInTheDocument();
      expect(screen.getByRole("textbox", { name: "Texto de la cotización" })).toHaveValue("Texto ficticio");
      await u.click(screen.getByRole("button", { name: "Teclear la observación" }));
      expect(alTeclear).toHaveBeenCalledTimes(1);
    });

    test("un 422 de la entrada se dice con el mensaje de la API y no borra lo escrito", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () => json({ detail: "La cotización trae un dato secreto." }, 422));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u, "Texto ficticio");
      expect(await screen.findByRole("alert")).toHaveTextContent("La cotización trae un dato secreto.");
      expect(screen.getByRole("textbox", { name: "Texto de la cotización" })).toHaveValue("Texto ficticio");
    });

    test("al terminar con todas las líneas decididas, el éxito se queda con su paso siguiente", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () =>
        json(lectura({ propuestas: [propuesta("P1")], rechazos: [], ilegibles: [] }), 201),
      );
      responder("POST", /P1\/rechazar$/, () => json({ estado: "rechazada" }));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      expect(screen.queryByRole("region", { name: "Siguiente paso" })).toBeNull();
      await u.click(within(linea(1)).getByRole("button", { name: /^Rechazar/ }));
      const franja = await screen.findByRole("region", { name: "Siguiente paso" });
      expect(franja).toHaveTextContent("Siguiente paso: leer otra cotización.");
      await u.click(within(franja).getByRole("button", { name: "Leer otra cotización" }));
      expect(await screen.findByRole("textbox", { name: "Texto de la cotización" })).toHaveValue("");
    });
  });

  describe("accesibilidad", () => {
    test("el estado se anuncia en una región viva: leyendo, y luego cuántas líneas", async () => {
      let soltar: (r: Response) => void = () => {};
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () => new Promise<Response>((r) => (soltar = r)) as unknown as Response);
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      const region = screen.getByRole("status", { name: "Avisos de la lectura" });
      expect(region).toHaveAttribute("aria-live", "polite");
      await waitFor(() => expect(region).toHaveTextContent("Leyendo la cotización…"));
      soltar(json(lectura(), 201));
      await waitFor(() => expect(region).toHaveTextContent("La lectura terminó: 2 líneas para revisar."));
    });

    test("al llegar la lectura, el foco va a su título para quien navega con teclado", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      const titulo = await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await waitFor(() => expect(titulo).toHaveFocus());
    });

    test("cada línea es un elemento de una lista con nombre y sus controles tienen nombre propio", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      expect(screen.getByRole("list", { name: "Líneas leídas" })).toBeInTheDocument();
      expect(within(linea(1)).getByRole("button", { name: "Aceptar la línea 1" })).toBeInTheDocument();
      expect(within(linea(1)).getByRole("button", { name: "Editar la línea 1" })).toBeInTheDocument();
      expect(within(linea(1)).getByRole("button", { name: "Rechazar la línea 1" })).toBeInTheDocument();
      expect(within(linea(2)).getByRole("button", { name: "Aceptar la línea 2" })).toBeInTheDocument();
      expect(screen.getAllByRole("combobox").map((c) => c.getAttribute("aria-label") ?? c.id)).not.toContain("");
    });

    test("se puede decidir una línea solo con el teclado (Tab y Enter)", async () => {
      responder("POST", /P1\/rechazar$/, () => json({ estado: "rechazada" }));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      const rechazar = within(linea(1)).getByRole("button", { name: "Rechazar la línea 1" });
      rechazar.focus();
      await u.keyboard("{Enter}");
      expect(await within(linea(1)).findByText("Rechazada: no se anotó nada.")).toBeInTheDocument();
    });

    test("«Editar» devuelve el foco a su botón al cancelar", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      const editar = within(linea(1)).getByRole("button", { name: "Editar la línea 1" });
      await u.click(editar);
      expect(editar).toHaveAttribute("aria-expanded", "true");
      expect(within(linea(1)).getByRole("textbox", { name: "Precio (Bs)" })).toHaveFocus();
      await u.click(within(linea(1)).getByRole("button", { name: "Cancelar" }));
      expect(editar).toHaveFocus();
      expect(editar).toHaveAttribute("aria-expanded", "false");
    });

    test("los controles a la vista por omisión son 8 o menos por línea", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      const controles = within(linea(1)).queryAllByRole("button").length + within(linea(1)).queryAllByRole("combobox").length + within(linea(1)).queryAllByRole("textbox").length;
      expect(controles).toBeLessThanOrEqual(8);
    });

    test("con líneas pendientes ninguna compite con un botón principal: el principal solo aparece con un paso siguiente", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      expect(screen.queryAllByRole("button").filter((b) => b.className.includes("cds--btn--primary"))).toHaveLength(0);
    });

    test("RF-229: cada línea se decide sola: ni «Aceptar todas» ni nada que decida varias a la vez", async () => {
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      // Dos líneas pendientes: cada una con su «Aceptar», «Editar» y «Rechazar»; ningún botón habla de «todas».
      expect(screen.getAllByRole("listitem", { name: /^Línea \d+:/ })).toHaveLength(2);
      expect(screen.getAllByRole("button", { name: /^Aceptar/ })).toHaveLength(2);
      expect(screen.getAllByRole("button", { name: /^Rechazar/ })).toHaveLength(2);
      expect(screen.queryByRole("button", { name: /todas|todos/i })).toBeNull();
    });

    test("un 401 al leer avisa a la sesión", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () => json({ detail: "Sesión vencida" }, 401));
      const u = userEvent.setup();
      const { alExpirar } = montar();
      await pegarYLeer(u);
      await waitFor(() => expect(alExpirar).toHaveBeenCalled());
    });
  });

  // Correcciones de diseño de T10 (revisión de 2026-12-13): H2, H3, H4 y H5. H1 vive junto a su tema (unidad, fecha y moneda).
  describe("correcciones de diseño (2026-12-13)", () => {
    const pendiente = () => {
      const pedido: { soltar: (r: Response) => void } = { soltar: () => {} };
      const respuesta = () => new Promise<Response>((r) => (pedido.soltar = r)) as unknown as Response;
      return { pedido, respuesta };
    };

    test("H2: el error de «Ver si ya terminó» se ve también con la lectura en pantalla", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () =>
        json(lectura({ estado: "en_curso", motivo: null, mensaje: "La lectura todavía no terminó.", propuestas: [], rechazos: [], ilegibles: [] }), 201),
      );
      responder("GET", /^\/v1\/cotizaciones\/lecturas\/9$/, () => json({ detail: "No se pudo consultar la lectura." }, 500));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      const ver = await screen.findByRole("button", { name: "Ver si ya terminó" });
      await u.click(ver);
      expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo consultar la lectura.");
      // La lectura sigue a la vista y el foco no se pierde: el botón sigue ahí para volver a intentarlo.
      expect(screen.getByText("La lectura todavía no terminó.")).toBeInTheDocument();
      expect(ver).toHaveFocus();
      expect(ver).not.toHaveAttribute("aria-disabled", "true");
    });

    test("H3: mientras lee, «Leer la cotización» usa aria-disabled, conserva el foco y no se envía dos veces", async () => {
      const { pedido, respuesta } = pendiente();
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, respuesta);
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      const boton = await screen.findByRole("button", { name: "Leyendo…" });
      expect(boton).toHaveAttribute("aria-disabled", "true");
      expect(boton).not.toBeDisabled();
      expect(boton).toHaveFocus();
      await u.click(boton);
      expect(llamadas("POST", /lecturas$/)).toHaveLength(1);
      pedido.soltar(json(lectura(), 201));
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
    });

    test("H3: mientras envía una línea, Aceptar, Editar y Rechazar usan aria-disabled, ignoran el clic y no sueltan el foco; un error devuelve el aviso con el foco en «Aceptar»", async () => {
      const { pedido, respuesta } = pendiente();
      responder("POST", /P2\/aceptar$/, respuesta);
      responder("POST", /P2\/rechazar$/, () => json({ estado: "rechazada" }));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 2, "arena", /Arena lavada ficticia/);
      const fila = within(linea(2));
      const aceptar = fila.getByRole("button", { name: "Aceptar la línea 2" });
      const editar = fila.getByRole("button", { name: "Editar la línea 2" });
      const rechazar = fila.getByRole("button", { name: "Rechazar la línea 2" });
      await u.click(aceptar);
      for (const b of [aceptar, editar, rechazar]) {
        expect(b).toHaveAttribute("aria-disabled", "true");
        expect(b).not.toBeDisabled();
      }
      expect(aceptar).toHaveFocus();
      await u.click(aceptar);
      await u.click(rechazar);
      await u.click(editar);
      expect(llamadas("POST", /P2\/aceptar$/)).toHaveLength(1);
      expect(llamadas("POST", /P2\/rechazar$/)).toHaveLength(0);
      expect(editar).toHaveAttribute("aria-expanded", "false");
      pedido.soltar(json({ detail: "El servidor falló." }, 500));
      expect(await fila.findByText("El servidor falló.")).toBeInTheDocument();
      expect(aceptar).toHaveFocus();
      expect(aceptar).not.toHaveAttribute("aria-disabled", "true");
    });

    test("H3: tras confirmar la unidad y fallar el envío, el foco vuelve a «Aceptar» (el botón de confirmar ya no está)", async () => {
      conUnidadKg();
      responder("POST", /P1\/aceptar$/, () => json({ detail: "El servidor falló." }, 500));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      const aceptar = within(linea(1)).getByRole("button", { name: /^Aceptar/ });
      await u.click(aceptar);
      await u.click(within(linea(1)).getByRole("button", { name: PIDE_CONFIRMAR }));
      expect(await within(linea(1)).findByText("El servidor falló.")).toBeInTheDocument();
      expect(aceptar).toHaveFocus();
    });

    test("H3: el botón de enviar de «Editar» tampoco se deshabilita mientras anota", async () => {
      const { pedido, respuesta } = pendiente();
      responder("POST", /P1\/aceptar$/, respuesta);
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("heading", { level: 3, name: "Líneas leídas" });
      await elegirInsumo(u, 1, "cemento", /Cemento gris ficticio/);
      await u.click(within(linea(1)).getByRole("button", { name: /^Editar/ }));
      const enviar = within(linea(1)).getByRole("button", { name: "Aceptar con estos cambios" });
      await u.click(enviar);
      const anotando = await within(linea(1)).findByRole("button", { name: "Anotando…" });
      expect(anotando).toHaveAttribute("aria-disabled", "true");
      expect(anotando).not.toBeDisabled();
      await u.click(anotando);
      expect(llamadas("POST", /P1\/aceptar$/)).toHaveLength(1);
      pedido.soltar(json({ observacion_id: 2, estado: "editada", aviso_de_tasa: null }, 201));
      await within(linea(1)).findByText(/Observación n\.º 2 anotada/);
    });

    test("H4: una lectura fallida lleva el foco al estado de la lectura, que sí existe aunque no haya líneas", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () =>
        json(lectura({ estado: "fallida", motivo: "rehusado", mensaje: "No se pudo leer; teclee la cotización.", propuestas: [], rechazos: [], ilegibles: [] }), 201),
      );
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      await screen.findByRole("alert");
      const estado = screen.getByRole("group", { name: "Estado de la lectura" });
      await waitFor(() => expect(estado).toHaveFocus());
    });

    test("H4: una lectura completa sin ninguna línea también deja el foco en el estado", async () => {
      responder("POST", /^\/v1\/cotizaciones\/lecturas$/, () => json(lectura({ propuestas: [], rechazos: [], ilegibles: [] }), 201));
      const u = userEvent.setup();
      montar();
      await pegarYLeer(u);
      const estado = await screen.findByRole("group", { name: "Estado de la lectura" });
      await waitFor(() => expect(estado).toHaveFocus());
    });

    test("H5: ninguna pantalla sin lectura habla de «IA» ni de «modelo»; cada una dice qué hacer", async () => {
      for (const categoria of ["apagado", "no_autorizado", "sin_conexion", "tope_mensual", "clave_invalida", "otro", "tope_de_tiempo"]) {
        responder("GET", /^\/v1\/cotizaciones\/lectura\/disponible$/, () => json({ ...SIN_IA, categoria }));
        const { unmount } = render(
          <ContextoAplicacion.Provider
            value={{ sesion: SESION, proyecto: null, caso: { nombre: "clinica", ruta_relativa: "data/clinica.db" }, recargarProyectos: vi.fn(), alExpirar: vi.fn() }}
          >
            <LeerCotizacion alTeclear={vi.fn()} alVerEstudio={vi.fn()} />
          </ContextoAplicacion.Provider>,
        );
        await screen.findByRole("button", { name: "Teclear la observación" });
        const visible = document.body.textContent ?? "";
        expect(visible, categoria).not.toMatch(/\bIA\b|modelo|proveedor/i);
        expect(visible, categoria).toMatch(/Teclee la observación/);
        unmount();
      }
    });
  });
});
