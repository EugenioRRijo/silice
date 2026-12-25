import { expect } from "vitest";
import { screen, waitFor } from "@testing-library/react";

// Carbon pone un span vacio con role="alert" en cada campo de texto; la alerta de verdad es la que trae texto.
export async function alertaConTexto(): Promise<HTMLElement> {
  return waitFor(() => {
    const alerta = screen.getAllByRole("alert").find((a) => (a.textContent ?? "").trim() !== "");
    if (!alerta) throw new Error("Todavia no hay una alerta con texto");
    return alerta;
  });
}

// El foco lo da un efecto pasivo (`useEffect`): llega despues del render que muestra el texto. Bajo carga, comprobarlo
// en el mismo instante lo ve todavia en <body> (CI 48438400886, intento 1): se espera a que llegue.
export async function esperarFoco(elemento: HTMLElement | null): Promise<void> {
  await waitFor(() => expect(elemento).toHaveFocus());
}
