import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { fijarCsrf } from "../../api/cliente";
import type { ObraFilaRespuesta, SesionRespuesta } from "../../api/tipos";
import { ContextoDeLaObra } from "../../marco/obraAbierta";
import type { ObraAbierta } from "../../marco/obraAbierta";
import { ContextoAplicacion } from "../../shell/contexto";
import type { Aplicacion } from "../../shell/contexto";
import { UsarPrecio } from "./UsarPrecio";
import type { Estudio } from "../../api/mercado";

// Tarea 25 (plan de montar un presupuesto; diseno §11, meta 4): al usar un precio de compra, la casilla «Declararlo
// precio del corte» lo deja ademas como precio del corte de la obra abierta, para que Control de obra separe el desvio
// de precio. Contrato de `api/rutas/mercado.py`: `declarar_en` (la obra) solo viaja si se marco la casilla, y la
// respuesta trae `corte`, la frase que lo confirma. Datos ficticios.

function json(cuerpo: unknown, estado = 200): Response {
  return new Response(JSON.stringify(cuerpo), { status: estado, headers: { "Content-Type": "application/json" } });
}

const SESION: SesionRespuesta = {
  login: "ana",
  nombre: "Ana Pérez",
  roles: ["arma"],
  csrf: "tok",
  debe_cambiar_clave: false,
  acciones: ["editar_hoja", "control_de_obra"],
  modo_entrega: false,
};

const COMPRA: Estudio = {
  lado: "compra",
  codigo: "CEM-GRIS",
  moneda: "Bs",
  estadisticas: {
    n: 1,
    minimo: "20.00",
    q1: "20.00",
    mediana: "20.00",
    promedio: "20.00",
    maximo: "20.00",
    ids: [1],
    convertidas: 0,
    sin_tasa: 0,
    dias: 90,
  },
  propuesta: { precio: "20.00", razon: "Mediana de 1 observación; la más barata vista: 20,00 Bs." },
  piso: null,
  precio_unitario: null,
  observaciones: [],
};
const COBRO: Estudio = { ...COMPRA, lado: "cobro", codigo: "OBRA-04", piso: "41.40", precio_unitario: "45.54" };
const CONFIRMADO = "Declarado precio del corte de la obra «Vivienda demo» desde el 26/10/2026.";
const CASILLA = "Usar también como precio real en Control de obra (Vivienda demo)";

const fetchFalso = vi.fn<typeof fetch>();

function cuerpos(): unknown[] {
  return fetchFalso.mock.calls
    .filter(([url, init]) => init?.method === "POST" && String(url).endsWith("/usar"))
    .map(([, init]) => JSON.parse(String(init?.body)));
}

function montar(estudio: Estudio, extra: Partial<Aplicacion> = {}, deLaObra: ObraAbierta | null = null) {
  const valor: Aplicacion = {
    sesion: SESION,
    proyecto: "VIV-001",
    nombreProyecto: "Vivienda demo",
    caso: { nombre: "demo", ruta_relativa: "data/demo.db" },
    recargarProyectos: vi.fn(),
    alExpirar: vi.fn(),
    ...extra,
  };
  render(
    <ContextoAplicacion.Provider value={valor}>
      <ContextoDeLaObra.Provider value={deLaObra}>
        <UsarPrecio estudio={estudio} />
      </ContextoDeLaObra.Provider>
    </ContextoAplicacion.Provider>,
  );
  return userEvent.setup();
}

async function usarYConfirmar(u: ReturnType<typeof userEvent.setup>) {
  await u.click(screen.getByRole("button", { name: "Usar este precio" }));
  await u.click(await screen.findByRole("button", { name: "Confirmar" }));
}

describe("Declararlo precio del corte", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchFalso);
    fetchFalso.mockReset();
    fijarCsrf("tok");
    fetchFalso.mockImplementation(async (url, init) => {
      const ruta = String(url);
      if (ruta.endsWith("/afectados")) return json({ apus: ["OBRA-04"] });
      if (ruta.endsWith("/usar") && init?.method === "POST") {
        const cuerpo = JSON.parse(String(init.body)) as { declarar_en?: string };
        return json({ lista: "Lista demo al 26/10/2026", corte: cuerpo.declarar_en ? CONFIRMADO : null });
      }
      return json({ detalle: `ruta inesperada ${ruta}` }, 500);
    });
  });
  afterEach(() => vi.unstubAllGlobals());

  test("marcada, la compra se declara en la obra abierta, se avisa antes y se confirma después", async () => {
    const u = montar(COMPRA);
    const casilla = screen.getByRole("checkbox", { name: CASILLA });
    expect(casilla).not.toBeChecked();
    expect(
      screen.getByText("Permite ver en Control de obra cuánto cambió el gasto por variación de precios."),
    ).toBeInTheDocument();
    await u.click(casilla);
    await u.click(screen.getByRole("button", { name: "Usar este precio" }));
    expect(
      await screen.findByText("También quedará como precio real en Control de obra (Vivienda demo) desde hoy."),
    ).toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Confirmar" }));
    await screen.findByText(`Precio guardado en «Lista demo al 26/10/2026». ${CONFIRMADO}`);
    expect(cuerpos()).toEqual([{ precio: "20,00", observacion_id: null, declarar_en: "VIV-001" }]);
  });

  // Tarea D2: si la obra trabaja en la otra moneda, la API convierte el precio con la tasa del BCV y devuelve la cuenta;
  // la pantalla la dice en una linea (original x tasa = resultado), sin calcular nada.
  test("si el precio se convirtió, la confirmación trae la línea de equivalencia", async () => {
    fetchFalso.mockImplementation(async (url, init) => {
      const ruta = String(url);
      if (ruta.endsWith("/afectados")) return json({ apus: ["OBRA-04"] });
      if (ruta.endsWith("/usar") && init?.method === "POST") {
        return json({
          lista: "Lista demo al 26/10/2026",
          corte: CONFIRMADO,
          equivalencia: {
            precio_original: "31.50",
            moneda_original: "USD",
            tasa: "36.50",
            fecha_tasa: "2026-10-20",
            fuente_tasa: "importacion:3",
            fuente_legible: "BCV, publicación del 20/10/2026",
            convertido: "1149.75",
            moneda: "Bs",
            operacion: "×",
          },
        });
      }
      return json({ detalle: `ruta inesperada ${ruta}` }, 500);
    });
    const u = montar(COMPRA);
    await u.click(screen.getByRole("checkbox", { name: CASILLA }));
    await usarYConfirmar(u);
    expect(
      await screen.findByText(
        `Precio guardado en «Lista demo al 26/10/2026». ${CONFIRMADO} Se convirtió con la tasa del BCV: 31,50 USD × 36,50 Bs/USD (BCV, publicación del 20/10/2026) = 1.149,75 Bs`,
      ),
    ).toBeInTheDocument();
  });

  test("sin marcar, el cuerpo es el de siempre y no se habla del corte", async () => {
    const u = montar(COMPRA);
    await u.click(screen.getByRole("button", { name: "Usar este precio" }));
    await screen.findByRole("button", { name: "Confirmar" });
    expect(screen.queryByText(/precio real en Control de obra/)).not.toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Confirmar" }));
    await screen.findByText("Precio guardado en «Lista demo al 26/10/2026».");
    expect(cuerpos()).toEqual([{ precio: "20,00", observacion_id: null }]);
  });

  test("tras usar el precio la casilla vuelve a quedar sin marcar", async () => {
    const u = montar(COMPRA);
    await u.click(screen.getByRole("checkbox", { name: CASILLA }));
    await usarYConfirmar(u);
    await waitFor(() => expect(screen.getByRole("checkbox", { name: CASILLA })).not.toBeChecked());
  });

  test("sin obra abierta no hay casilla, y en lo que cobramos tampoco", () => {
    montar(COMPRA, { proyecto: null, nombreProyecto: undefined });
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  });

  test("en lo que cobramos no hay casilla", () => {
    montar(COBRO);
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  });

  test("si la obra no admite el precio (404), se dice en el aviso y no se da por guardado", async () => {
    fetchFalso.mockImplementation(async (url) => {
      const ruta = String(url);
      if (ruta.endsWith("/afectados")) return json({ apus: [] });
      return json({ detalle: "«Cemento gris» no es un material de la línea base de la obra «Vivienda demo»." }, 404);
    });
    const u = montar(COMPRA);
    await u.click(screen.getByRole("checkbox", { name: CASILLA }));
    await usarYConfirmar(u);
    expect(
      await screen.findByText("«Cemento gris» no es un material de la línea base de la obra «Vivienda demo»."),
    ).toBeInTheDocument();
    expect(screen.queryByText(/Precio guardado/)).not.toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: CASILLA })).toBeChecked();
  });

  // Prueba en vivo del 2026-11-18, hallazgo 7: en una obra sin línea base la casilla se ofrecía y al confirmar daba 409.
  function obraConFicha(conLineaBase: boolean): ObraAbierta {
    const fila = { codigo: "1", nombre: "Vivienda demo", etapa_texto: "En elaboración", version_de_linea_base: conLineaBase };
    return { carpeta: null, obraId: 1, ficha: { estado: "lista", obra: fila as unknown as ObraFilaRespuesta }, recargarFicha: vi.fn() };
  }

  test("en una obra sin línea base no se ofrece declarar el precio del corte y se dice por qué", async () => {
    const u = montar(COMPRA, {}, obraConFicha(false));
    expect(screen.queryByRole("checkbox", { name: CASILLA })).toBeNull();
    expect(
      screen.getByText("Para declararlo en Control de obra (Vivienda demo), primero fije la versión del contrato en Control de obra › Línea base."),
    ).toBeInTheDocument();
    await usarYConfirmar(u);
    await waitFor(() => expect(cuerpos()).toEqual([{ precio: "20,00", observacion_id: null }]));
  });

  test("en una obra con línea base la casilla se ofrece", () => {
    montar(COMPRA, {}, obraConFicha(true));
    expect(screen.getByRole("checkbox", { name: CASILLA })).toBeInTheDocument();
  });
});
