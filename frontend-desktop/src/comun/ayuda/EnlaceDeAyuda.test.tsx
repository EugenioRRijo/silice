import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { SesionRespuesta } from "../../api/tipos";
import { ContextoAplicacion } from "../../shell/contexto";
import type { Aplicacion } from "../../shell/contexto";
import { DialogoSalida } from "../../shell/DialogoSalida";
import { cancelarSalida } from "../../shell/salida";
import { olvidarFormularios, useFormularioSucio } from "../../shell/sucio";
import { AyudaDeLaPantalla } from "./AyudaDeLaPantalla";
import { AyudaDeSilice } from "./AyudaDeSilice";
import { EmpiezaAqui } from "./BloqueEmpiezaAqui";

// RF-189: «los enlaces de la ayuda preguntan antes de salir con cambios sin guardar». La ayuda tiene tres lugares con
// enlaces (el «¿Qué es esto?» de cada pantalla, la página «Ayuda y acerca de Sílice» y el bloque «Empiece aquí» de la Vista
// general) y los tres pasan por `EnlaceDeAyuda`. Aquí se prueba cada uno con un formulario sucio de verdad (el mismo registro
// que usan Componer, la Hoja y Control), el diálogo real y la ruta a la que se llega. Datos ficticios.

const SESION: SesionRespuesta = {
  login: "ana",
  nombre: "Ana Pérez",
  roles: ["arma"],
  csrf: "tok",
  debe_cambiar_clave: false,
  acciones: [],
  modo_entrega: false,
};

const APLICACION: Aplicacion = {
  sesion: SESION,
  proyecto: null,
  caso: null,
  recargarProyectos: vi.fn(),
  alExpirar: vi.fn(),
};

// Un formulario con cambios sin guardar: lo que registra `useFormularioSucio("componer", …)` en la pantalla de Componer.
function PantallaSucia({ sucia, children }: { sucia: boolean; children: ReactNode }) {
  useFormularioSucio("componer", sucia);
  return <>{children}</>;
}

// Dónde está la persona: la ruta y la consulta, tal como las deja el enrutador.
function Ubicacion() {
  const { pathname, search } = useLocation();
  return <p data-testid="ubicacion">{`${pathname}${search}`}</p>;
}

interface Fuente {
  nombre: string;
  // El enlace que se pulsa y la ruta a la que lleva (oráculo escrito a mano: `rutaDeTema` da «/cuenta/ayuda?tema=…»).
  enlace: string;
  destino: string;
  abrir?: (u: ReturnType<typeof userEvent.setup>) => Promise<void>;
  pintar: () => ReactNode;
}

const FUENTES: readonly Fuente[] = [
  {
    nombre: "el «¿Qué es esto?» de una pantalla (guía)",
    enlace: "Guía «Enviarlo a aprobación»",
    destino: "/cuenta/ayuda?tema=guia-aprobacion",
    abrir: async (u) => u.click(screen.getByRole("button", { name: "¿Qué es esto?" })),
    pintar: () => <AyudaDeLaPantalla pagina="aprobar" />,
  },
  {
    nombre: "el «¿Qué es esto?» de una pantalla (término del glosario)",
    enlace: "Dictamen",
    destino: "/cuenta/ayuda?tema=glosario-dictamen",
    abrir: async (u) => u.click(screen.getByRole("button", { name: "¿Qué es esto?" })),
    pintar: () => <AyudaDeLaPantalla pagina="aprobar" />,
  },
  {
    nombre: "el índice de la página «Ayuda y acerca de Sílice»",
    enlace: "Glosario",
    destino: "/cuenta/ayuda?tema=glosario",
    pintar: () => <AyudaDeSilice />,
  },
  {
    nombre: "«Empiece aquí» en la Vista general",
    enlace: "Ver las guías y el glosario",
    destino: "/cuenta/ayuda?tema=empieza-aqui",
    pintar: () => <EmpiezaAqui pasos={["obra"]} acciones={[]} />,
  },
];

function montar(fuente: Fuente, sucia: boolean) {
  return render(
    <ContextoAplicacion.Provider value={APLICACION}>
      <MemoryRouter initialEntries={["/precios/componer"]}>
        <DialogoSalida />
        <PantallaSucia sucia={sucia}>{fuente.pintar()}</PantallaSucia>
        <Ubicacion />
      </MemoryRouter>
    </ContextoAplicacion.Provider>,
  );
}

const ubicacion = () => screen.getByTestId("ubicacion").textContent;

describe("RF-189: los enlaces de la ayuda preguntan antes de salir con cambios sin guardar", () => {
  afterEach(() => {
    cancelarSalida();
    olvidarFormularios();
  });

  describe.each(FUENTES)("$nombre", (fuente) => {
    test("con cambios sin guardar abre «Cambios sin guardar» y no se va; «Quedarme» la deja donde estaba", async () => {
      const u = userEvent.setup();
      montar(fuente, true);
      await fuente.abrir?.(u);
      await u.click(screen.getByRole("link", { name: fuente.enlace }));
      expect(await screen.findByRole("dialog", { name: "Cambios sin guardar" })).toBeInTheDocument();
      expect(ubicacion()).toBe("/precios/componer");

      await u.click(screen.getByRole("button", { name: "Quedarme" }));
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(ubicacion()).toBe("/precios/componer");
    });

    test("«Salir y descartar» lleva a la parte de la ayuda del enlace", async () => {
      const u = userEvent.setup();
      montar(fuente, true);
      await fuente.abrir?.(u);
      await u.click(screen.getByRole("link", { name: fuente.enlace }));
      await u.click(await screen.findByRole("button", { name: "Salir y descartar" }));
      await waitFor(() => expect(ubicacion()).toBe(fuente.destino));
      expect(screen.queryByRole("dialog")).toBeNull();
    });

    test("sin nada que perder navega sin preguntar", async () => {
      const u = userEvent.setup();
      montar(fuente, false);
      await fuente.abrir?.(u);
      await u.click(screen.getByRole("link", { name: fuente.enlace }));
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(ubicacion()).toBe(fuente.destino);
    });
  });

  test("un clic con Ctrl (abrir en otra pestaña) no pregunta ni se intercepta: no pierde nada de esta pantalla", () => {
    const fuente = FUENTES[3]!;
    montar(fuente, true);
    const enlace = screen.getByRole("link", { name: fuente.enlace });
    // Último oyente del clic (después del de React): si el evento llega sin cancelar, nadie lo interceptó y lo resuelve el
    // navegador. Se cancela aquí, al final, para que jsdom no intente abrir la página.
    let llegoCancelado: boolean | null = null;
    window.addEventListener(
      "click",
      (e) => {
        llegoCancelado = e.defaultPrevented;
        e.preventDefault();
      },
      { once: true },
    );
    fireEvent.click(enlace, { ctrlKey: true });
    expect(llegoCancelado).toBe(false);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(ubicacion()).toBe("/precios/componer");
  });
});
