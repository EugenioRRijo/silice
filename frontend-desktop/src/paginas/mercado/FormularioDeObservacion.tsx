import { Button, RadioButton, RadioButtonGroup, Select, SelectItem } from "@carbon/react";
import { useEffect, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { ErrorDeApi } from "../../api/cliente";
import type { Lado } from "../../api/mercado";
import { AvisoError } from "../../comun/AvisoError";
import { CampoTexto } from "../../comun/CampoTexto";
import { MONEDAS, monedaDe, rotuloDeMoneda } from "../../comun/monedas";
import type { Moneda } from "../../comun/monedas";
import { AYUDA_CIFRAS, leerCifra } from "../../indicadores/cifraEscrita";
import { useAplicacion } from "../../shell/contexto";
import { useFormularioSucio } from "../../shell/sucio";
import { FUENTES, describirError, fuenteInicial, hoyIso } from "./logica";

const FALTA_LA_FECHA = "Escriba la fecha en que vio el precio.";
const FALTA_LA_MONEDA = "Elija la moneda del precio.";

// Lo que la persona escribe al anotar un precio visto en el mercado. El precio queda como lo escribió (lo interpreta el
// servidor con `aplicacion/cifras.py`); antes se revisa con la misma regla para decir el error en el campo.
export interface ValoresDeObservacion {
  tipo: string;
  fuente: string;
  fecha: string;
  precio: string;
  moneda: Moneda;
  nota: string;
}

interface Props {
  id: string;
  lado: Lado;
  // El nombre accesible del formulario: el id del título que lo encabeza, o un texto propio si no tiene título.
  nombre: { titulo: string } | { texto: string };
  // La moneda de la carpeta, solo para decir cómo entra una observación en la otra. Sin ella la ayuda es general.
  moneda?: string;
  // «De dónde sale» y «Fuente»: se piden al teclear una observación; al decidir una propuesta de la lectura la fuente es la
  // cotización y la pone el servidor.
  conFuente: boolean;
  inicial?: Partial<ValoresDeObservacion>;
  // La moneda arranca sin elegir (y es obligatoria) cuando ni `inicial` ni la de la carpeta la traen: para una línea de una
  // cotización que no dice en qué moneda está, donde suponer bolívares anotaría «USD 12» como 12 Bs (supuesto S3 de la ficha).
  monedaPorElegir?: boolean;
  textoDelBoton: string;
  textoEnviando: string;
  // Entrega lo escrito y devuelve lo que se le dice a la persona al terminar, o `null` si quien llama ya lo dijo por su cuenta
  // (por ejemplo, que falta elegir el insumo): en ese caso no se borra nada. Si lanza, el error se muestra junto al botón.
  alEnviar: (valores: ValoresDeObservacion) => Promise<string | null>;
  alCambiarSucio?: (sucio: boolean) => void;
  // Con «Cancelar» a la par del botón: quien llama decide qué pasa (cerrar el formulario).
  alCancelar?: () => void;
  // El foco va al precio al montarse: el formulario se abre por una orden de la persona («Editar») y no debe dejarla fuera.
  enfocarAlMontar?: boolean;
  tituloDelError?: string;
  children?: ReactNode;
}

// El formulario de «Anotar una observación» (RF-230): un precio visto en el mercado, en Bs o en USD. La moneda arranca en la de
// la carpeta (o sin elegir, con `monedaPorElegir`) y se elige a la vista (dos opciones: botones de opción); en la otra, dice que entra convertida con la tasa del
// BCV de su día (la cuenta la hace el servidor). Tras anotar, la moneda elegida se queda: la siguiente cotización suele venir en
// la misma. Los demás errores de la API (fuente vacía, fecha futura, precio no positivo) se dicen con su mensaje tal cual.
// Es UNA sola puerta de entrada (diseño de la capacidad A, §3.9): la usan «Anotar una observación» del estudio y, con lo leído
// ya escrito, «Editar» y «Teclear esta línea» de «Leer cotización».
export function FormularioDeObservacion({
  id,
  lado,
  nombre,
  moneda,
  conFuente,
  inicial,
  monedaPorElegir = false,
  textoDelBoton,
  textoEnviando,
  alEnviar,
  alCambiarSucio,
  alCancelar,
  enfocarAlMontar = false,
  tituloDelError = "No se anotó la observación",
}: Props) {
  const { alExpirar } = useAplicacion();
  const [tipo, setTipo] = useState(inicial?.tipo ?? fuenteInicial(lado));
  const [fuente, setFuente] = useState(inicial?.fuente ?? "");
  const [fecha, setFecha] = useState(inicial?.fecha ?? hoyIso());
  const [precio, setPrecio] = useState(inicial?.precio ?? "");
  const [monedaDelPrecio, setMonedaDelPrecio] = useState<Moneda | null>(
    () => inicial?.moneda ?? monedaDe(moneda) ?? (monedaPorElegir ? null : MONEDAS[0]),
  );
  const [nota, setNota] = useState(inicial?.nota ?? "");
  const [errorDeLaFecha, setErrorDeLaFecha] = useState<string | null>(null);
  const [errorDeLaMoneda, setErrorDeLaMoneda] = useState<string | null>(null);
  const [errorDelPrecio, setErrorDelPrecio] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [hecho, setHecho] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const sucio =
    fuente.trim() !== (inicial?.fuente ?? "").trim() ||
    precio.trim() !== (inicial?.precio ?? "").trim() ||
    nota.trim() !== (inicial?.nota ?? "").trim();
  useFormularioSucio("mercado", sucio);
  useEffect(() => {
    alCambiarSucio?.(sucio);
  }, [sucio, alCambiarSucio]);
  useEffect(() => {
    if (enfocarAlMontar) document.getElementById(`${id}-precio`)?.focus();
  }, [enfocarAlMontar, id]);

  async function anotar(evento: FormEvent) {
    evento.preventDefault();
    // Mientras envía, el botón sigue a la vista con aria-disabled y no se vuelve a enviar.
    if (enviando) return;
    setError(null);
    setHecho(null);
    // Se dice todo lo que falta y el foco va al primer campo con error, en el orden en que se ven: fecha, moneda y precio.
    const lectura = leerCifra(precio);
    const faltaLaFecha = fecha.trim() === "";
    setErrorDeLaFecha(faltaLaFecha ? FALTA_LA_FECHA : null);
    setErrorDeLaMoneda(monedaDelPrecio === null ? FALTA_LA_MONEDA : null);
    setErrorDelPrecio("error" in lectura ? lectura.error : null);
    if (faltaLaFecha || monedaDelPrecio === null || "error" in lectura) {
      const primero = faltaLaFecha ? "fecha" : monedaDelPrecio === null ? `moneda-${MONEDAS[0]}` : "precio";
      document.getElementById(`${id}-${primero}`)?.focus();
      return;
    }
    setEnviando(true);
    try {
      const dicho = await alEnviar({ tipo, fuente, fecha, precio, moneda: monedaDelPrecio, nota });
      if (dicho !== null) {
        setFuente("");
        setPrecio("");
        setNota("");
        setHecho(dicho);
      }
    } catch (e) {
      if (e instanceof ErrorDeApi && e.estado === 401) alExpirar();
      setError(e);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <>
      <form
        className="silice-mercado__anotar"
        {...("titulo" in nombre ? { "aria-labelledby": nombre.titulo } : { "aria-label": nombre.texto })}
        onSubmit={(e) => void anotar(e)}
        noValidate
      >
        {conFuente && (
          <>
            <Select id={`${id}-tipo`} labelText="De dónde sale" size="md" value={tipo} onChange={(e) => setTipo(e.target.value)}>
              {FUENTES.map(([valor, nombreDeFuente]) => (
                <SelectItem key={valor} value={valor} text={nombreDeFuente} />
              ))}
            </Select>
            <CampoTexto
              id={`${id}-fuente`}
              labelText="Fuente"
              helperText="Quién o dónde: el proveedor, el competidor o la cotización."
              size="md"
              maxLength={200}
              value={fuente}
              onChange={(e) => setFuente(e.target.value)}
            />
          </>
        )}
        <CampoTexto
          id={`${id}-fecha`}
          labelText="Fecha"
          helperText="El día en que vio el precio; no puede ser posterior a hoy."
          size="md"
          type="date"
          max={hoyIso()}
          value={fecha}
          invalid={errorDeLaFecha !== null}
          invalidText={errorDeLaFecha ?? ""}
          {...describirError(`${id}-fecha`, errorDeLaFecha !== null)}
          onChange={(e) => {
            setFecha(e.target.value);
            setErrorDeLaFecha(null);
          }}
        />
        <RadioButtonGroup
          name={`${id}-moneda`}
          legendText="Moneda del precio"
          valueSelected={monedaDelPrecio ?? ""}
          invalid={errorDeLaMoneda !== null}
          invalidText={errorDeLaMoneda ?? ""}
          helperText={
            monedaDelPrecio === null
              ? "No se sabe en qué moneda está el precio: elíjala."
              : moneda === undefined
                ? "Si no es la moneda de su carpeta, entra en las cifras convertido con la tasa del BCV del día de la observación."
                : monedaDelPrecio === moneda
                  ? undefined
                  : `Entra en las cifras convertido a ${moneda} con la tasa del BCV del día de la observación.`
          }
          onChange={(valor) => {
            setMonedaDelPrecio((actual) => monedaDe(valor) ?? actual);
            setErrorDeLaMoneda(null);
          }}
        >
          {MONEDAS.map((m) => (
            <RadioButton key={m} id={`${id}-moneda-${m}`} labelText={rotuloDeMoneda(m)} value={m} />
          ))}
        </RadioButtonGroup>
        <CampoTexto
          id={`${id}-precio`}
          labelText={monedaDelPrecio === null ? "Precio" : `Precio (${monedaDelPrecio})`}
          helperText={AYUDA_CIFRAS}
          size="md"
          inputMode="decimal"
          autoComplete="off"
          value={precio}
          invalid={errorDelPrecio !== null}
          invalidText={errorDelPrecio ?? ""}
          {...describirError(`${id}-precio`, errorDelPrecio !== null)}
          onChange={(e) => {
            setPrecio(e.target.value);
            setErrorDelPrecio(null);
          }}
        />
        <CampoTexto
          id={`${id}-nota`}
          labelText="Nota (opcional)"
          helperText="Condiciones del precio: contado, a crédito, flete incluido…"
          size="md"
          maxLength={500}
          value={nota}
          onChange={(e) => setNota(e.target.value)}
        />
        <div className="silice-mercado__ancho silice-mercado__botones">
          <Button type="submit" kind="secondary" size="md" aria-disabled={enviando ? "true" : undefined}>
            {enviando ? textoEnviando : textoDelBoton}
          </Button>
          {alCancelar && (
            <Button type="button" kind="ghost" size="md" onClick={alCancelar}>
              Cancelar
            </Button>
          )}
        </div>
      </form>
      <AvisoError error={error} titulo={tituloDelError} />
      <p role="status" className="silice-mercado__estado cds--type-body-compact-01">
        {hecho ?? ""}
      </p>
    </>
  );
}
