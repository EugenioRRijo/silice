import { Button, RadioButton, RadioButtonGroup, Select, SelectItem } from "@carbon/react";
import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { ErrorDeApi } from "../../api/cliente";
import { anotarObservacion } from "../../api/mercado";
import type { Lado } from "../../api/mercado";
import { AvisoError } from "../../comun/AvisoError";
import { CampoTexto } from "../../comun/CampoTexto";
import { MONEDAS, monedaDe, rotuloDeMoneda } from "../../comun/monedas";
import { AYUDA_CIFRAS, leerCifra } from "../../indicadores/cifraEscrita";
import { useAplicacion } from "../../shell/contexto";
import { useFormularioSucio } from "../../shell/sucio";
import { FUENTES, describirError, fuenteInicial, hoyIso } from "./logica";

interface Props {
  lado: Lado;
  codigo: string;
  moneda: string;
  // Tras anotar, el estudio se vuelve a leer (las cifras cambian).
  alCambiar: () => void;
  // Avisa al lado si el formulario tiene algo escrito sin anotar.
  alCambiarSucio?: (sucio: boolean) => void;
}

// «Anotar una observación»: un precio visto en el mercado, en Bs o en USD (RF-230). La moneda arranca en la de la carpeta
// y se elige a la vista (dos opciones: botones de opción); en la otra, la pantalla dice que entra en las cifras convertida
// con la tasa del BCV de su día (la cuenta la hace el servidor). Tras anotar, la moneda elegida se queda: la siguiente
// cotización suele venir en la misma. El precio se envia tal como se escribio (lo interpreta el servidor); antes se
// revisa con la misma regla para decir el error en el campo. Los demas errores de la API (fuente vacia, fecha futura,
// precio no positivo) se dicen con su mensaje tal cual.
export function AnotarObservacion({ lado, codigo, moneda, alCambiar, alCambiarSucio }: Props) {
  const { alExpirar } = useAplicacion();
  const [tipo, setTipo] = useState(fuenteInicial(lado));
  const [fuente, setFuente] = useState("");
  const [fecha, setFecha] = useState(hoyIso);
  const [precio, setPrecio] = useState("");
  const [monedaDelPrecio, setMonedaDelPrecio] = useState(() => monedaDe(moneda) ?? MONEDAS[0]);
  const [nota, setNota] = useState("");
  const [errorDelPrecio, setErrorDelPrecio] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [hecho, setHecho] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const id = `mercado-${lado}-anotar`;

  const sucio = fuente.trim() !== "" || precio.trim() !== "" || nota.trim() !== "";
  useFormularioSucio("mercado", sucio);
  useEffect(() => {
    alCambiarSucio?.(sucio);
  }, [sucio, alCambiarSucio]);

  async function anotar(evento: FormEvent) {
    evento.preventDefault();
    setError(null);
    setHecho(null);
    const lectura = leerCifra(precio);
    if ("error" in lectura) {
      setErrorDelPrecio(lectura.error);
      document.getElementById(`${id}-precio`)?.focus();
      return;
    }
    setEnviando(true);
    try {
      const r = await anotarObservacion({ lado, codigo, fuente_tipo: tipo, fuente, fecha, precio, moneda: monedaDelPrecio, nota });
      setFuente("");
      setPrecio("");
      setNota("");
      setHecho(`Observación n.º ${r.id} anotada.`);
      alCambiar();
    } catch (e) {
      if (e instanceof ErrorDeApi && e.estado === 401) alExpirar();
      setError(e);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section className="silice-mercado__bloque" aria-labelledby={`${id}-titulo`}>
      <h2 id={`${id}-titulo`} className="cds--type-heading-compact-02">
        Anotar una observación
      </h2>
      <form className="silice-mercado__anotar" aria-labelledby={`${id}-titulo`} onSubmit={(e) => void anotar(e)} noValidate>
        <Select id={`${id}-tipo`} labelText="De dónde sale" size="md" value={tipo} onChange={(e) => setTipo(e.target.value)}>
          {FUENTES.map(([valor, nombre]) => (
            <SelectItem key={valor} value={valor} text={nombre} />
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
        <CampoTexto
          id={`${id}-fecha`}
          labelText="Fecha"
          helperText="El día en que vio el precio; no puede ser posterior a hoy."
          size="md"
          type="date"
          max={hoyIso()}
          value={fecha}
          onChange={(e) => setFecha(e.target.value)}
        />
        <RadioButtonGroup
          name={`${id}-moneda`}
          legendText="Moneda del precio"
          valueSelected={monedaDelPrecio}
          helperText={
            monedaDelPrecio === moneda
              ? undefined
              : `Entra en las cifras convertido a ${moneda} con la tasa del BCV del día de la observación.`
          }
          onChange={(valor) => setMonedaDelPrecio((actual) => monedaDe(valor) ?? actual)}
        >
          {MONEDAS.map((m) => (
            <RadioButton key={m} id={`${id}-moneda-${m}`} labelText={rotuloDeMoneda(m)} value={m} />
          ))}
        </RadioButtonGroup>
        <CampoTexto
          id={`${id}-precio`}
          labelText={`Precio (${monedaDelPrecio})`}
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
        <div className="silice-mercado__ancho">
          <Button type="submit" kind="secondary" size="md" disabled={enviando}>
            {enviando ? "Anotando…" : "Anotar observación"}
          </Button>
        </div>
      </form>
      <AvisoError error={error} titulo="No se anotó la observación" />
      <p role="status" className="silice-mercado__estado cds--type-body-compact-01">
        {hecho ?? ""}
      </p>
    </section>
  );
}
