import { anotarObservacion } from "../../api/mercado";
import type { Lado } from "../../api/mercado";
import { FormularioDeObservacion } from "./FormularioDeObservacion";

interface Props {
  lado: Lado;
  codigo: string;
  moneda: string;
  // Tras anotar, el estudio se vuelve a leer (las cifras cambian).
  alCambiar: () => void;
  // Avisa al lado si el formulario tiene algo escrito sin anotar.
  alCambiarSucio?: (sucio: boolean) => void;
}

// «Anotar una observación»: un precio visto en el mercado, en Bs o en USD (RF-230). El formulario es el de
// `FormularioDeObservacion` (el mismo que usa «Leer cotización» para teclear una línea): la moneda arranca en la de la carpeta
// y, en la otra, la pantalla dice que entra convertida con la tasa del BCV de su día (la cuenta la hace el servidor). El
// precio se envía tal como se escribió (lo interpreta el servidor).
export function AnotarObservacion({ lado, codigo, moneda, alCambiar, alCambiarSucio }: Props) {
  const id = `mercado-${lado}-anotar`;
  return (
    <section className="silice-mercado__bloque" aria-labelledby={`${id}-titulo`}>
      <h2 id={`${id}-titulo`} className="cds--type-heading-compact-02">
        Anotar una observación
      </h2>
      <FormularioDeObservacion
        id={id}
        lado={lado}
        nombre={{ titulo: `${id}-titulo` }}
        moneda={moneda}
        conFuente
        textoDelBoton="Anotar observación"
        textoEnviando="Anotando…"
        alCambiarSucio={alCambiarSucio}
        alEnviar={async ({ tipo, fuente, fecha, precio, moneda: monedaDelPrecio, nota }) => {
          const r = await anotarObservacion({ lado, codigo, fuente_tipo: tipo, fuente, fecha, precio, moneda: monedaDelPrecio, nota });
          alCambiar();
          return `Observación n.º ${r.id} anotada.`;
        }}
      />
    </section>
  );
}
