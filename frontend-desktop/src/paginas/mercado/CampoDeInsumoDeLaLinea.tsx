import { useState } from "react";
import { CampoConBusqueda } from "../../comun/CampoConBusqueda";
import type { GrupoDeResultados } from "../../comun/logicaBusqueda";
import { useAplicacion } from "../../shell/contexto";
import { SIN_INSUMO } from "./logica";
import type { InsumoDelCatalogo } from "./logica";

export type BuscarInsumos = (q: string, senal: AbortSignal, limite: number) => Promise<GrupoDeResultados<InsumoDelCatalogo>[]>;

export const FALTA_EL_INSUMO = "Elija el insumo de su carpeta para esta línea.";

// El insumo de la carpeta que la persona elige a mano para una línea de la cotización (el modelo no ve el catálogo, §3.2 del
// diseño). Lo escrito es una búsqueda: si cambia después de elegir, lo elegido se suelta, para que el insumo y lo que se ve en el
// campo nunca digan cosas distintas. `falta()` dice qué falta y lleva el foco al campo; devuelve `null` si ya hay insumo.
export function useInsumoDeLaLinea(id: string) {
  const [texto, setTexto] = useState("");
  const [insumo, setInsumo] = useState<InsumoDelCatalogo | null>(null);
  const [error, setError] = useState<string | null>(null);

  return {
    id,
    texto,
    insumo,
    error,
    alCambiarTexto(nuevo: string) {
      setTexto(nuevo);
      setError(null);
      if (insumo !== null && nuevo !== insumo.descripcion) setInsumo(null);
    },
    alElegir(elegido: InsumoDelCatalogo) {
      setTexto(elegido.descripcion);
      setInsumo(elegido);
      setError(null);
    },
    falta(): InsumoDelCatalogo | null {
      if (insumo !== null) return insumo;
      setError(FALTA_EL_INSUMO);
      document.getElementById(id)?.focus();
      return null;
    },
  };
}

interface Props {
  campo: ReturnType<typeof useInsumoDeLaLinea>;
  etiqueta: string;
  ayuda: string;
  buscar: BuscarInsumos;
}

export function CampoDeInsumoDeLaLinea({ campo, etiqueta, ayuda, buscar }: Props) {
  const { alExpirar } = useAplicacion();
  return (
    <CampoConBusqueda<InsumoDelCatalogo>
      id={campo.id}
      etiqueta={etiqueta}
      ayuda={ayuda}
      texto={campo.texto}
      alCambiarTexto={campo.alCambiarTexto}
      buscar={buscar}
      alElegir={(opcion) => campo.alElegir(opcion.valor)}
      vacio={SIN_INSUMO}
      alExpirar={alExpirar}
      tamano="md"
      invalido={campo.error !== null}
      textoInvalido={campo.error ?? undefined}
    />
  );
}
