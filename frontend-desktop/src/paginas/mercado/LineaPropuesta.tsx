import { WarningAltFilled } from "@carbon/icons-react";
import { Button } from "@carbon/react";
import { useEffect, useId, useRef, useState } from "react";
import type { RefObject } from "react";
import { ErrorDeApi } from "../../api/cliente";
import { aceptarPropuesta, rechazarPropuesta } from "../../api/cotizaciones";
import type { CuerpoDeAceptacion, EstadoDePropuesta, LecturaDeCotizacion, PropuestaLeida } from "../../api/cotizaciones";
import { AvisoError } from "../../comun/AvisoError";
import { BotonOcupado } from "../../comun/BotonOcupado";
import { CampoTexto } from "../../comun/CampoTexto";
import { InlineNotification } from "../../comun/carbonEs";
import { fechaEsVe, formatoEsVe } from "../../indicadores/formatoEsVe";
import { textoParaEscribir } from "../../indicadores/cifraEscrita";
import { useAplicacion } from "../../shell/contexto";
import { CampoDeInsumoDeLaLinea, useInsumoDeLaLinea } from "./CampoDeInsumoDeLaLinea";
import type { BuscarInsumos } from "./CampoDeInsumoDeLaLinea";
import { FormularioDeObservacion } from "./FormularioDeObservacion";
import type { ValoresDeObservacion } from "./FormularioDeObservacion";
import { describirError, hoyIso } from "./logica";
import { explicacionDeUnidades, resaltarPrecio } from "./logicaCotizacion";

// El insumo de la carpeta al que quedó anotada una línea: lo que hace falta para llevar a su estudio.
export interface InsumoAnotado {
  codigo: string;
  descripcion: string;
}

// Lo que quedó de una línea cuando la persona (o alguien antes) la decidió. Se queda en pantalla con su paso siguiente.
export type Decision =
  | { tipo: "aceptada" | "editada"; observacionId: number; aviso: string | null; insumo: InsumoAnotado }
  | { tipo: "rechazada" }
  | { tipo: "ya_decidida"; estado: EstadoDePropuesta };

interface Props {
  n: number;
  propuesta: PropuestaLeida;
  sesionId: number;
  buscar: BuscarInsumos;
  decision: Decision | undefined;
  // `anuncio` es lo que se dice en la región viva de la pantalla.
  alDecidir: (propuestaId: string, decision: Decision, anuncio: string) => void;
  alVerEstudio: (insumo: InsumoAnotado) => void;
  // Vuelve a pedir la lectura a la API (para saber en qué quedó una línea tras un 409); `null` si no se pudo.
  alRecargar: () => Promise<LecturaDeCotizacion | null>;
}

const FALTA_LA_FECHA = "Escriba la fecha de la cotización.";

const DIAS = (n: number) => (n === 1 ? "1 día" : `${formatoEsVe(String(n))} días`);

// Lo leído de la línea, solo lo que la cotización trae (lo que viene vacío no se pinta).
function Datos({ p }: { p: PropuestaLeida }) {
  const filas: [string, string][] = [["Precio", `${formatoEsVe(p.precio)} ${p.moneda}`]];
  if (p.fecha !== null) filas.push(["Fecha", fechaEsVe(p.fecha)]);
  if (p.validez_dias !== null) filas.push(["Validez", DIAS(p.validez_dias)]);
  if (p.proveedor !== null) filas.push(["Proveedor", p.proveedor]);
  if (p.iva_incluido !== null) filas.push(["IVA", p.iva_incluido ? "IVA incluido" : "IVA no incluido"]);
  if (p.flete_aparte !== null) filas.push(["Flete", p.flete_aparte ? "Flete aparte" : "Flete incluido"]);
  if (p.tasa_declarada !== null) filas.push(["Tasa declarada", `${formatoEsVe(p.tasa_declarada)} Bs por USD`]);
  if (p.condiciones !== null) filas.push(["Condiciones", p.condiciones]);
  return (
    <dl className="silice-leer__datos cds--type-body-compact-01">
      {filas.map(([termino, valor]) => (
        <div key={termino} className="silice-leer__dato">
          <dt>{termino}</dt>
          <dd>{valor}</dd>
        </div>
      ))}
    </dl>
  );
}

// El fragmento citado, con el precio resaltado: para comprobarlo contra el papel (el color no va solo: la marca va en negrita).
export function Cita({ fragmento, precio }: { fragmento: string; precio?: string }) {
  const tramos = precio === undefined ? [{ texto: fragmento, resaltado: false }] : resaltarPrecio(fragmento, precio);
  return (
    <blockquote className="silice-leer__cita cds--type-body-compact-01">
      <p>
        {tramos.map((t, i) => (t.resaltado ? <mark key={i}>{t.texto}</mark> : <span key={i}>{t.texto}</span>))}
      </p>
    </blockquote>
  );
}

// Una línea propuesta por la lectura: lo que dice la cotización, el insumo que la persona elige a mano y las tres salidas.
// Aceptar anota el precio, la moneda y la fecha leídos; «Editar» abre el mismo formulario de teclear, ya lleno; rechazar no
// anota nada. Cada línea se decide sola: no hay «Aceptar todas» (necesita su insumo). Nada entra a ciegas (revisión del
// 2026-12-13): con otra unidad que la del insumo, «Aceptar» pide confirmar en la línea; sin fecha en la cotización, la fecha
// se escribe (nunca se supone «hoy»). Mientras envía, los botones siguen a la vista con aria-disabled (no pierden el foco).
export function LineaPropuesta({ n, propuesta, sesionId, buscar, decision, alDecidir, alVerEstudio, alRecargar }: Props) {
  const { alExpirar } = useAplicacion();
  const id = `leer-linea-${n}`;
  const idTitulo = useId();
  const idEdicion = `${id}-editar`;
  const campo = useInsumoDeLaLinea(`${id}-insumo`);
  const idFecha = `${id}-fecha`;
  const idUnidades = `${id}-unidades`;
  const [editando, setEditando] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<unknown>(null);
  // La fecha que escribe la persona cuando la cotización no la trae. Empieza vacía: no hay valor por omisión.
  const [fechaEscrita, setFechaEscrita] = useState("");
  const [errorDeFecha, setErrorDeFecha] = useState<string | null>(null);
  // El código del insumo al que se le pidió confirmar la unidad; la confirmación vale solo para ese insumo.
  const [confirmaA, setConfirmaA] = useState<string | null>(null);
  const titulo = useRef<HTMLHeadingElement>(null);
  const botonDelEstudio = useRef<HTMLButtonElement>(null);
  const botonAceptar = useRef<HTMLButtonElement>(null);
  const botonConfirmar = useRef<HTMLButtonElement>(null);
  const botonEditar = useRef<HTMLButtonElement>(null);
  const enfocarAlDecidir = useRef(false);

  // La línea ya decidida antes (la lectura se volvió a pedir y trae su estado) cuenta como «ya se decidió».
  const vista: Decision | undefined = decision ?? (propuesta.estado === "pendiente" ? undefined : { tipo: "ya_decidida", estado: propuesta.estado });

  // Tras decidir, el foco va al paso siguiente (o al título si no lo hay): quien usa el teclado no queda en un botón que ya no está.
  useEffect(() => {
    if (!enfocarAlDecidir.current || decision === undefined) return;
    enfocarAlDecidir.current = false;
    (botonDelEstudio.current ?? titulo.current)?.focus();
  }, [decision]);

  function decidida(nueva: Decision, anuncio: string) {
    enfocarAlDecidir.current = true;
    setEditando(false);
    alDecidir(propuesta.id, nueva, anuncio);
  }

  // Un 409 es «ya se decidió» solo si la lectura vuelta a pedir lo confirma; el otro 409 de la ruta (carpeta sin moneda)
  // se dice con su mensaje y la línea sigue pendiente.
  async function alConflicto(conflicto: ErrorDeApi): Promise<string | null> {
    const nueva = await alRecargar();
    const actual = nueva?.propuestas.find((p) => p.id === propuesta.id);
    if (actual !== undefined && actual.estado !== "pendiente") {
      decidida({ tipo: "ya_decidida", estado: actual.estado }, `Línea ${n}: ya se decidió, quedó ${actual.estado}.`);
      return null;
    }
    throw conflicto;
  }

  async function decidir(valores: Pick<CuerpoDeAceptacion, "precio" | "moneda" | "fecha" | "nota">): Promise<string | null> {
    const insumo = campo.falta();
    if (insumo === null) return null;
    try {
      const r = await aceptarPropuesta(sesionId, propuesta.id, { codigo: insumo.codigo, ...valores });
      const anotado = { codigo: insumo.codigo, descripcion: insumo.descripcion };
      decidida(
        { tipo: r.estado, observacionId: r.observacion_id, aviso: r.aviso_de_tasa, insumo: anotado },
        `Línea ${n} ${r.estado}: observación n.º ${r.observacion_id} anotada.`,
      );
      return null;
    } catch (e) {
      if (e instanceof ErrorDeApi && e.estado === 409) return alConflicto(e);
      throw e;
    }
  }

  // Aceptar con lo leído. Antes de enviar pide, en este orden y con el foco en lo que falte: el insumo, la fecha (si la
  // cotización no la trae) y la confirmación de la unidad (si el insumo se mide en otra). `confirmado` salta solo esta última.
  async function aceptar(confirmado = false) {
    setError(null);
    const insumo = campo.falta();
    if (insumo === null) return;
    const fecha = propuesta.fecha ?? fechaEscrita;
    if (fecha.trim() === "") {
      setErrorDeFecha(FALTA_LA_FECHA);
      document.getElementById(idFecha)?.focus();
      return;
    }
    if (unidades.advierte && !confirmado) {
      setConfirmaA(insumo.codigo);
      return;
    }
    setEnviando(true);
    try {
      await decidir({ precio: textoParaEscribir(propuesta.precio), moneda: propuesta.moneda, fecha, nota: null });
    } catch (e) {
      if (e instanceof ErrorDeApi && e.estado === 401) alExpirar();
      setError(e);
      // El botón de confirmar ya no está: el foco vuelve a «Aceptar» y el aviso de error lo anuncia.
      setConfirmaA(null);
      botonAceptar.current?.focus();
    } finally {
      setEnviando(false);
    }
  }

  function cancelarConfirmacion() {
    setConfirmaA(null);
    botonAceptar.current?.focus();
  }

  async function rechazar() {
    setError(null);
    setEnviando(true);
    try {
      try {
        await rechazarPropuesta(sesionId, propuesta.id);
        decidida({ tipo: "rechazada" }, `Línea ${n} rechazada: no se anotó nada.`);
      } catch (e) {
        if (e instanceof ErrorDeApi && e.estado === 409) await alConflicto(e);
        else throw e;
      }
    } catch (e) {
      if (e instanceof ErrorDeApi && e.estado === 401) alExpirar();
      setError(e);
    } finally {
      setEnviando(false);
    }
  }

  function aceptarEditada({ precio, moneda, fecha, nota }: ValoresDeObservacion) {
    return decidir({ precio, moneda, fecha, nota: nota.trim() === "" ? null : nota });
  }

  function cerrarEdicion() {
    setEditando(false);
    botonEditar.current?.focus();
  }

  const unidades = explicacionDeUnidades(propuesta.unidad, campo.insumo);
  const pideConfirmar = unidades.advierte && confirmaA !== null && confirmaA === campo.insumo?.codigo;
  useEffect(() => {
    if (pideConfirmar) botonConfirmar.current?.focus();
  }, [pideConfirmar]);

  return (
    <li className="silice-leer__linea" aria-labelledby={idTitulo}>
      <h4 id={idTitulo} ref={titulo} tabIndex={-1} className="cds--type-heading-compact-01">
        Línea {n}: {propuesta.insumo}
      </h4>
      <Datos p={propuesta} />
      <Cita fragmento={propuesta.cita.fragmento} precio={propuesta.precio} />
      {propuesta.aviso_de_tasa !== null && vista === undefined && (
        <InlineNotification kind="warning" lowContrast hideCloseButton title="Tasa declarada" subtitle={propuesta.aviso_de_tasa} />
      )}

      {vista === undefined && (
        <>
          <CampoDeInsumoDeLaLinea
            campo={campo}
            etiqueta={`Su insumo para la línea ${n}`}
            ayuda={`La cotización dice «${propuesta.insumo}». Escriba parte del nombre o el código y elíjalo de la lista.`}
            buscar={buscar}
          />
          {/* Solo es región viva cuando advierte: el texto cambia al elegir el insumo y la advertencia debe oírse una vez. */}
          <p id={idUnidades} role={unidades.advierte ? "status" : undefined} className="silice-leer__unidades cds--type-body-compact-01">
            {unidades.advierte && (
              <>
                <WarningAltFilled size={16} aria-hidden="true" className="silice-leer__icono-aviso" /> <strong>Advertencia:</strong>{" "}
              </>
            )}
            {unidades.texto}
          </p>
          {propuesta.fecha === null && !editando && (
            // Sin fecha en la cotización no se supone «hoy»: se escribe. Con «Editar» abierto la fecha vive en su formulario.
            <CampoTexto
              id={idFecha}
              labelText="Fecha de la cotización (obligatoria)"
              helperText="La cotización no trae fecha. Escriba el día en que la recibió; no puede ser posterior a hoy."
              size="md"
              type="date"
              max={hoyIso()}
              aria-required="true"
              value={fechaEscrita}
              invalid={errorDeFecha !== null}
              invalidText={errorDeFecha ?? ""}
              {...describirError(idFecha, errorDeFecha !== null)}
              onChange={(e) => {
                setFechaEscrita(e.target.value);
                setErrorDeFecha(null);
              }}
            />
          )}
          <div role="group" aria-label={`Decidir la línea ${n}`} className="silice-mercado__botones">
            <BotonOcupado
              ref={botonAceptar}
              kind="secondary"
              size="md"
              aria-label={`Aceptar la línea ${n}`}
              ocupado={enviando}
              onClick={() => void aceptar()}
            >
              Aceptar
            </BotonOcupado>
            <BotonOcupado
              ref={botonEditar}
              kind="ghost"
              size="md"
              aria-label={`Editar la línea ${n}`}
              aria-expanded={editando}
              aria-controls={editando ? idEdicion : undefined}
              ocupado={enviando}
              onClick={() => {
                setConfirmaA(null);
                setEditando((abierto) => !abierto);
              }}
            >
              Editar
            </BotonOcupado>
            <BotonOcupado kind="ghost" size="md" aria-label={`Rechazar la línea ${n}`} ocupado={enviando} onClick={() => void rechazar()}>
              Rechazar
            </BotonOcupado>
          </div>
          {pideConfirmar && (
            <div role="group" aria-label={`Confirmar la línea ${n}`} className="silice-mercado__botones">
              <BotonOcupado
                ref={botonConfirmar}
                kind="secondary"
                size="md"
                aria-describedby={idUnidades}
                ocupado={enviando}
                onClick={() => void aceptar(true)}
              >
                Entiendo que el precio entra sin convertir
              </BotonOcupado>
              <BotonOcupado kind="ghost" size="md" ocupado={enviando} onClick={cancelarConfirmacion}>
                Cancelar
              </BotonOcupado>
            </div>
          )}
          <p className="silice-leer__omision cds--type-label-01">
            Aceptar anota el precio, la moneda y la fecha tal como se leyeron; «Editar» deja cambiarlos.
          </p>
          {editando && (
            <div id={idEdicion} className="silice-leer__edicion">
              <FormularioDeObservacion
                id={idEdicion}
                lado="compra"
                nombre={{ texto: `Editar la línea ${n}` }}
                conFuente={false}
                inicial={{ precio: textoParaEscribir(propuesta.precio), moneda: propuesta.moneda, fecha: propuesta.fecha ?? fechaEscrita }}
                textoDelBoton="Aceptar con estos cambios"
                textoEnviando="Anotando…"
                alEnviar={aceptarEditada}
                alCancelar={cerrarEdicion}
                enfocarAlMontar
                tituloDelError="No se anotó la línea"
              />
            </div>
          )}
          <AvisoError error={error} titulo="No se decidió la línea" />
        </>
      )}

      {vista !== undefined && (
        <Resultado
          vista={vista}
          botonDelEstudio={botonDelEstudio}
          alVerEstudio={alVerEstudio}
        />
      )}
    </li>
  );
}

// Lo que se ve de una línea decidida: se queda en pantalla, con el paso siguiente si la línea se anotó.
function Resultado({
  vista,
  botonDelEstudio,
  alVerEstudio,
}: {
  vista: Decision;
  botonDelEstudio: RefObject<HTMLButtonElement | null>;
  alVerEstudio: (insumo: InsumoAnotado) => void;
}) {
  if (vista.tipo === "rechazada") return <p className="silice-leer__resultado">Rechazada: no se anotó nada.</p>;
  if (vista.tipo === "ya_decidida") {
    return (
      <InlineNotification
        kind="info"
        lowContrast
        hideCloseButton
        title="Ya se decidió"
        subtitle={`Esta línea quedó ${vista.estado}; no se anotó nada nuevo.`}
      />
    );
  }
  const { insumo } = vista;
  return (
    <>
      <p className="silice-leer__resultado">
        {vista.tipo === "aceptada" ? "Aceptada" : "Editada"}. Observación n.º {vista.observacionId} anotada.
      </p>
      {vista.aviso !== null && <InlineNotification kind="warning" lowContrast hideCloseButton title="Tasa declarada" subtitle={vista.aviso} />}
      <Button ref={botonDelEstudio} kind="tertiary" size="md" onClick={() => alVerEstudio(insumo)}>
        {`Ver el estudio de ${insumo.descripcion}`}
      </Button>
    </>
  );
}
