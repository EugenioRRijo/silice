import { Button } from "@carbon/react";
import type { JSX } from "react";

interface Props {
  // Lo describen los «Quitar» impedidos (`aria-describedby`).
  id: string;
  texto: string;
  // «Ir a la cantidad rechazada»: lleva el foco al campo que el servidor rechazó.
  rotuloDelBoton: string;
  alIr: () => void;
}

// Por qué «Quitar» no sale: el servidor rechazó (422) algo de lo escrito y sigue sin corregir. Quitar una línea o una partida
// daría por aceptado lo rechazado y borraría su aviso sin que el servidor lo hubiera visto; hasta que se corrija o se
// restaure con Esc, la razón queda a la vista, con texto, junto al aviso del servidor. Lo comparten el Presupuesto y el APU.
export function ImpedimentoDeQuitar({ id, texto, rotuloDelBoton, alIr }: Props): JSX.Element {
  return (
    <div id={id} className="silice-hoja__impedimento cds--type-body-compact-01">
      <p>{texto}</p>
      <Button kind="tertiary" size="sm" onClick={alIr}>
        {rotuloDelBoton}
      </Button>
    </div>
  );
}
