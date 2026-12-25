import { Button, RadioButton, RadioButtonGroup } from "@carbon/react";
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { ErrorDeApi } from "../../api/cliente";
import { categoriaSinLectura, disponibilidadDeLectura, leerCotizacion, lecturaDeCotizacion } from "../../api/cotizaciones";
import type { CotizacionDisponible, EntradaDeLectura, LecturaDeCotizacion } from "../../api/cotizaciones";
import { AreaTexto } from "../../comun/AreaTexto";
import { AvisoError } from "../../comun/AvisoError";
import { BotonInactivo } from "../../comun/BotonInactivo";
import { BotonOcupado } from "../../comun/BotonOcupado";
import { FranjaDelPaso } from "../../comun/FranjaDelPaso";
import { QueEsEsto } from "../../comun/QueEsEsto";
import { SubidaArchivo } from "../../comun/SubidaArchivo";
import { InlineNotification } from "../../comun/carbonEs";
import { formatoEsVe } from "../../indicadores/formatoEsVe";
import { useAplicacion } from "../../shell/contexto";
import { LineaPorTeclear } from "./LineaPorTeclear";
import { LineaPropuesta } from "./LineaPropuesta";
import type { Decision, InsumoAnotado } from "./LineaPropuesta";
import { buscadorDeInsumos } from "./logica";
import { deLineas, extensionesDe, formatosEscritos, textoDeLaEntrada, textoSinLectura } from "./logicaCotizacion";

interface Props {
  // «Teclear la observación»: lleva a «Lo que compramos», donde se tecleaba siempre. Es la salida de toda falta de lectura.
  alTeclear: () => void;
  // El paso siguiente de una línea anotada: el estudio de su insumo.
  alVerEstudio: (insumo: InsumoAnotado) => void;
}

type Disponibilidad =
  | { estado: "cargando" }
  | { estado: "listo"; datos: CotizacionDisponible }
  | { estado: "error"; error: unknown };

const FALTA_LA_COTIZACION = "Pegue el texto de la cotización o suba un archivo.";

// «Leer cotización» (capacidad A, T10; ficha en docs/planes/2026-12-13-ficha-leer-cotizacion.md): pegar el texto o subir el
// archivo de una cotización, ver lo que Sílice leyó línea por línea y decidir cada una. Con la decisión de la empresa de no
// enviar cotizaciones fuera del equipo (D2 = «No»), hoy la lectura automática no tiene quién la haga: la pantalla lo dice con
// su causa y manda a teclear, sin formularios que no sirvan. Una pestaña del estudio y no un diálogo: es una captura larga
// (UX-23) y conserva la lectura al ir al estudio de un insumo y volver.
export function LeerCotizacion({ alTeclear, alVerEstudio }: Props) {
  const { alExpirar } = useAplicacion();
  const idTitulo = useId();
  const [disponible, setDisponible] = useState<Disponibilidad>({ estado: "cargando" });
  // Lo que se dice en la región viva de la pantalla: cada estado y cada línea decidida, una vez.
  const [aviso, setAviso] = useState("");

  useEffect(() => {
    let vigente = true;
    disponibilidadDeLectura().then(
      (datos) => {
        if (vigente) setDisponible({ estado: "listo", datos });
      },
      (error: unknown) => {
        if (!vigente) return;
        if (error instanceof ErrorDeApi && error.estado === 401) alExpirar();
        setDisponible({ estado: "error", error });
      },
    );
    return () => {
      vigente = false;
    };
  }, [alExpirar]);

  return (
    <section className="silice-mercado__lado silice-leer" aria-labelledby={idTitulo}>
      <div className="silice-leer__cabecera">
        <h2 id={idTitulo} className="cds--type-heading-compact-02">
          Leer cotización
        </h2>
        <QueEsEsto titulo="Leer cotización">
          <p>Pegue el texto de la cotización de un proveedor, o suba su PDF o una foto, y Sílice propone un precio por cada línea.</p>
          <p>
            Sílice no anota nada sola: usted elige el insumo de su carpeta en cada línea y decide si la acepta, la edita o la rechaza.
          </p>
          <p>Lo que anota entra al estudio de mercado como una observación de tipo «Cotización», igual que si la tecleara.</p>
          <p>Si Sílice no puede leer la cotización, teclee la observación en «Lo que compramos».</p>
        </QueEsEsto>
      </div>
      <div role="status" aria-live="polite" aria-atomic="true" aria-label="Avisos de la lectura" className="cds--visually-hidden">
        {aviso}
      </div>
      {disponible.estado === "cargando" && <p className="cds--type-body-compact-01">Revisando si Sílice puede leer cotizaciones…</p>}
      {disponible.estado === "error" && (
        <>
          <AvisoError error={disponible.error} titulo="No se pudo saber si Sílice puede leer cotizaciones" />
          <div className="silice-mercado__botones">
            <Button kind="primary" size="md" onClick={alTeclear}>
              Teclear la observación
            </Button>
          </div>
        </>
      )}
      {disponible.estado === "listo" && !disponible.datos.disponible && (
        <SinLectura categoria={disponible.datos.categoria} alTeclear={alTeclear} />
      )}
      {disponible.estado === "listo" && disponible.datos.disponible && (
        <Lectora datos={disponible.datos} alTeclear={alTeclear} alVerEstudio={alVerEstudio} alAvisar={setAviso} />
      )}
    </section>
  );
}

// Sin lectura automática: dice por qué (según la categoría que informa la API) y deja teclear. «Leer la cotización» sigue a la vista,
// sin el atributo `disabled`, y al pulsarlo repite la causa: nadie se queda sin saber qué falta.
function SinLectura({ categoria, alTeclear }: { categoria: CotizacionDisponible["categoria"]; alTeclear: () => void }) {
  const causa = textoSinLectura(categoria);
  return (
    <>
      <InlineNotification kind="info" lowContrast hideCloseButton title="La lectura automática no está disponible" subtitle={causa} />
      <div className="silice-mercado__botones">
        <Button kind="primary" size="md" onClick={alTeclear}>
          Teclear la observación
        </Button>
        <BotonInactivo kind="tertiary" size="md" motivo={causa}>
          Leer la cotización
        </BotonInactivo>
      </div>
    </>
  );
}

interface PropsDeLectora {
  datos: CotizacionDisponible;
  alTeclear: () => void;
  alVerEstudio: (insumo: InsumoAnotado) => void;
  alAvisar: (texto: string) => void;
}

function Lectora({ datos, alTeclear, alVerEstudio, alAvisar }: PropsDeLectora) {
  const { alExpirar } = useAplicacion();
  const id = useId();
  const idTexto = `${id}-texto`;
  const idLineas = `${id}-lineas`;
  const idRechazadas = `${id}-rechazadas`;
  const idEstado = `${id}-estado`;
  const buscar = useMemo(() => buscadorDeInsumos(), []);
  const conArchivo = extensionesDe(datos.formatos).length > 0;
  const [modo, setModo] = useState<"texto" | "archivo">("texto");
  const [texto, setTexto] = useState("");
  const [archivo, setArchivo] = useState<File | null>(null);
  // La imagen que se envió (no la que se está eligiendo), para compararla con lo leído (L-IMG del diseño): se queda junto a las
  // líneas. Es una dirección local del navegador que se suelta al reemplazarla y al salir; en un entorno sin esa función, o con un
  // archivo que no es imagen, no hay vista previa.
  const [imagen, setImagen] = useState<string | null>(null);
  const direccionDeLaImagen = useRef<string | null>(null);
  const [falta, setFalta] = useState<string | null>(null);
  const [leyendo, setLeyendo] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [lectura, setLectura] = useState<LecturaDeCotizacion | null>(null);
  const [decisiones, setDecisiones] = useState<Record<string, Decision>>({});
  const campoDeTexto = useRef<HTMLTextAreaElement>(null);

  // Al llegar la lectura (o cambiar su estado) el foco va a lo primero que muestra: las líneas, las que no se pudieron usar o,
  // si no hay ninguna (lectura fallida o vacía), el estado de la lectura, que siempre existe. No al volver a pedirla tras un 409.
  const claveDeFoco = lectura === null ? null : `${lectura.sesion_id}:${lectura.estado}`;
  useEffect(() => {
    if (claveDeFoco === null) return;
    (document.getElementById(idLineas) ?? document.getElementById(idRechazadas) ?? document.getElementById(idEstado))?.focus();
  }, [claveDeFoco, idLineas, idRechazadas, idEstado]);

  useEffect(
    () => () => {
      if (direccionDeLaImagen.current !== null) URL.revokeObjectURL(direccionDeLaImagen.current);
    },
    [],
  );

  function guardarImagen(archivoEnviado: File | null) {
    if (direccionDeLaImagen.current !== null) URL.revokeObjectURL(direccionDeLaImagen.current);
    const hayImagen = archivoEnviado !== null && archivoEnviado.type.startsWith("image/") && typeof URL.createObjectURL === "function";
    direccionDeLaImagen.current = hayImagen ? URL.createObjectURL(archivoEnviado) : null;
    setImagen(direccionDeLaImagen.current);
  }

  function mostrar(nueva: LecturaDeCotizacion) {
    setLectura(nueva);
    setDecisiones({});
    setError(null);
    alAvisar(anuncioDe(nueva));
  }

  async function leer() {
    const entrada: EntradaDeLectura | null =
      modo === "texto" ? (texto.trim() === "" ? null : { texto }) : archivo === null ? null : { archivo };
    if (entrada === null) {
      setFalta(FALTA_LA_COTIZACION);
      if (modo === "texto") campoDeTexto.current?.focus();
      return;
    }
    setFalta(null);
    setError(null);
    setLeyendo(true);
    alAvisar("Leyendo la cotización…");
    try {
      const nueva = await leerCotizacion(entrada);
      guardarImagen("archivo" in entrada ? entrada.archivo : null);
      mostrar(nueva);
    } catch (e) {
      if (e instanceof ErrorDeApi && e.estado === 401) alExpirar();
      alAvisar("");
      setError(e);
    } finally {
      setLeyendo(false);
    }
  }

  // Vuelve a pedir la lectura a la API: lo hace «Ver si ya terminó» y quien tuvo un 409 para saber en qué quedó la línea.
  const recargar = useCallback(async (): Promise<LecturaDeCotizacion | null> => {
    if (lectura === null) return null;
    try {
      const nueva = await lecturaDeCotizacion(lectura.sesion_id);
      setLectura(nueva);
      return nueva;
    } catch {
      return null;
    }
  }, [lectura]);

  async function consultar() {
    if (lectura === null) return;
    setError(null);
    setLeyendo(true);
    try {
      mostrar(await lecturaDeCotizacion(lectura.sesion_id));
    } catch (e) {
      if (e instanceof ErrorDeApi && e.estado === 401) alExpirar();
      setError(e);
    } finally {
      setLeyendo(false);
    }
  }

  // Vuelve a la entrada. «Leer otra vez» conserva lo escrito; «Leer otra cotización» la deja en blanco.
  function volver(conservar: boolean) {
    setLectura(null);
    setDecisiones({});
    setError(null);
    guardarImagen(null);
    alAvisar("");
    if (!conservar) {
      setTexto("");
      setArchivo(null);
    }
    setTimeout(() => campoDeTexto.current?.focus(), 0);
  }

  function alDecidir(propuestaId: string, decision: Decision, anuncio: string) {
    setDecisiones((previas) => ({ ...previas, [propuestaId]: decision }));
    alAvisar(anuncio);
  }

  const categoria = error === null ? null : categoriaSinLectura(error);

  if (lectura === null) {
    return (
      <>
        <p className="silice-mercado__nota cds--type-body-compact-01">
          Pegue una cotización o suba su archivo: Sílice propone el precio de cada línea y usted decide cuáles anota.
        </p>
        <div className="silice-leer__entrada">
          {conArchivo && (
            <RadioButtonGroup
              name={`${id}-modo`}
              legendText="Cómo entra la cotización"
              valueSelected={modo}
              onChange={(valor) => {
                setModo(valor === "archivo" ? "archivo" : "texto");
                setFalta(null);
              }}
            >
              <RadioButton id={`${id}-modo-texto`} labelText="Pegar el texto" value="texto" />
              <RadioButton id={`${id}-modo-archivo`} labelText={`Subir un archivo (${formatosEscritos(datos.formatos)})`} value="archivo" />
            </RadioButtonGroup>
          )}
          {modo === "texto" ? (
            <AreaTexto
              id={idTexto}
              ref={campoDeTexto}
              labelText="Texto de la cotización"
              helperText={`Hasta ${formatoEsVe(String(datos.topes.caracteres))} caracteres.`}
              rows={8}
              value={texto}
              invalid={falta !== null}
              invalidText={falta ?? ""}
              onChange={(e) => {
                setTexto(e.target.value);
                setFalta(null);
              }}
            />
          ) : (
            <div>
              <SubidaArchivo
                etiqueta={`Suelte aquí la cotización (${formatosEscritos(datos.formatos)}) o haga clic para elegirla`}
                extensiones={extensionesDe(datos.formatos)}
                alElegir={(elegido) => {
                  setArchivo(elegido);
                  setFalta(null);
                }}
              />
              {archivo !== null && (
                <p className="cds--type-body-compact-01">
                  Archivo elegido: <strong>{archivo.name}</strong>
                </p>
              )}
              <AvisoError error={falta} titulo="Falta la cotización" />
            </div>
          )}
          <p className="cds--type-body-compact-01">{textoDeLaEntrada(datos)}</p>
          <div className="silice-mercado__botones">
            <BotonOcupado kind="primary" size="md" ocupado={leyendo} onClick={() => void leer()}>
              {leyendo ? "Leyendo…" : "Leer la cotización"}
            </BotonOcupado>
          </div>
        </div>
        {error !== null && categoria !== null && (
          <>
            <InlineNotification kind="error" role="alert" lowContrast hideCloseButton title="La lectura automática no está disponible ahora" subtitle={textoSinLectura(categoria)} />
            <div className="silice-mercado__botones">
              <Button kind="secondary" size="md" onClick={alTeclear}>
                Teclear la observación
              </Button>
            </div>
          </>
        )}
        {error !== null && categoria === null && <AvisoError error={error} titulo="No se pudo leer la cotización" />}
      </>
    );
  }

  const pendientes = lectura.propuestas.filter((p) => decisiones[p.id] === undefined && p.estado === "pendiente").length;
  const nTeclear = lectura.rechazos.length + lectura.ilegibles.length;
  const terminada = lectura.propuestas.length > 0 && pendientes === 0;

  return (
    <>
      <div id={idEstado} tabIndex={-1} role="group" aria-label="Estado de la lectura" className="silice-leer__estado">
        <EstadoDeLaLectura lectura={lectura} />
      </div>
      {lectura.rechazo_de_la_lectura !== null && (
        <p className="cds--type-body-compact-01">{lectura.rechazo_de_la_lectura.motivo}</p>
      )}
      <div className="silice-mercado__botones">
        {lectura.estado === "en_curso" && (
          <BotonOcupado kind="secondary" size="md" ocupado={leyendo} onClick={() => void consultar()}>
            Ver si ya terminó
          </BotonOcupado>
        )}
        {(lectura.estado === "incompleta" || lectura.estado === "fallida") && (
          <Button kind={lectura.estado === "fallida" ? "primary" : "secondary"} size="md" onClick={alTeclear}>
            Teclear la observación
          </Button>
        )}
        {(lectura.estado === "incompleta" || lectura.estado === "fallida") && (
          <Button kind="ghost" size="md" onClick={() => volver(true)}>
            Leer otra vez
          </Button>
        )}
        {!terminada && lectura.estado !== "fallida" && (
          <Button kind="ghost" size="md" onClick={() => volver(false)}>
            Leer otra cotización
          </Button>
        )}
      </div>
      <AvisoError error={error} titulo="No se pudo ver si la lectura terminó" />
      {lectura.propuestas.length > 0 || nTeclear > 0 ? (
        <div className={imagen === null ? "silice-leer__resultado-cuerpo" : "silice-leer__resultado-cuerpo silice-leer__resultado-cuerpo--con-imagen"}>
          {imagen !== null && (
            <figure className="silice-leer__imagen">
              <img src={imagen} alt="La cotización que se envió, para comparar con lo que se leyó" />
            </figure>
          )}
          <div className="silice-leer__listas">
            {lectura.propuestas.length === 0 && lectura.estado !== "fallida" && (
              <p className="cds--type-body-compact-01">Sílice no dejó ninguna línea lista para aceptar.</p>
            )}
            {lectura.propuestas.length > 0 && (
              <>
                <p className="cds--type-body-compact-01">
                  {`Sílice leyó ${deLineas(lectura.propuestas.length)}; revise cada una y elija su insumo: ninguna se anota sola.`}
                </p>
                <h3 id={idLineas} tabIndex={-1} className="cds--type-heading-compact-01 silice-leer__titulo">
                  Líneas leídas
                </h3>
                <ul aria-labelledby={idLineas} className="silice-leer__lineas">
                  {lectura.propuestas.map((p, i) => (
                    <LineaPropuesta
                      key={p.id}
                      n={i + 1}
                      propuesta={p}
                      sesionId={lectura.sesion_id}
                      buscar={buscar}
                      decision={decisiones[p.id]}
                      alDecidir={alDecidir}
                      alVerEstudio={alVerEstudio}
                      alRecargar={recargar}
                    />
                  ))}
                </ul>
              </>
            )}
            {nTeclear > 0 && (
              <>
                <h3 id={idRechazadas} tabIndex={-1} className="cds--type-heading-compact-01 silice-leer__titulo">
                  Líneas que Sílice no pudo usar
                </h3>
                <ul aria-labelledby={idRechazadas} className="silice-leer__lineas">
                  {lectura.rechazos.map((r, i) => (
                    <LineaPorTeclear
                      key={`rechazada-${i}`}
                      clase="rechazada"
                      n={i + 1}
                      insumo={r.insumo}
                      fragmento={r.fragmento}
                      motivo={r.motivo}
                      precioEscrito={r.precio}
                      buscar={buscar}
                      alVerEstudio={alVerEstudio}
                      alAnotar={alAvisar}
                    />
                  ))}
                  {lectura.ilegibles.map((l, i) => (
                    <LineaPorTeclear
                      key={`ilegible-${i}`}
                      clase="ilegible"
                      n={i + 1}
                      insumo={null}
                      fragmento={l.fragmento}
                      motivo={l.motivo}
                      precioEscrito={null}
                      buscar={buscar}
                      alVerEstudio={alVerEstudio}
                      alAnotar={alAvisar}
                    />
                  ))}
                </ul>
              </>
            )}
          </div>
        </div>
      ) : null}
      {terminada && (
        <FranjaDelPaso
          tipo="siguiente"
          texto="leer otra cotización."
          accion={{ texto: "Leer otra cotización", alPulsar: () => volver(false) }}
        />
      )}
    </>
  );
}

// Lo que se dice en la región viva cuando llega una lectura.
function anuncioDe(l: LecturaDeCotizacion): string {
  if (l.estado === "completa") return `La lectura terminó: ${deLineas(l.propuestas.length)} para revisar. Sílice no anota nada sola: elija el insumo de cada línea.`;
  if (l.estado === "incompleta") return `La lectura quedó incompleta: ${l.mensaje}`;
  if (l.estado === "en_curso") return "La lectura sigue en curso.";
  return "";
}

// El estado de la lectura (§3.3) con su mensaje: el color no va solo (Carbon pone el ícono y el título lo dice).
function EstadoDeLaLectura({ lectura }: { lectura: LecturaDeCotizacion }) {
  const n = lectura.propuestas.length;
  switch (lectura.estado) {
    case "completa":
      return <InlineNotification kind="success" lowContrast hideCloseButton title={`Lectura terminada: ${deLineas(n)} para revisar.`} />;
    case "incompleta":
      return <InlineNotification kind="warning" lowContrast hideCloseButton title="Lectura incompleta" subtitle={lectura.mensaje} />;
    case "fallida":
      return <InlineNotification kind="error" role="alert" lowContrast hideCloseButton title="La lectura falló" subtitle={lectura.mensaje} />;
    case "en_curso":
      return <InlineNotification kind="info" lowContrast hideCloseButton title="La lectura sigue en curso" subtitle={lectura.mensaje} />;
  }
}
