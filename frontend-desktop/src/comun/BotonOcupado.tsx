import { Button } from "@carbon/react";
import type { ComponentProps, JSX } from "react";

type PropiedadesBoton = ComponentProps<typeof Button>;

// Un botón que está enviando no se deshabilita: `disabled` lo saca del orden de tabulación y suelta el foco justo cuando la
// persona espera la respuesta. Se queda a la vista con `aria-disabled` y su clic se ignora (mismo criterio que `BotonInactivo`,
// que además explica el motivo). `ref` y el resto de las propiedades pasan al botón de Carbon.
export function BotonOcupado({ ocupado, onClick, ...resto }: PropiedadesBoton & { ocupado: boolean }): JSX.Element {
  return (
    <Button
      {...resto}
      aria-disabled={ocupado ? "true" : undefined}
      onClick={(evento) => {
        if (!ocupado) onClick?.(evento);
      }}
    />
  );
}
