import { Button } from "@carbon/react";
import { useEffect, useRef, useState } from "react";
import { anotarObservacion } from "../../api/mercado";
import { leerCifra, textoParaEscribir } from "../../indicadores/cifraEscrita";
import { CampoDeInsumoDeLaLinea, useInsumoDeLaLinea } from "./CampoDeInsumoDeLaLinea";
import type { BuscarInsumos } from "./CampoDeInsumoDeLaLinea";
import { FormularioDeObservacion } from "./FormularioDeObservacion";
import type { ValoresDeObservacion } from "./FormularioDeObservacion";
import { Cita } from "./LineaPropuesta";
import type { InsumoAnotado } from "./LineaPropuesta";
import { monedaLeida } from "./logicaCotizacion";

interface Props {
  // «rechazada» (la rechazó el validador) o «ilegible» («precio a convenir»): ninguna es una propuesta, las dos se teclean.
  clase: "rechazada" | "ilegible";
  n: number;
  insumo: string | null;
  fragmento: string | null;
  motivo: string;
  // El precio tal como lo escribió el modelo: solo se pone en el formulario si se lee como cifra.
  precioEscrito: string | null;
  buscar: BuscarInsumos;
  alVerEstudio: (insumo: InsumoAnotado) => void;
  alAnotar: (anuncio: string) => void;
}

// Una línea que Sílice no pudo usar, con su motivo y su fragmento, y «Teclear esta línea»: abre el mismo formulario de «Anotar una
// observación» (una sola puerta, §3.9) con lo leído ya escrito, y la anota por `/v1/mercado/observaciones`, como si se hubiera
// tecleado desde el estudio. La moneda arranca en la que dicen el precio o el fragmento (si dicen una sola); si no, queda sin
// elegir y es obligatoria: estas líneas no traen moneda y suponer bolívares anotaría «USD 12» como 12 Bs (supuesto S3, resuelto
// el 2026-12-13).
export function LineaPorTeclear({ clase, n, insumo, fragmento, motivo, precioEscrito, buscar, alVerEstudio, alAnotar }: Props) {
  const nombre = `Línea ${clase} ${n}`;
  const id = `leer-${clase}-${n}`;
  const campo = useInsumoDeLaLinea(`${id}-insumo`);
  const [abierto, setAbierto] = useState(false);
  const [anotada, setAnotada] = useState<{ id: number; insumo: InsumoAnotado } | null>(null);
  const botonDelEstudio = useRef<HTMLButtonElement>(null);

  // Al abrir el formulario el foco va a su primer control; al anotar, al paso siguiente (el formulario ya no está).
  useEffect(() => {
    if (abierto) document.getElementById(campo.id)?.focus();
  }, [abierto, campo.id]);
  useEffect(() => {
    if (anotada !== null) botonDelEstudio.current?.focus();
  }, [anotada]);

  const lectura = precioEscrito === null ? null : leerCifra(precioEscrito);
  const precioInicial = lectura !== null && "valor" in lectura ? textoParaEscribir(lectura.valor) : "";

  async function anotar({ tipo, fuente, fecha, precio, moneda, nota }: ValoresDeObservacion) {
    const elegido = campo.falta();
    if (elegido === null) return null;
    const r = await anotarObservacion({ lado: "compra", codigo: elegido.codigo, fuente_tipo: tipo, fuente, fecha, precio, moneda, nota });
    setAnotada({ id: r.id, insumo: { codigo: elegido.codigo, descripcion: elegido.descripcion } });
    alAnotar(`${nombre}: observación n.º ${r.id} anotada.`);
    return null;
  }

  return (
    <li className="silice-leer__linea" aria-label={nombre}>
      <h4 className="cds--type-heading-compact-01">
        {insumo ?? (clase === "ilegible" ? "Línea que no se pudo leer" : "Línea sin nombre de insumo")}
      </h4>
      <p className="cds--type-body-compact-01">{motivo}</p>
      {fragmento !== null && <Cita fragmento={fragmento} />}
      {anotada === null && (
        <>
          <Button
            kind="ghost"
            size="md"
            aria-label={`Teclear esta línea (${clase} ${n})`}
            aria-expanded={abierto}
            aria-controls={abierto ? id : undefined}
            onClick={() => setAbierto((v) => !v)}
          >
            Teclear esta línea
          </Button>
          {abierto && (
            <div id={id} className="silice-leer__edicion">
              <CampoDeInsumoDeLaLinea
                campo={campo}
                etiqueta={`Su insumo para la línea ${clase} ${n}`}
                ayuda="Escriba parte del nombre o el código y elíjalo de la lista."
                buscar={buscar}
              />
              <FormularioDeObservacion
                id={`${id}-form`}
                lado="compra"
                nombre={{ texto: `Teclear la ${nombre.toLowerCase()}` }}
                conFuente
                inicial={{ tipo: "cotizacion", precio: precioInicial, moneda: monedaLeida(precioEscrito, fragmento) }}
                monedaPorElegir
                textoDelBoton="Anotar observación"
                textoEnviando="Anotando…"
                alEnviar={anotar}
              />
            </div>
          )}
        </>
      )}
      {anotada !== null && (
        <>
          <p className="silice-leer__resultado">Observación n.º {anotada.id} anotada.</p>
          <Button ref={botonDelEstudio} kind="tertiary" size="md" onClick={() => alVerEstudio(anotada.insumo)}>
            {`Ver el estudio de ${anotada.insumo.descripcion}`}
          </Button>
        </>
      )}
    </li>
  );
}
