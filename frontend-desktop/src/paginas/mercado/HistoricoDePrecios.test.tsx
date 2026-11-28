import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { fijarCsrf } from "../../api/cliente";
import type { SesionRespuesta } from "../../api/tipos";
import { ContextoAplicacion } from "../../shell/contexto";
import type { Aplicacion } from "../../shell/contexto";
import { HistoricoDePrecios } from "./HistoricoDePrecios";

interface OpcionesCapturadasMercado {
  title?: string;
  axes?: {
    left?: { title?: string; ticks?: { formatter?: (v: number) => string }; thresholds?: { value: number; label?: string }[] };
    right?: unknown;
  };
  color?: { scale: Record<string, string> };
  points?: { enabled?: boolean };
  tooltip?: { valueFormatter?: (v: number, label: string) => string; customHTML?: (data: unknown, html: string, datum: unknown) => string };
}

vi.mock("../../comun/GraficoCarbon", () => ({
  default: ({ tipo, datos, opciones }: { tipo: string; datos: { group?: string; key?: string; value?: number }[]; opciones: OpcionesCapturadasMercado }) => {
    const primero = datos[0];
    return (
      <div
        role="img"
        aria-label={opciones.title ?? "Gráfico"}
        data-tipo={tipo}
        data-filas={datos.length}
        data-claves={datos.map((d) => d.key).join("|")}
        data-puntos={String(opciones.points?.enabled)}
        data-eje-titulo={opciones.axes?.left?.title ?? ""}
        data-eje-formato={opciones.axes?.left?.ticks?.formatter?.(1250.5) ?? ""}
        data-doble-eje={String(Boolean(opciones.axes?.right))}
        data-colores={JSON.stringify(opciones.color?.scale ?? null)}
        data-grupos={[...new Set(datos.map((d) => d.group))].join("|")}
        data-umbrales={JSON.stringify(opciones.axes?.left?.thresholds ?? null)}
        data-globo-formato={opciones.tooltip?.valueFormatter?.(10.625, "p") ?? ""}
        data-globo={primero ? opciones.tooltip?.customHTML?.([primero], "", primero) ?? "" : ""}
      />
    );
  },
}));

function json(cuerpo: unknown, estado = 200): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

const SESION: SesionRespuesta = {
  login: "ana",
  nombre: "Ana Pérez",
  roles: ["lector"],
  csrf: "tok",
  debe_cambiar_clave: false,
  acciones: ["leer_proyecto"],
  modo_entrega: false,
};

const INSUMOS = [
  { codigo: "CEM-GRIS", descripcion: "Cemento ficticio", tipo: "material", unidad: "saco", precio_vigente: "18.00" },
];

const CAMBIOS = [
  { insumo: "Cemento ficticio", precio_anterior: "10.0000", precio_nuevo: "10.6250", variacion: "0.0625", fecha: "2026-02-01" },
];

describe("Histórico de cambios de precio", () => {
  const fetchFalso = vi.fn<typeof fetch>();

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchFalso);
    fetchFalso.mockReset();
    fijarCsrf("tok");
    fetchFalso.mockImplementation(async (url) => (String(url) === "/insumos" ? json(INSUMOS) : json(CAMBIOS)));
  });
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  function montar() {
    const valor: Aplicacion = {
      sesion: SESION,
      proyecto: null,
      caso: { nombre: "clinica", ruta_relativa: "data/clinica.db" },
      recargarProyectos: vi.fn(),
      alExpirar: vi.fn(),
    };
    return render(
      <ContextoAplicacion.Provider value={valor}>
        <MemoryRouter>
          <HistoricoDePrecios />
        </MemoryRouter>
      </ContextoAplicacion.Provider>,
    );
  }

  test("lista los cambios con los montos de la API y la variacion en por ciento", async () => {
    montar();
    const tabla = await screen.findByRole("table", { name: "Cambios de precio" });
    // VB-19: la fecha se lee dd/mm/aaaa; los precios y la variacion, en es-VE con el texto de la API en el title
    // VD-5: la fecha no lleva su forma ISO en el title; el title es de las cifras
    expect(within(tabla).getByText("01/02/2026")).not.toHaveAttribute("title");
    expect(within(tabla).getByText("10,6250")).toHaveAttribute("title", "10,6250");
    expect(within(tabla).getByText("10,0000")).toHaveAttribute("title", "10,0000");
    expect(within(tabla).getByText("6,25 %")).toBeInTheDocument();
    expect(tabla).not.toHaveTextContent("2026-02-01");
    expect(fetchFalso.mock.calls[0]![0]).toBe("/cambios-precio");
  });

  test("los filtros de fecha son selectores de fecha y se envian AAAA-MM-DD (VB-19)", async () => {
    montar();
    await screen.findByRole("table", { name: "Cambios de precio" });
    expect(screen.getByLabelText("Desde")).toHaveAttribute("type", "date");
    expect(screen.getByLabelText("Hasta")).toHaveAttribute("type", "date");
    expect(screen.queryByLabelText(/AAAA-MM-DD/)).toBeNull();
  });

  test("filtra por insumo y fechas validas", async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findByRole("table", { name: "Cambios de precio" });
    // El insumo se elige de la lista (autocompletado), ya no se escribe la descripción exacta.
    await usuario.type(screen.getByRole("combobox", { name: "Insumo" }), "cemento");
    await usuario.click(await screen.findByRole("option", { name: /Cemento ficticio/ }));
    await usuario.type(screen.getByLabelText("Desde"), "2026-01-01");
    await usuario.click(screen.getByRole("button", { name: "Filtrar" }));
    await waitFor(() =>
      expect(fetchFalso).toHaveBeenLastCalledWith(
        "/cambios-precio?insumo=Cemento+ficticio&desde=2026-01-01",
        expect.anything(),
      ),
    );
  });

  test("un rango invertido avisa y no consulta", async () => {
    const usuario = userEvent.setup();
    montar();
    await screen.findByRole("table", { name: "Cambios de precio" });
    await usuario.type(screen.getByLabelText("Desde"), "2026-03-01");
    await usuario.type(screen.getByLabelText("Hasta"), "2026-02-01");
    expect(screen.getByText("Rango invertido")).toBeInTheDocument();
    await usuario.click(screen.getByRole("button", { name: "Filtrar" }));
    expect(fetchFalso.mock.calls.filter(([u]) => String(u).startsWith("/cambios-precio"))).toHaveLength(1);
  });
  test.each([
    [404, "No existe el histórico en este caso."],
    [403, "Su cuenta no tiene permiso para el histórico."],
  ])("con %i de la API muestra el detalle y no se queda cargando", async (estado, detalle) => {
    fetchFalso.mockImplementation(() => Promise.resolve(json({ detail: detalle }, estado)));
    montar();
    expect(await screen.findByText(detalle)).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  test("con un error de red muestra un aviso en vez del esqueleto", async () => {
    fetchFalso.mockRejectedValue(new TypeError("Failed to fetch"));
    montar();
    expect((await screen.findAllByRole("alert")).length).toBeGreaterThan(0);
  });

  // Menor de la Tarea 13 (cierre de F4): Mercado ya tiene sus principales; el histórico no suma ninguno («Filtrar» es
  // secundario, decisión 2).
  test("el histórico no pinta ningún botón principal: «Filtrar» es secundario", async () => {
    montar();
    await screen.findByRole("table", { name: "Cambios de precio" });
    expect(document.querySelectorAll(".cds--btn--primary")).toHaveLength(0);
    expect(screen.getByRole("button", { name: "Filtrar" })).toHaveClass("cds--btn--secondary");
  });

  test("el título es un h2: el h1 es el de Mercado (un solo h1 por pantalla)", async () => {
    montar();
    expect(await screen.findByRole("heading", { level: 2, name: "Histórico de cambios de precio" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 1 })).toBeNull();
  });

  test("dibuja la evolución del precio con una sola escala vertical, rótulo solo en el último punto, lectura y tabla", async () => {
    const serie = [
      { insumo: "Cemento ficticio", precio_anterior: "10.0000", precio_nuevo: "10.5000", variacion: "0.05", fecha: "2026-01-10" },
      { insumo: "Cemento ficticio", precio_anterior: "10.5000", precio_nuevo: "11.0250", variacion: "0.05", fecha: "2026-02-15" },
      { insumo: "Cemento ficticio", precio_anterior: "11.0250", precio_nuevo: "11.5762", variacion: "0.05", fecha: "2026-03-20" },
    ];
    fetchFalso.mockImplementation(async (url) => (String(url) === "/insumos" ? json(INSUMOS) : json(serie)));
    montar();

    const imagen = await screen.findByRole("img", { name: "Precio registrado de Cemento ficticio (precio unitario)" });
    expect(imagen).toHaveAttribute("data-tipo", "linea");
    expect(imagen).toHaveAttribute("data-doble-eje", "false");
    expect(imagen).toHaveAttribute("data-eje-formato", "1.250,5");
    expect(imagen).toHaveAttribute("data-globo-formato", "10,625");
    expect(JSON.parse(imagen.getAttribute("data-umbrales")!)).toEqual([
      expect.objectContaining({ value: 10, label: "Lista anterior: 10,0000" }),
    ]);

    const cierre = screen.getByRole("list", { name: "Último precio por insumo" });
    const puntosRotulados = within(cierre).getAllByRole("listitem");
    expect(puntosRotulados).toHaveLength(1);
    expect(puntosRotulados[0]).toHaveTextContent("Cemento ficticio (20/03/2026): 11,5762 (+5 %)");

    expect(screen.getByText(/Qué muestra:.*Qué leer:.*20\/03\/2026.*11,5762/)).toBeInTheDocument();
    expect(screen.getByText("Ver como tabla")).toBeInTheDocument();
    expect(within(screen.getByRole("table", { name: "Cambios de precio" })).getAllByRole("row")).toHaveLength(4);
    expect(imagen.getAttribute("data-globo")).toContain("10/01/2026");
    expect(imagen.getAttribute("data-globo")).toContain("10,5000");
  });

  // T4 (mutante H1): un precio que no cambió se lee «0 %», no «+0 %».
  test("una variación nula se rotula sin signo", async () => {
    const serie = [
      { insumo: "Cemento ficticio", precio_anterior: "10.0000", precio_nuevo: "10.0000", variacion: "0", fecha: "2026-01-10" },
    ];
    fetchFalso.mockImplementation(async (url) => (String(url) === "/insumos" ? json(INSUMOS) : json(serie)));
    montar();
    await screen.findByRole("img", { name: /Precio registrado de/ });
    const cierre = screen.getByRole("list", { name: "Último precio por insumo" });
    const rotulo = within(cierre).getByRole("listitem");
    expect(rotulo).toHaveTextContent("(0 %)");
    expect(rotulo).not.toHaveTextContent("+0");
  });

  // Revisión visual T3 (2026-11-28): una variación que no termina («1 / 22» = 0,04545…) llegaba del servidor con 28 cifras
  // y el rótulo, el globo y la lectura la escribían enteras («+4,5454545454545454545454545 %»). Lo que se lee va en
  // centésimas (mitad hacia arriba, como los montos); la tabla sigue con el texto del servidor.
  test("una variación con más de dos decimales se lee en centésimas en el rótulo, el globo y la lectura", async () => {
    const serie = [
      { insumo: "Cemento ficticio", precio_anterior: "22.00", precio_nuevo: "23.00", variacion: "0.0454545454545454545454545455", fecha: "2026-01-10" },
      { insumo: "Arena ficticia", precio_anterior: "41.8", precio_nuevo: "40.8", variacion: "-0.0239234449760765550239234498", fecha: "2026-01-12" },
    ];
    fetchFalso.mockImplementation(async (url) => (String(url) === "/insumos" ? json(INSUMOS) : json(serie)));
    montar();
    const imagen = await screen.findByRole("img", { name: /Precio registrado por insumo/ });

    const rotulos = within(screen.getByRole("list", { name: "Último precio por insumo" })).getAllByRole("listitem");
    expect(rotulos[0]).toHaveTextContent("Cemento ficticio (10/01/2026): 23,00 (+4,55 %)");
    expect(rotulos[1]).toHaveTextContent("Arena ficticia (12/01/2026): 40,8 (-2,39 %)");
    expect(imagen.getAttribute("data-globo")).toContain("(+4,55 %)");
    expect(screen.getByText(/Qué leer:.*Arena ficticia.*\(-2,39 % frente a 41,8\)/)).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Último precio por insumo" }).textContent).not.toMatch(/4,5454|2,3923/);
  });

  // T4 (mutante H3): dos cambios del mismo insumo el mismo día no comparten la clave del eje.
  test("dos cambios del mismo insumo el mismo día llevan su número de orden en el eje", async () => {
    const serie = [
      { insumo: "Cemento ficticio", precio_anterior: "10.00", precio_nuevo: "11.00", variacion: "0.10", fecha: "2026-01-10" },
      { insumo: "Cemento ficticio", precio_anterior: "11.00", precio_nuevo: "12.00", variacion: "0.09", fecha: "2026-01-10" },
    ];
    fetchFalso.mockImplementation(async (url) => (String(url) === "/insumos" ? json(INSUMOS) : json(serie)));
    montar();
    const imagen = await screen.findByRole("img", { name: /Precio registrado de/ });
    expect(imagen).toHaveAttribute("data-claves", "10/01/2026|10/01/2026 (2)");
  });

  // T4 (mutante H2): hasta 16 fechas distintas el gráfico marca cada punto; con 17 deja solo la línea.
  test.each([
    [16, "true"],
    [17, "false"],
  ])("con %i fechas distintas los puntos marcados son: %s", async (cuantas, esperado) => {
    const serie = Array.from({ length: cuantas }, (_, i) => ({
      insumo: "Cemento ficticio",
      precio_anterior: "10.00",
      precio_nuevo: "11.00",
      variacion: "0.10",
      fecha: `2026-01-${String(i + 1).padStart(2, "0")}`,
    }));
    fetchFalso.mockImplementation(async (url) => (String(url) === "/insumos" ? json(INSUMOS) : json(serie)));
    montar();
    const imagen = await screen.findByRole("img", { name: /Precio registrado de/ });
    expect(imagen).toHaveAttribute("data-puntos", esperado);
  });

  test("el color sigue al insumo al filtrar y el título incorpora la unidad del catálogo elegido", async () => {
    const varios = [
      { insumo: "Cemento ficticio", precio_anterior: "10.00", precio_nuevo: "11.00", variacion: "0.10", fecha: "2026-02-01" },
      { insumo: "Arena ficticia", precio_anterior: "40.00", precio_nuevo: "42.00", variacion: "0.05", fecha: "2026-02-05" },
    ];
    const catalogo = [
      ...INSUMOS,
      { codigo: "ARE-LAV", descripcion: "Arena ficticia", tipo: "material", unidad: "m3", precio_vigente: "42.00" },
    ];
    fetchFalso.mockImplementation(async (url) => {
      const ruta = String(url);
      if (ruta === "/insumos") return json(catalogo);
      if (ruta.includes("Arena+ficticia")) return json([varios[1]]);
      return json(varios);
    });

    const usuario = userEvent.setup();
    montar();
    const inicial = await screen.findByRole("img", { name: "Precio registrado por insumo (precio unitario)" });
    const coloresIniciales = JSON.parse(inicial.getAttribute("data-colores")!) as Record<string, string>;
    expect(coloresIniciales).toEqual({ "Cemento ficticio": "#2A78D6", "Arena ficticia": "#1BAF7A" });

    await usuario.type(screen.getByRole("combobox", { name: "Insumo" }), "arena");
    await usuario.click(await screen.findByRole("option", { name: /Arena ficticia/ }));
    await usuario.click(screen.getByRole("button", { name: "Filtrar" }));

    const filtrado = await screen.findByRole("img", { name: "Precio registrado de Arena ficticia (por m³)" });
    const coloresFiltrados = JSON.parse(filtrado.getAttribute("data-colores")!) as Record<string, string>;
    expect(coloresFiltrados["Arena ficticia"]).toBe(coloresIniciales["Arena ficticia"]);
  });

  test("escapa nombres de insumo en el detalle del globo y no dibuja gráfico cuando no hay cambios", async () => {
    fetchFalso.mockImplementationOnce(async () =>
      json([{ insumo: "<img src=x onerror=1>", precio_anterior: "1.00", precio_nuevo: "2.00", variacion: "1", fecha: "2026-02-01" }]),
    );
    const vista = montar();
    const conHtml = await screen.findByRole("img", { name: /Precio registrado de/ });
    expect(conHtml.getAttribute("data-globo")).not.toContain("<img");
    expect(conHtml.getAttribute("data-globo")).toContain("&lt;img");
    vista.unmount();

    fetchFalso.mockImplementation(async () => json([]));
    montar();
    expect(await screen.findByText("No hay cambios de precio registrados con esos filtros")).toBeInTheDocument();
    expect(screen.queryByRole("img")).toBeNull();
  });
});

// Eugenio, 2026-11-28: «podemos usar varios colores para representar de una vez y también tener una agrupación o filtro
// específico por material». Ocho tonos que no se reciclan, el color sigue al insumo y un filtro por familia y por insumo.
describe("Histórico de precios: varios insumos a la vez, por familia y por insumo", () => {
  const fetchFalso = vi.fn<typeof fetch>();

  // Diez insumos ficticios, dos de la familia Tubería; la variación de los dos primeros es la menor (quedan fuera por omisión).
  const NOMBRES = [
    "Cemento ficticio",
    "Arena ficticia",
    "Tubería PVC 4 pulg",
    "Tuberia PVC 6 pulg",
    "Curva PVC 4 pulg",
    "Válvula de paso",
    "Piedra picada",
    "Cabilla 3/8",
    "Pintura látex",
    "Grava lavada",
  ];
  const VARIACION = ["0.001", "0.002", "0.20", "0.19", "0.18", "0.05", "0.06", "0.07", "0.08", "0.09"];
  const cambiosDe = (cuantos: number) =>
    NOMBRES.slice(0, cuantos).map((insumo, i) => ({
      insumo,
      precio_anterior: "10.00",
      precio_nuevo: "11.00",
      variacion: VARIACION[i]!,
      fecha: `2026-02-${String(i + 1).padStart(2, "0")}`,
    }));

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchFalso);
    fetchFalso.mockReset();
    fijarCsrf("tok");
  });
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  function montar(cuantos: number) {
    fetchFalso.mockImplementation(async (url) => (String(url) === "/insumos" ? json([]) : json(cambiosDe(cuantos))));
    const valor: Aplicacion = {
      sesion: SESION,
      proyecto: null,
      caso: { nombre: "clinica", ruta_relativa: "data/clinica.db" },
      recargarProyectos: vi.fn(),
      alExpirar: vi.fn(),
    };
    return render(
      <ContextoAplicacion.Provider value={valor}>
        <MemoryRouter>
          <HistoricoDePrecios />
        </MemoryRouter>
      </ContextoAplicacion.Provider>,
    );
  }

  const colores = (grafico: HTMLElement) => JSON.parse(grafico.getAttribute("data-colores")!) as Record<string, string>;
  const grupos = (grafico: HTMLElement) => grafico.getAttribute("data-grupos")!.split("|");
  const graficoAhora = () => screen.getByRole("img", { name: /Precio registrado/ });

  test("con ocho insumos cada serie lleva su propio color: ninguno se repite", async () => {
    montar(8);
    const grafico = await screen.findByRole("img", { name: /Precio registrado por insumo/ });
    const escala = colores(grafico);
    expect(Object.keys(escala)).toEqual(NOMBRES.slice(0, 8));
    expect(new Set(Object.values(escala)).size).toBe(8);
    // Cabe todo: no hay aviso de insumos que quedan fuera.
    expect(screen.queryByText(/quedan fuera/i)).toBeNull();
  });

  test("con diez insumos se grafican los ocho de mayor variación y el aviso dice cuántos quedan fuera y cómo verlos", async () => {
    montar(10);
    const grafico = await screen.findByRole("img", { name: /Precio registrado por insumo/ });
    expect(grupos(grafico)).toEqual(NOMBRES.slice(2));
    expect(new Set(Object.values(colores(grafico))).size).toBe(8);
    const aviso = screen.getByText(/Se grafican 8 de 10 insumos/);
    expect(aviso).toHaveTextContent("los de mayor variación");
    expect(aviso).toHaveTextContent("Quedan fuera 2: Cemento ficticio y Arena ficticia.");
    expect(aviso).toHaveTextContent("«Insumos en el gráfico»");
    expect(aviso).toHaveTextContent("Familia");
  });

  test("con doce insumos el aviso nombra tres de los que quedan fuera y cuenta el resto", async () => {
    const doce = Array.from({ length: 12 }, (_, i) => ({
      insumo: `Material ${String.fromCharCode(65 + i)}${String.fromCharCode(97 + i)}`,
      precio_anterior: "10.00",
      precio_nuevo: "11.00",
      variacion: i < 4 ? "0.001" : "0.10",
      fecha: `2026-02-${String(i + 1).padStart(2, "0")}`,
    }));
    fetchFalso.mockImplementation(async (url) => (String(url) === "/insumos" ? json([]) : json(doce)));
    const valor: Aplicacion = { sesion: SESION, proyecto: null, caso: { nombre: "clinica", ruta_relativa: "data/clinica.db" }, recargarProyectos: vi.fn(), alExpirar: vi.fn() };
    render(
      <ContextoAplicacion.Provider value={valor}>
        <MemoryRouter>
          <HistoricoDePrecios />
        </MemoryRouter>
      </ContextoAplicacion.Provider>,
    );
    await screen.findByRole("img", { name: /Precio registrado por insumo/ });
    expect(screen.getByText(/Se grafican 8 de 12 insumos/)).toHaveTextContent("Quedan fuera 4: Material Aa, Material Bb, Material Cc y 1 más.");
  });

  test("elegir una familia deja solo sus insumos y no repinta a los que quedan", async () => {
    const usuario = userEvent.setup();
    montar(10);
    const antes = colores(await screen.findByRole("img", { name: /Precio registrado por insumo/ }));
    await usuario.selectOptions(screen.getByLabelText("Familia"), "Tubería (2)");
    const grafico = graficoAhora();
    expect(grupos(grafico)).toEqual(["Tubería PVC 4 pulg", "Tuberia PVC 6 pulg"]);
    expect(colores(grafico)["Tubería PVC 4 pulg"]).toBe(antes["Tubería PVC 4 pulg"]);
    expect(colores(grafico)["Tuberia PVC 6 pulg"]).toBe(antes["Tuberia PVC 6 pulg"]);
    // Con una familia que cabe entera ya no hay nada fuera.
    expect(screen.queryByText(/quedan fuera/i)).toBeNull();
    // La lista de insumos a elegir es la de esa familia.
    await usuario.click(screen.getByRole("combobox", { name: /Insumos en el gráfico/ }));
    expect(within(screen.getByRole("listbox")).getAllByRole("option").map((o) => o.textContent)).toEqual(["Tubería PVC 4 pulg", "Tuberia PVC 6 pulg"]);
  });

  test("la tabla «Ver como tabla» respeta el filtro de familia", async () => {
    const usuario = userEvent.setup();
    montar(10);
    await screen.findByRole("img", { name: /Precio registrado por insumo/ });
    // Por omisión, la tabla trae lo que se grafica: ocho insumos (y su fila de títulos).
    expect(within(screen.getByRole("table", { name: "Cambios de precio" })).getAllByRole("row")).toHaveLength(9);
    await usuario.selectOptions(screen.getByLabelText("Familia"), "Tubería (2)");
    const filas = within(screen.getByRole("table", { name: "Cambios de precio" })).getAllByRole("row");
    expect(filas).toHaveLength(3);
    expect(filas[1]).toHaveTextContent("Tubería PVC 4 pulg");
    expect(filas[2]).toHaveTextContent("Tuberia PVC 6 pulg");
  });

  test("se pueden elegir los insumos uno a uno, también los que quedaron fuera, sin recolorear a los demás", async () => {
    const usuario = userEvent.setup();
    montar(10);
    const antes = colores(await screen.findByRole("img", { name: /Precio registrado por insumo/ }));
    await usuario.click(screen.getByRole("combobox", { name: /Insumos en el gráfico/ }));
    // Con ocho elegidos no caben más: los que faltan están desactivados (cada insumo lleva su color).
    expect(screen.getByRole("option", { name: "Cemento ficticio" })).toHaveAttribute("aria-disabled", "true");
    await usuario.click(screen.getByRole("option", { name: "Pintura látex" }));
    await usuario.click(screen.getByRole("option", { name: "Grava lavada" }));
    await usuario.click(screen.getByRole("option", { name: "Cabilla 3/8" }));
    // Quedan elegidos 5 de los 8; ahora sí cabe «Cemento ficticio», que antes no estaba.
    await usuario.click(screen.getByRole("option", { name: "Cemento ficticio" }));
    const grafico = graficoAhora();
    expect(grupos(grafico)).toEqual(["Cemento ficticio", "Tubería PVC 4 pulg", "Tuberia PVC 6 pulg", "Curva PVC 4 pulg", "Válvula de paso", "Piedra picada"]);
    const ahora = colores(grafico);
    for (const nombre of ["Tubería PVC 4 pulg", "Tuberia PVC 6 pulg", "Curva PVC 4 pulg", "Válvula de paso", "Piedra picada"])
      expect(ahora[nombre], nombre).toBe(antes[nombre]);
    // «Cemento ficticio» no repite ningún tono de los que ya se ven.
    expect(new Set(Object.values(ahora)).size).toBe(6);
    expect(screen.queryByText(/Se grafican 8 de 10/)).toBeNull();
  });

  test("con un solo insumo no hay filtros que mostrar", async () => {
    montar(1);
    await screen.findByRole("img", { name: /Precio registrado de/ });
    expect(screen.queryByLabelText("Familia")).toBeNull();
    expect(screen.queryByRole("combobox", { name: /Insumos en el gráfico/ })).toBeNull();
  });
});
