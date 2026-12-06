import { Close } from "@carbon/icons-react";
import { useCallback, useEffect, useRef, useState } from "react";
import type { FocusEvent, JSX } from "react";
import { EnlaceDeNotificacionVista } from "./EnlaceDeNotificacionVista";
import { useNotificaciones } from "./ProveedorDeNotificaciones";
import { avisoAgrupado, duracionDeNotificacion, gravedadEnPalabra } from "./modelo";
import type { Notificacion } from "./modelo";
import "./RegionDeNotificaciones.scss";

interface PropsDeTarjeta {
  notificacion: Notificacion;
  modalAbierto: boolean;
  alCerrarPorTiempo: (id: string) => void;
  alCerrarManual: (id: string, teniaFoco: boolean) => void;
  alSeguirEnlace: (id: string) => void;
  // Un botón de acción en lugar del enlace (el aviso agrupado abre la lista de notificaciones).
  accion?: { texto: string; alPulsar: () => void };
}

function TarjetaDeNotificacion({
  notificacion,
  modalAbierto,
  alCerrarPorTiempo,
  alCerrarManual,
  alSeguirEnlace,
  accion,
}: PropsDeTarjeta): JSX.Element {
  const duracion = duracionDeNotificacion(notificacion.gravedad);
  const [conCursor, setConCursor] = useState(false);
  const [conFoco, setConFoco] = useState(false);
  const pausado = conCursor || conFoco || modalAbierto;

  const restanteRef = useRef<number | null>(duracion);
  const inicioTramoRef = useRef<number | null>(null);
  const tarjetaRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (duracion === null || pausado) return;

    const demora = restanteRef.current ?? duracion;
    inicioTramoRef.current = Date.now();
    const reloj = setTimeout(() => {
      restanteRef.current = 0;
      inicioTramoRef.current = null;
      alCerrarPorTiempo(notificacion.id);
    }, demora);

    return () => {
      clearTimeout(reloj);
      if (inicioTramoRef.current !== null && restanteRef.current !== null) {
        const transcurrido = Math.max(0, Date.now() - inicioTramoRef.current);
        restanteRef.current = Math.max(1, restanteRef.current - transcurrido);
        inicioTramoRef.current = null;
      }
    };
  }, [duracion, pausado, notificacion.id, alCerrarPorTiempo]);

  const alSalirFoco = (evento: FocusEvent<HTMLElement>) => {
    if (!evento.currentTarget.contains(evento.relatedTarget as Node | null)) {
      setConFoco(false);
    }
  };

  return (
    <article
      ref={tarjetaRef}
      className="silice-notificacion-tarjeta"
      onMouseEnter={() => setConCursor(true)}
      onMouseLeave={() => setConCursor(false)}
      onFocus={() => setConFoco(true)}
      onBlur={alSalirFoco}
    >
      <div className="silice-notificacion-tarjeta__cabecera">
        <span className="silice-notificacion-gravedad" data-gravedad={notificacion.gravedad}>
          {gravedadEnPalabra(notificacion.gravedad)}
        </span>
        <span className="silice-notificacion-tarjeta__titulo">{notificacion.titulo}</span>
        <button
          type="button"
          className="silice-notificacion-cerrar"
          aria-label={`Cerrar: ${notificacion.titulo}`}
          onClick={() => {
            const activo = document.activeElement;
            const teniaFoco = activo !== null && Boolean(tarjetaRef.current?.contains(activo));
            alCerrarManual(notificacion.id, teniaFoco);
          }}
        >
          <Close size={16} aria-hidden="true" />
        </button>
      </div>
      {notificacion.detalle !== undefined && notificacion.detalle !== "" && (
        <p className="silice-notificacion-tarjeta__detalle">{notificacion.detalle}</p>
      )}
      {notificacion.enlace !== undefined && (
        <EnlaceDeNotificacionVista
          enlace={notificacion.enlace}
          className="silice-notificacion-tarjeta__enlace"
          alSeguir={() => alSeguirEnlace(notificacion.id)}
        />
      )}
      {accion !== undefined && (
        <button type="button" className="silice-notificacion-tarjeta__enlace" onClick={accion.alPulsar}>
          {accion.texto}
        </button>
      )}
    </article>
  );
}

// Región fija abajo a la derecha («Notificaciones nuevas»), sin región viva propia (usa Anunciador) y sin robar el foco.
export function RegionDeNotificaciones(): JSX.Element {
  const { emergentes, cerrar, marcarLeida, enfocarCampanita, abrirPanel, modalAbierto } = useNotificaciones();
  const focoPrevioExternoRef = useRef<HTMLElement | null>(null);
  const regionRef = useRef<HTMLDivElement | null>(null);

  const alEntrarFocoRegion = (evento: FocusEvent<HTMLDivElement>) => {
    const origen = evento.relatedTarget;
    if (origen instanceof HTMLElement && !regionRef.current?.contains(origen)) {
      focoPrevioExternoRef.current = origen;
    }
  };

  // Al cerrar con el foco dentro, el foco vuelve a donde estaba la persona, o a la campanita.
  const devolverElFoco = useCallback(() => {
    const externo = focoPrevioExternoRef.current;
    if (externo !== null && externo.isConnected) externo.focus();
    else enfocarCampanita();
  }, [enfocarCampanita]);

  const alCerrarManual = useCallback(
    (id: string, teniaFoco: boolean) => {
      cerrar(id);
      if (teniaFoco) devolverElFoco();
    },
    [cerrar, devolverElFoco],
  );

  // Con más de un aviso a la vez se ve uno solo, que cierra o abre la lista de todos juntos.
  const [primero, ...resto] = emergentes;
  const agrupado = primero !== undefined && resto.length > 0 ? avisoAgrupado([primero, ...resto]) : null;

  const cerrarTodos = useCallback(() => {
    for (const n of emergentes) cerrar(n.id);
  }, [cerrar, emergentes]);

  const alCerrarAgrupado = useCallback(
    (_id: string, teniaFoco: boolean) => {
      cerrarTodos();
      if (teniaFoco) devolverElFoco();
    },
    [cerrarTodos, devolverElFoco],
  );

  const verLista = useCallback(() => {
    cerrarTodos();
    abrirPanel();
  }, [cerrarTodos, abrirPanel]);

  return (
    <div
      ref={regionRef}
      role="region"
      aria-label="Notificaciones nuevas"
      className="silice-notificaciones-region"
      onFocus={alEntrarFocoRegion}
    >
      {agrupado !== null ? (
        <TarjetaDeNotificacion
          key={agrupado.id}
          notificacion={agrupado}
          modalAbierto={modalAbierto}
          alCerrarPorTiempo={cerrarTodos}
          alCerrarManual={alCerrarAgrupado}
          alSeguirEnlace={marcarLeida}
          accion={{ texto: "Ver las notificaciones", alPulsar: verLista }}
        />
      ) : (
        emergentes.map((notificacion) => (
          <TarjetaDeNotificacion
            key={notificacion.id}
            notificacion={notificacion}
            modalAbierto={modalAbierto}
            alCerrarPorTiempo={cerrar}
            alCerrarManual={alCerrarManual}
            alSeguirEnlace={marcarLeida}
          />
        ))
      )}
    </div>
  );
}
