import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { ErrorDeApi } from "../../api/cliente";
import { ProveedorDeAnuncios } from "../Anunciador";
import { Dialogo } from "../Dialogo";
import {
  INTERVALO_DE_SONDEO_MS,
  ProveedorDeNotificaciones,
  crearAlmacenEnMemoria,
  useNotificaciones,
} from "./ProveedorDeNotificaciones";
import type { AlmacenDeNotificaciones } from "./ProveedorDeNotificaciones";
import type { Notificacion } from "./modelo";

afterEach(() => {
  vi.useRealTimers();
});

function SondaDeContexto() {
  const { notificaciones, emergentes, sinLeer, notificar, cerrar, marcarTodasLeidas } = useNotificaciones();
  return (
    <div>
      <p data-testid="resumen">{`total:${notificaciones.length}|emergentes:${emergentes.length}|sinLeer:${sinLeer}`}</p>
      <button
        type="button"
        onClick={() =>
          notificar({
            id: "n-listo",
            gravedad: "listo",
            titulo: "Versión V2 guardada",
            detalle: "Vialidad Tramo 3",
          })
        }
      >
        Emitir confirmación
      </button>
      <button
        type="button"
        onClick={() =>
          notificar({
            id: "n-error",
            gravedad: "error",
            titulo: "2 errores abiertos en la auditoría",
            enlace: { texto: "Ver los problemas", ruta: "/auditoria" },
          })
        }
      >
        Emitir error
      </button>
      <button type="button" onClick={() => cerrar("n-listo")}>
        Cerrar confirmación
      </button>
      <button type="button" onClick={marcarTodasLeidas}>
        Leer todas
      </button>
      <ul>
        {emergentes.map((n) => (
          <li key={n.id}>{`emergente:${n.titulo}`}</li>
        ))}
      </ul>
    </div>
  );
}

describe("ProveedorDeNotificaciones", () => {
  test("notifica, anuncia en polite salvo error que va urgente, cierra emergente conservando historial y marca leídas", () => {
    const guardados: (readonly Notificacion[])[] = [];
    const base = crearAlmacenEnMemoria();
    const almacen: AlmacenDeNotificaciones = {
      cargar: () => base.cargar(),
      guardar: (lista) => {
        guardados.push(lista);
        base.guardar(lista);
      },
    };

    const { container } = render(
      <ProveedorDeAnuncios>
        <ProveedorDeNotificaciones almacen={almacen}>
          <SondaDeContexto />
        </ProveedorDeNotificaciones>
      </ProveedorDeAnuncios>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Emitir confirmación" }));
    expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:1|sinLeer:1");
    expect(screen.getByRole("status")).toHaveTextContent("Listo: Versión V2 guardada. Vialidad Tramo 3");
    expect(container.querySelector('[aria-live="assertive"]')).toHaveTextContent("");

    fireEvent.click(screen.getByRole("button", { name: "Emitir error" }));
    expect(screen.getByTestId("resumen")).toHaveTextContent("total:2|emergentes:2|sinLeer:2");
    expect(container.querySelector('[aria-live="assertive"]')).toHaveTextContent(
      "Error: 2 errores abiertos en la auditoría. Acción disponible.",
    );

    fireEvent.click(screen.getByRole("button", { name: "Cerrar confirmación" }));
    expect(screen.getByTestId("resumen")).toHaveTextContent("total:2|emergentes:1|sinLeer:2");
    expect(screen.queryByText("emergente:Versión V2 guardada")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Leer todas" }));
    expect(screen.getByTestId("resumen")).toHaveTextContent("total:2|emergentes:1|sinLeer:0");
    expect(guardados.length).toBeGreaterThanOrEqual(3);
    expect(guardados.at(-1)?.every((n) => n.leida)).toBe(true);
  });

  test("descarta las notificaciones de más de 30 días al cargar desde un almacén asíncrono", async () => {
    const ahora = new Date("2026-11-26T14:00:00.000Z");
    const inicial: Notificacion[] = [
      {
        id: "vigente",
        gravedad: "info",
        titulo: "Auditoría reciente",
        creada: "2026-11-20T10:00:00.000Z",
        leida: false,
      },
      {
        id: "vencida",
        gravedad: "advertencia",
        titulo: "Aviso de hace 40 días",
        creada: "2026-10-15T10:00:00.000Z",
        leida: false,
      },
    ];
    const guardar = vi.fn();
    const almacen: AlmacenDeNotificaciones = {
      cargar: async () => inicial,
      guardar,
    };

    render(
      <ProveedorDeNotificaciones almacen={almacen} ahora={() => ahora}>
        <SondaDeContexto />
      </ProveedorDeNotificaciones>,
    );

    await waitFor(() => {
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:0|sinLeer:1");
    });
    expect(guardar).toHaveBeenCalledWith([expect.objectContaining({ id: "vigente" })]);
  });

  test("no muestra emergentes ni anuncia mientras hay un diálogo modal abierto y los saca al cerrarlo", async () => {
    function EscenaConDialogo() {
      const [abierto, setAbierto] = useState(true);
      return (
        <div>
          <button type="button" onClick={() => setAbierto(false)}>
            Cerrar diálogo
          </button>
          <SondaDeContexto />
          <Dialogo abierto={abierto} titulo="Confirmar entrega" alCerrar={() => setAbierto(false)}>
            <p>Revise antes de entregar.</p>
          </Dialogo>
        </div>
      );
    }

    render(
      <ProveedorDeAnuncios>
        <ProveedorDeNotificaciones>
          <EscenaConDialogo />
        </ProveedorDeNotificaciones>
      </ProveedorDeAnuncios>,
    );

    expect(screen.getByRole("dialog", { name: "Confirmar entrega" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Emitir confirmación", hidden: true }));
    expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:0|sinLeer:1");
    expect(screen.queryByText("emergente:Versión V2 guardada")).toBeNull();

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Cerrar diálogo", hidden: true }));
    });

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:1|sinLeer:1");
    expect(screen.getByText("emergente:Versión V2 guardada")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Listo: Versión V2 guardada. Vialidad Tramo 3");
  });

  // T4 (mutante PR3): emitir de nuevo la misma notificación (mismo id) la reemplaza, no la duplica ni en la lista ni en pantalla.
  test("emitir dos veces la misma notificación deja una sola, en el historial y entre las emergentes", () => {
    render(
      <ProveedorDeAnuncios>
        <ProveedorDeNotificaciones>
          <SondaDeContexto />
        </ProveedorDeNotificaciones>
      </ProveedorDeAnuncios>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Emitir confirmación" }));
    fireEvent.click(screen.getByRole("button", { name: "Emitir confirmación" }));
    expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:1|sinLeer:1");
    expect(screen.getAllByText("emergente:Versión V2 guardada")).toHaveLength(1);
  });

  // T4 (mutante PR6): una notificación que se cierra a mano mientras espera a que cierre el diálogo ya no sale después.
  test("lo que se cierra mientras el diálogo sigue abierto no reaparece al cerrarlo", async () => {
    function EscenaConDialogo() {
      const [abierto, setAbierto] = useState(true);
      return (
        <div>
          <button type="button" onClick={() => setAbierto(false)}>
            Cerrar diálogo
          </button>
          <SondaDeContexto />
          <Dialogo abierto={abierto} titulo="Confirmar entrega" alCerrar={() => setAbierto(false)}>
            <p>Revise antes de entregar.</p>
          </Dialogo>
        </div>
      );
    }
    render(
      <ProveedorDeAnuncios>
        <ProveedorDeNotificaciones>
          <EscenaConDialogo />
        </ProveedorDeNotificaciones>
      </ProveedorDeAnuncios>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Emitir confirmación", hidden: true }));
    fireEvent.click(screen.getByRole("button", { name: "Cerrar confirmación", hidden: true }));
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Cerrar diálogo", hidden: true }));
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:0|sinLeer:1");
    expect(screen.queryByText("emergente:Versión V2 guardada")).toBeNull();
  });

  // T4 (mutante PR7): si llega la carga del servidor y ya había algo nuevo, la lista unida se guarda aunque nada haya vencido.
  test("al llegar la carga asíncrona con notificaciones ya emitidas guarda la lista unida", async () => {
    const ahora = new Date("2026-11-26T14:00:00.000Z");
    let entregar!: (lista: Notificacion[]) => void;
    const guardar = vi.fn();
    const almacen: AlmacenDeNotificaciones = {
      cargar: () =>
        new Promise<Notificacion[]>((resolver) => {
          entregar = resolver;
        }),
      guardar,
    };
    render(
      <ProveedorDeAnuncios>
        <ProveedorDeNotificaciones almacen={almacen} ahora={() => ahora}>
          <SondaDeContexto />
        </ProveedorDeNotificaciones>
      </ProveedorDeAnuncios>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Emitir confirmación" }));
    await act(async () => {
      entregar([{ id: "previa", gravedad: "info", titulo: "De antes", creada: "2026-11-25T10:00:00.000Z", leida: false }]);
    });
    await waitFor(() => expect(screen.getByTestId("resumen")).toHaveTextContent("total:2|emergentes:1|sinLeer:2"));
    const ultima = guardar.mock.calls.at(-1)![0] as Notificacion[];
    expect(ultima.map((n) => n.id).sort()).toEqual(["n-listo", "previa"]);
  });

  // El sondeo: mientras la aplicación está abierta, las notificaciones del servidor se vuelven a traer solas.
  describe("sondeo de las notificaciones del servidor", () => {
    const AHORA = new Date("2026-11-26T14:00:00.000Z");
    const delServidor = (id: number, parcial: Partial<Notificacion> = {}): Notificacion => ({
      id: `api:${id}`,
      gravedad: "info",
      titulo: `Aviso ${id}`,
      creada: "2026-11-26T13:00:00.000Z",
      leida: false,
      ...parcial,
    });

    function Lista() {
      const { notificaciones, emergentes, sinLeer } = useNotificaciones();
      return (
        <div>
          <p data-testid="resumen">{`total:${notificaciones.length}|emergentes:${emergentes.length}|sinLeer:${sinLeer}`}</p>
          <ul aria-label="Historial">
            {notificaciones.map((n) => (
              <li key={n.id}>{n.titulo}</li>
            ))}
          </ul>
          <ul aria-label="Emergentes">
            {emergentes.map((n) => (
              <li key={n.id}>{n.titulo}</li>
            ))}
          </ul>
        </div>
      );
    }

    function visibilidad(estado: "visible" | "hidden") {
      Object.defineProperty(document, "visibilityState", { configurable: true, get: () => estado });
      document.dispatchEvent(new Event("visibilitychange"));
    }

    // Un almacén cuyas cargas contesta la prueba: la primera es la inicial y cada una de las siguientes, un sondeo.
    function almacenConCargas(cargas: Array<() => Promise<readonly Notificacion[]>>) {
      let llamadas = 0;
      const cargar = vi.fn<() => Promise<readonly Notificacion[]>>(async () => {
        const siguiente = cargas[Math.min(llamadas, cargas.length - 1)]!;
        llamadas += 1;
        return siguiente();
      });
      const almacen: AlmacenDeNotificaciones = { cargar, guardar: vi.fn() };
      return { almacen, cargar };
    }

    function montar(almacen: AlmacenDeNotificaciones, alExpirar?: () => void) {
      return render(
        <ProveedorDeAnuncios>
          <ProveedorDeNotificaciones
            almacen={almacen}
            ahora={() => AHORA}
            sondearCadaMs={INTERVALO_DE_SONDEO_MS}
            {...(alExpirar ? { alExpirar } : {})}
          >
            <Lista />
          </ProveedorDeNotificaciones>
        </ProveedorDeAnuncios>,
      );
    }

    const avanzar = (ms: number) =>
      act(async () => {
        await vi.advanceTimersByTimeAsync(ms);
      });

    afterEach(() => {
      visibilidad("visible");
    });

    test("el intervalo es de 60 segundos", () => {
      expect(INTERVALO_DE_SONDEO_MS).toBe(60_000);
    });

    test("(a) a los 60 s vuelve a pedir y la notificación nueva sube la campanita y queda en el historial", async () => {
      vi.useFakeTimers();
      const { almacen, cargar } = almacenConCargas([async () => [], async () => [delServidor(1)]]);
      montar(almacen);
      await avanzar(0);
      expect(cargar).toHaveBeenCalledTimes(1);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:0|emergentes:0|sinLeer:0");

      await avanzar(59_999);
      expect(cargar).toHaveBeenCalledTimes(1);
      await avanzar(1);
      expect(cargar).toHaveBeenCalledTimes(2);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:0|sinLeer:1");
      expect(screen.getByRole("list", { name: "Historial" })).toHaveTextContent("Aviso 1");
    });

    test("(b) con el documento oculto no pide; al volver a verse pide en el acto", async () => {
      vi.useFakeTimers();
      const { almacen, cargar } = almacenConCargas([async () => [], async () => [delServidor(1)]]);
      montar(almacen);
      await avanzar(0);
      visibilidad("hidden");
      await avanzar(180_000);
      expect(cargar).toHaveBeenCalledTimes(1);

      visibilidad("visible");
      await avanzar(0);
      expect(cargar).toHaveBeenCalledTimes(2);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:0|sinLeer:1");
    });

    test("(c) no lanza otro pedido mientras uno sigue en vuelo", async () => {
      vi.useFakeTimers();
      let entregar!: (lista: Notificacion[]) => void;
      const { almacen, cargar } = almacenConCargas([
        async () => [],
        () =>
          new Promise<Notificacion[]>((resolver) => {
            entregar = resolver;
          }),
      ]);
      montar(almacen);
      await avanzar(0);
      await avanzar(60_000);
      expect(cargar).toHaveBeenCalledTimes(2);
      await avanzar(180_000);
      visibilidad("hidden");
      visibilidad("visible");
      await avanzar(0);
      expect(cargar).toHaveBeenCalledTimes(2);

      await act(async () => {
        entregar([delServidor(1)]);
      });
      await avanzar(60_000);
      expect(cargar).toHaveBeenCalledTimes(3);
    });

    test("(d) una que ya estaba no se duplica ni vuelve a salir como emergente", async () => {
      vi.useFakeTimers();
      const ya = delServidor(1, { gravedad: "advertencia" });
      const { almacen } = almacenConCargas([async () => [ya], async () => [ya], async () => [ya, delServidor(2)]]);
      montar(almacen);
      await avanzar(0);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:0|sinLeer:1");
      await avanzar(60_000);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:0|sinLeer:1");
      await avanzar(60_000);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:2|emergentes:0|sinLeer:2");
    });

    test("(e) un error de red no rompe nada y el siguiente ciclo vuelve a pedir", async () => {
      vi.useFakeTimers();
      const { almacen, cargar } = almacenConCargas([
        async () => [],
        async () => {
          throw new ErrorDeApi(0, "No se pudo hablar con el programa de Sílice.");
        },
        async () => [delServidor(1)],
      ]);
      const alExpirar = vi.fn();
      montar(almacen, alExpirar);
      await avanzar(0);
      await avanzar(60_000);
      expect(cargar).toHaveBeenCalledTimes(2);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:0|emergentes:0|sinLeer:0");
      await avanzar(60_000);
      expect(cargar).toHaveBeenCalledTimes(3);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:0|sinLeer:1");
      expect(alExpirar).not.toHaveBeenCalled();
    });

    test("un 401 en el sondeo lleva a la sesión vencida una sola vez y deja de sondear", async () => {
      vi.useFakeTimers();
      const { almacen, cargar } = almacenConCargas([
        async () => [],
        async () => {
          throw new ErrorDeApi(401, "Sin sesión.");
        },
      ]);
      const alExpirar = vi.fn();
      montar(almacen, alExpirar);
      await avanzar(0);
      await avanzar(60_000);
      expect(alExpirar).toHaveBeenCalledTimes(1);
      await avanzar(300_000);
      expect(cargar).toHaveBeenCalledTimes(2);
      expect(alExpirar).toHaveBeenCalledTimes(1);
    });

    test("(f) al desmontar se limpia el temporizador y no se vuelve a pedir", async () => {
      vi.useFakeTimers();
      const { almacen, cargar } = almacenConCargas([async () => []]);
      const { unmount } = montar(almacen);
      await avanzar(0);
      expect(vi.getTimerCount()).toBeGreaterThan(0);
      unmount();
      expect(vi.getTimerCount()).toBe(0);
      visibilidad("hidden");
      visibilidad("visible");
      await avanzar(120_000);
      expect(cargar).toHaveBeenCalledTimes(1);
    });

    test("sin sondearCadaMs no hay sondeo (las pantallas que no lo piden no pagan nada)", async () => {
      vi.useFakeTimers();
      const { almacen, cargar } = almacenConCargas([async () => []]);
      render(
        <ProveedorDeAnuncios>
          <ProveedorDeNotificaciones almacen={almacen} ahora={() => AHORA}>
            <Lista />
          </ProveedorDeNotificaciones>
        </ProveedorDeAnuncios>,
      );
      await avanzar(300_000);
      expect(cargar).toHaveBeenCalledTimes(1);
    });

    test("solo las de advertencia o error que llegan en un sondeo salen como emergente; las de información solo suben la campanita", async () => {
      vi.useFakeTimers();
      const { almacen } = almacenConCargas([
        async () => [],
        async () => [delServidor(1, { gravedad: "info" }), delServidor(2, { gravedad: "listo" })],
        async () => [delServidor(1), delServidor(2), delServidor(3, { gravedad: "advertencia" }), delServidor(4, { gravedad: "error" })],
      ]);
      montar(almacen);
      await avanzar(60_000);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:2|emergentes:0|sinLeer:2");
      await avanzar(60_000);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:4|emergentes:2|sinLeer:4");
      expect(screen.getByRole("list", { name: "Emergentes" })).toHaveTextContent("Aviso 3");
      expect(screen.getByRole("list", { name: "Emergentes" })).toHaveTextContent("Aviso 4");
    });

    test("lo que ya llegó leído, o lo que trae la primera lectura tras un arranque sin red, no sale como emergente", async () => {
      vi.useFakeTimers();
      const { almacen } = almacenConCargas([
        async () => {
          throw new ErrorDeApi(0, "Sin red.");
        },
        async () => [delServidor(1, { gravedad: "error" })],
        async () => [delServidor(1, { gravedad: "error" }), delServidor(2, { gravedad: "advertencia", leida: true })],
      ]);
      montar(almacen);
      await avanzar(60_000);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:1|emergentes:0|sinLeer:1");
      await avanzar(60_000);
      expect(screen.getByTestId("resumen")).toHaveTextContent("total:2|emergentes:0|sinLeer:1");
    });
  });
});
