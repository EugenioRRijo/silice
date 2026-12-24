import { Button } from "@carbon/react";
import { InlineNotification } from "../../comun/carbonEs";
import { CampoTexto } from "../../comun/CampoTexto";
import { useEffect, useRef, useState } from "react";
import type { RefObject } from "react";
import { AvisoError } from "../../comun/AvisoError";
import type { Guardado } from "./cliente";

// El paso que sigue a guardar, cuando la composición se hizo dentro de una tarea más larga (en la obra: llevar la partida
// al presupuesto). Ficha de Componer, lote 1: un estado de éxito sin paso siguiente deja a la persona perdida.
export interface PasoSiguiente {
  // Qué falta todavía, en una frase («Todavía no está en el presupuesto de esta obra.»).
  aviso: string;
  // El rótulo del botón: verbo y objeto («Agregar FIC-1 al presupuesto»).
  boton: string;
  alPulsar: () => void;
}

export interface Props {
  // Las condiciones del rendimiento estan vacias (RF-33): el boton queda deshabilitado.
  sinCondiciones: boolean;
  // La API detecto la advertencia de rendimiento (RF-27): solo entonces se ofrece la justificacion (UC-06, 4a).
  requiereJustificacion: boolean;
  guardando: boolean;
  resultado: Guardado | null;
  error: unknown;
  alGuardar: (justificacion: string | null) => void;
  // La carpeta no tiene lista para armar (D-MP1): guardar responderia 409, asi que el boton espera a que se cree.
  sinLista?: boolean;
  // El código no tiene forma de código (pulido F5, Tarea 1): el campo lo dice y el botón espera a que se corrija.
  codigoInvalido?: boolean;
  // RF-168: el código escrito que no se eligió de la lista ni se confirmó como partida nueva; null si no hay. El botón espera
  // y el motivo se ve, con el código, igual que los demás.
  codigoSinConfirmar?: string | null;
  // El boton de guardar, para devolverle el foco al cerrarse el dialogo de las variantes.
  refBoton?: RefObject<HTMLButtonElement | null>;
  // El nivel de su titulo: h2 en la pantalla, h3 en el panel de «Agregar partida» (plan F4, Tarea 9).
  nivel?: 2 | 3;
  // Lo que sigue tras guardar con éxito, o null si guardar termina la tarea (el panel de «Agregar partida» se cierra solo).
  siguiente?: PasoSiguiente | null;
}

export function Guardar({
  sinCondiciones,
  requiereJustificacion,
  guardando,
  resultado,
  error,
  alGuardar,
  sinLista = false,
  codigoInvalido = false,
  codigoSinConfirmar = null,
  refBoton,
  nivel = 2,
  siguiente = null,
}: Props) {
  const Titulo = `h${nivel}` as const;
  const [justificacion, setJustificacion] = useState("");
  // Con éxito y un paso siguiente, ese paso es el único botón principal y recibe el foco; guardar otra vez baja a secundario.
  const conSiguiente = resultado !== null && siguiente !== null;
  const botonSiguiente = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (conSiguiente) botonSiguiente.current?.focus();
  }, [conSiguiente, resultado]);
  const guardar = () => alGuardar(requiereJustificacion ? justificacion.trim() || null : null);

  return (
    <section className="silice-componer__bloque" aria-labelledby="componer-guardar">
      <Titulo id="componer-guardar" className="cds--type-heading-compact-02">
        Guardar
      </Titulo>
      {requiereJustificacion && (
        <CampoTexto
          id="componer-justificacion"
          labelText="Justificación de la advertencia"
          helperText="Opcional: el motivo con el que acepta el rendimiento pese a la advertencia. Se guarda junto al rendimiento que registre este guardado; la advertencia no impide guardar."
          value={justificacion}
          onChange={(e) => setJustificacion(e.target.value)}
        />
      )}
      {sinCondiciones && (
        <p className="silice-componer__nota cds--type-body-compact-01">
          Las condiciones del rendimiento son obligatorias para guardar: el botón de guardar permanece
          deshabilitado hasta que se declaren.
        </p>
      )}
      {sinLista && (
        <p className="silice-componer__nota cds--type-body-compact-01">
          Para guardar hace falta la lista de precios para armar de la carpeta: créela con el aviso de arriba.
        </p>
      )}
      {codigoInvalido && (
        <p className="silice-componer__nota cds--type-body-compact-01">
          Para guardar, corrija el código de la cabecera: el campo «Código» dice cómo se escribe.
        </p>
      )}
      {codigoSinConfirmar !== null && (
        <p className="silice-componer__nota cds--type-body-compact-01">
          {`Para guardar, elija en «Código» una partida de la lista o use «Usar «${codigoSinConfirmar}» como código» para crearla como partida nueva.`}
        </p>
      )}
      <div>
        <Button
          ref={refBoton}
          kind={conSiguiente ? "secondary" : "primary"}
          size="md"
          disabled={sinCondiciones || guardando || sinLista || codigoInvalido || codigoSinConfirmar !== null}
          onClick={guardar}
        >
          Guardar composición
        </Button>
      </div>
      <AvisoError error={error} titulo="No se guardó la composición" />
      {resultado && (
        <>
          <InlineNotification
            kind="success"
            lowContrast
            hideCloseButton
            role="status"
            title="Guardado"
            subtitle={resultado.mensaje}
          />
          {resultado.avisos.map((a, i) => (
            <InlineNotification key={i} kind="info" lowContrast hideCloseButton role="status" title="Aviso" subtitle={a} />
          ))}
          {siguiente !== null && (
            <div className="silice-componer__siguiente">
              <p className="cds--type-body-compact-01">{siguiente.aviso}</p>
              <Button ref={botonSiguiente} kind="primary" size="md" onClick={siguiente.alPulsar}>
                {siguiente.boton}
              </Button>
            </div>
          )}
        </>
      )}
    </section>
  );
}
