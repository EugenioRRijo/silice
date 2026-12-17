import { CheckmarkOutline, Document, InformationFilled, MachineLearning } from "@carbon/icons-react";
import { Button } from "@carbon/react";
import { useEffect, useId, useRef, useState } from "react";
import { ErrorDeApi } from "../api/cliente";
import { decidirAviso, disponibilidadDeSentido, revisarSentido, vistaPreviaDeSentido } from "../api/sentido";
import type { AvisoDeSentido, DecisionDeAviso, RevisionDeSentido, SentidoDisponible, VistaPreviaDeSentido } from "../api/sentido";
import { AvisoError } from "../comun/AvisoError";
import { BotonOcupado } from "../comun/BotonOcupado";
import { FranjaDelPaso } from "../comun/FranjaDelPaso";
import { QueEsEsto } from "../comun/QueEsEsto";
import { formatoEsVe } from "../indicadores/formatoEsVe";
import { parsearCelda } from "./celdas";
import type { CeldaRef } from "./hojaVisor";
import {
  celdaDelAviso,
  cotaEnCentesimas,
  deAvisos,
  decisionDeEnviar,
  destinoEnPalabras,
  descartadosEnPalabras,
  filaEnPalabras,
  finDeLaRevision,
  motivoParaLaPersona,
  resumenDeDecisiones,
} from "./logicaSentido";

interface Props {
  // El libro abierto en el visor: la revisión lo envía tal cual, sin pedir otro.
  archivo: File;
  // El mismo `irACelda` que recibe la lista de hallazgos: lleva la hoja a la celda.
  irACelda: (celda: CeldaRef) => void;
  // La API contestó 401: la sesión venció.
  alExpirar?: () => void;
}

type Disponibilidad =
  | { estado: "cargando" }
  | { estado: "listo"; datos: SentidoDisponible }
  | { estado: "error"; error: unknown };

// Lo que ya se decidió de un aviso: la decisión que guardó la API, o que ya estaba decidido (409) sin saber en qué sentido.
type Decision = { tipo: "decidido"; estado: DecisionDeAviso } | { tipo: "ya_estaba"; detalle: string };

// La persona no ve «IA» (D1 de la revisión de diseño): es una lectura automática, informativa.
const TITULO = "Revisión de sentido (informativa)";

function decisionInicial(aviso: AvisoDeSentido): Decision | undefined {
  return aviso.estado === "pendiente" ? undefined : { tipo: "decidido", estado: aviso.estado };
}

// «Revisión de sentido» (capacidad B, T8; ficha en docs/planes/2026-12-14-ficha-revisar-sentido.md): una segunda lectura del libro
// abierto que avisa de lo que «no tiene sentido» (S1 a S4) y deja decidir cada aviso. Va en el panel lateral del visor, debajo de
// «Hallazgos», y es informativa: no cambia el conteo de hallazgos, ni las causas, ni el resumen por hoja, ni pinta halos. Sin
// disponibilidad (hoy no hay revisora conectada) el apartado es el título y una línea con el motivo, sin botón.
export function ListaSentido({ archivo, irACelda, alExpirar }: Props) {
  const idTitulo = useId();
  const [disponible, setDisponible] = useState<Disponibilidad>({ estado: "cargando" });

  useEffect(() => {
    let vigente = true;
    disponibilidadDeSentido().then(
      (datos) => {
        if (vigente) setDisponible({ estado: "listo", datos });
      },
      (error: unknown) => {
        if (!vigente) return;
        if (error instanceof ErrorDeApi && error.estado === 401) alExpirar?.();
        setDisponible({ estado: "error", error });
      },
    );
    return () => {
      vigente = false;
    };
  }, [alExpirar]);

  // Quien no puede usar «Libro de la empresa» no ve el apartado.
  if (disponible.estado === "error" && disponible.error instanceof ErrorDeApi && disponible.error.estado === 403) return null;

  const hayRevisora = disponible.estado === "listo" && disponible.datos.disponible;
  return (
    <section className="lista-sentido" aria-labelledby={idTitulo}>
      <div className="lista-sentido__cabecera">
        <h2 id={idTitulo} className="cds--type-heading-compact-01">
          {TITULO}
        </h2>
        {hayRevisora && (
          <QueEsEsto titulo="Revisión de sentido">
            <p>Sílice relee las partidas del libro y avisa de lo que no tiene sentido: un componente que falta, un rendimiento fuera de rango, una unidad incorrecta o una partida repetida.</p>
            <p>Es informativa: no cambia la auditoría, ni el conteo de hallazgos, ni marca nada en la hoja. Usted decide cuáles avisos son errores.</p>
            <p>Puede equivocarse. Cada aviso muestra aparte lo que dice la lectura automática y lo que dice su libro, para que compruebe la celda.</p>
            <p>Cada decisión es definitiva en esta revisión.</p>
          </QueEsEsto>
        )}
      </div>
      {disponible.estado === "cargando" && <p className="lista-sentido__texto cds--type-body-compact-01">Consultando si hay revisión de sentido…</p>}
      {disponible.estado === "error" && (
        <AvisoError error={disponible.error} titulo="No se pudo saber si hay revisión de sentido" className="lista-sentido__aviso-error" />
      )}
      {disponible.estado === "listo" && !disponible.datos.disponible && (
        <p className="lista-sentido__texto cds--type-body-compact-01">{motivoParaLaPersona(disponible.datos.motivo)}</p>
      )}
      {disponible.estado === "listo" && disponible.datos.disponible && (
        <Revisora datos={disponible.datos} archivo={archivo} irACelda={irACelda} alExpirar={alExpirar} />
      )}
    </section>
  );
}

interface PropsDeRevisora {
  datos: SentidoDisponible;
  archivo: File;
  irACelda: (celda: CeldaRef) => void;
  alExpirar?: () => void;
}

function Revisora({ datos, archivo, irACelda, alExpirar }: PropsDeRevisora) {
  const [revisando, setRevisando] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [revision, setRevision] = useState<RevisionDeSentido | null>(null);
  const [decisiones, setDecisiones] = useState<Record<string, Decision>>({});
  const [elegido, setElegido] = useState<string | null>(null);
  // Lo que se dice en la región viva: cada estado y cada aviso decidido, una vez.
  const [anuncio, setAnuncio] = useState("");
  // Con «Lo que se enviaría» abierto, su «Revisar el sentido» es el único principal a la vista (E2).
  const [previaAbierta, setPreviaAbierta] = useState(false);
  const resultado = useRef<HTMLDivElement>(null);
  // Una revisión en vuelo no se repite: el botón de la franja no sabe de `revisando`, y un doble clic enviaría el libro dos veces.
  const enCurso = useRef(false);

  // Al llegar la revisión el foco va a su resultado (la frase de respuesta), no se queda en un botón que ya no está.
  useEffect(() => {
    if (revision !== null) resultado.current?.focus();
  }, [revision]);

  async function revisar() {
    if (enCurso.current) return;
    enCurso.current = true;
    setError(null);
    setRevisando(true);
    setAnuncio("Revisando el libro…");
    try {
      const nueva = await revisarSentido(archivo);
      setRevision(nueva);
      setDecisiones({});
      setElegido(null);
      setAnuncio(`La revisión terminó: ${deAvisos(nueva.avisos.length)} para decidir.`);
    } catch (e) {
      if (e instanceof ErrorDeApi && e.estado === 401) alExpirar?.();
      setAnuncio("");
      setError(e);
    } finally {
      enCurso.current = false;
      setRevisando(false);
    }
  }

  function alDecidir(avisoId: string, decision: Decision, texto: string) {
    setDecisiones((previas) => ({ ...previas, [avisoId]: decision }));
    setAnuncio(texto);
  }

  const lista = revision?.avisos ?? [];
  const fin = revision === null ? null : finDeLaRevision(revision.motivo_fin);
  const descartados = revision === null ? null : descartadosEnPalabras(revision.rechazados, revision.repetidos, revision.descartados);
  const decisionDe = (aviso: AvisoDeSentido): Decision | undefined => decisiones[aviso.id] ?? decisionInicial(aviso);
  const pendientes = lista.filter((a) => decisionDe(a) === undefined).length;
  const marcados = lista.filter((a) => {
    const d = decisionDe(a);
    return d?.tipo === "decidido" && d.estado === "aceptada";
  });
  const primeraCelda = marcados.map(celdaDelAviso).find((c): c is CeldaRef => c !== null) ?? null;

  return (
    <>
      <div role="status" aria-live="polite" aria-atomic="true" aria-label="Avisos de la revisión" className="cds--visually-hidden">
        {anuncio}
      </div>
      {revision === null && (
        <>
          <p className="lista-sentido__texto cds--type-body-compact-01">
            Una segunda lectura de las partidas: avisa de lo que no tiene sentido. Es informativa: no cambia la auditoría ni el conteo de hallazgos.
          </p>
          {datos.envia_fuera_del_equipo !== null && (
            <p className="lista-sentido__texto cds--type-body-compact-01">
              {datos.envia_fuera_del_equipo
                ? "El texto de las partidas se envía a otro servicio, fuera del equipo."
                : "Corre en este equipo: el libro no sale de él."}
            </p>
          )}
          {!previaAbierta && (
            <div className="lista-sentido__botones">
              <BotonOcupado kind="primary" size="md" ocupado={revisando} onClick={() => void revisar()}>
                {revisando ? "Revisando…" : "Revisar el sentido"}
              </BotonOcupado>
            </div>
          )}
          <LoQueSeEnviaria
            archivo={archivo}
            fueraDelEquipo={datos.envia_fuera_del_equipo === true}
            revisando={revisando}
            alRevisar={() => void revisar()}
            alAbrirOCerrar={setPreviaAbierta}
            alExpirar={alExpirar}
          />
          <AvisoError error={error} titulo="No se pudo revisar el sentido" className="lista-sentido__aviso-error" />
        </>
      )}
      {revision !== null && (
        <>
          <div ref={resultado} tabIndex={-1} role="group" aria-label="Resultado de la revisión" className="lista-sentido__resultado">
            <p className="cds--type-body-compact-01">
              {lista.length === 0
                ? "La revisión no encontró nada que avisar. La auditoría sigue igual."
                : `La revisión leyó el libro y dejó ${deAvisos(lista.length)}. Ninguno cambia la auditoría; usted decide cuáles son errores.`}
            </p>
            {lista.length > 0 && (
              <>
                <p className="cds--type-body-compact-01">{resumenDeDecisiones(pendientes, marcados.length)}</p>
                <p className="cds--type-helper-text-01">Esta lista se pierde al abrir otro libro o al recargar la página.</p>
              </>
            )}
            {revisando && <p className="cds--type-body-compact-01">Revisando…</p>}
            {fin !== null && <p className="cds--type-body-compact-01">{fin}</p>}
            {descartados !== null && <p className="cds--type-body-compact-01">{descartados}</p>}
          </div>
          {lista.length === 0 && (
            <div className="lista-sentido__botones">
              <BotonOcupado kind="secondary" size="sm" ocupado={revisando} onClick={() => void revisar()}>
                Revisar otra vez
              </BotonOcupado>
            </div>
          )}
          <AvisoError error={error} titulo="No se pudo revisar el sentido" className="lista-sentido__aviso-error" />
          {lista.length > 0 && (
            <ul className="lista-sentido__avisos" aria-label="Avisos de la revisión de sentido">
              {lista.map((aviso) => (
                <AvisoItem
                  key={aviso.id}
                  aviso={aviso}
                  sesion={revision.sesion}
                  decision={decisionDe(aviso)}
                  elegido={elegido === aviso.id}
                  alElegir={(celda) => {
                    setElegido(aviso.id);
                    irACelda(celda);
                  }}
                  alDecidir={alDecidir}
                  alExpirar={alExpirar}
                />
              ))}
            </ul>
          )}
          {lista.length > 0 && pendientes === 0 && (
            <FranjaDelPaso
              tipo="siguiente"
              texto={
                marcados.length > 0
                  ? "corregir en su libro las celdas que marcó como error."
                  : "no marcó ningún error: la auditoría sigue igual."
              }
              accion={
                marcados.length === 0
                  ? { texto: "Revisar otra vez", alPulsar: () => void revisar() }
                  : primeraCelda !== null
                    ? { texto: "Ver la primera celda marcada", alPulsar: () => irACelda(primeraCelda) }
                    : undefined
              }
            />
          )}
        </>
      )}
    </>
  );
}

interface PropsDePrevia {
  archivo: File;
  // Si el texto saldría del equipo (lo dice la disponibilidad): cambia el destino y la decisión (E2, E9).
  fueraDelEquipo: boolean;
  revisando: boolean;
  alRevisar: () => void;
  alAbrirOCerrar: (abierta: boolean) => void;
  alExpirar?: () => void;
}

// RF-240 (S3 de la ficha, en T10): antes de enviar nada, la persona puede ver el texto EXACTO que saldría, a dónde iría y cuánto
// puede costar. Pide la vista previa a la API (que no envía nada) y la muestra como texto, tal cual, en una caja que desplaza.
// Abierta, dice qué decidir y ofrece ahí mismo «Revisar el sentido» (el único principal a la vista) junto a «Ocultar» (E2).
function LoQueSeEnviaria({ archivo, fueraDelEquipo, revisando, alRevisar, alAbrirOCerrar, alExpirar }: PropsDePrevia) {
  const [pidiendo, setPidiendo] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [previa, setPrevia] = useState<VistaPreviaDeSentido | null>(null);
  const region = useRef<HTMLDivElement>(null);
  const boton = useRef<HTMLButtonElement>(null);
  const id = useId();
  const [idTitulo, idDestino, idCosto, idRotulo] = [`${id}-titulo`, `${id}-destino`, `${id}-costo`, `${id}-rotulo`];

  // Al mostrarla, el foco va a la vista previa; al ocultarla, vuelve al botón que la abrió (que entonces ya está en pantalla).
  const volverAlBoton = useRef(false);
  useEffect(() => {
    if (previa !== null) region.current?.focus();
    else if (volverAlBoton.current) {
      volverAlBoton.current = false;
      boton.current?.focus();
    }
  }, [previa]);

  function mostrar(nueva: VistaPreviaDeSentido | null) {
    setPrevia(nueva);
    alAbrirOCerrar(nueva !== null);
  }

  async function ver() {
    setError(null);
    setPidiendo(true);
    try {
      mostrar(await vistaPreviaDeSentido(archivo));
    } catch (e) {
      if (e instanceof ErrorDeApi && e.estado === 401) alExpirar?.();
      mostrar(null);
      setError(e);
    } finally {
      setPidiendo(false);
    }
  }

  function ocultar() {
    volverAlBoton.current = true;
    mostrar(null);
  }

  return (
    <>
      {previa === null && (
        <div className="lista-sentido__botones">
          <BotonOcupado ref={boton} kind="secondary" size="sm" ocupado={pidiendo} onClick={() => void ver()}>
            {pidiendo ? "Preparando…" : "Ver qué se enviaría"}
          </BotonOcupado>
        </div>
      )}
      <AvisoError error={error} titulo="No se pudo armar lo que se enviaría" className="lista-sentido__aviso-error" />
      {previa !== null && (
        <div
          ref={region}
          tabIndex={-1}
          role="region"
          aria-labelledby={idTitulo}
          aria-describedby={`${idDestino} ${idCosto}`}
          className="lista-sentido__previa"
        >
          <h3 id={idTitulo} className="lista-sentido__previa-titulo cds--type-heading-compact-01">
            Lo que se enviaría
          </h3>
          <p id={idDestino} className="cds--type-body-compact-01">
            {destinoEnPalabras(previa.destino, previa.partidas, fueraDelEquipo)}
          </p>
          <CostoDeLaPrevia id={idCosto} costo={previa.costo_estimado} tope={previa.tope_revision} />
          <p className="cds--type-body-compact-01">{decisionDeEnviar(fueraDelEquipo)}</p>
          <p id={idRotulo} className="lista-sentido__previa-rotulo cds--type-label-01">
            Texto exacto que se enviaría
          </p>
          <pre role="region" aria-labelledby={idRotulo} tabIndex={0} className="lista-sentido__previa-texto">
            {previa.texto}
          </pre>
          <div className="lista-sentido__botones">
            <BotonOcupado kind="primary" size="sm" ocupado={revisando} onClick={alRevisar}>
              {revisando ? "Revisando…" : "Revisar el sentido"}
            </BotonOcupado>
            <Button kind="ghost" size="sm" aria-label="Ocultar lo que se enviaría" onClick={ocultar}>
              Ocultar
            </Button>
          </div>
        </div>
      )}
    </>
  );
}

// E1: una sola cifra principal (la de la primera lectura, en centésimas hacia arriba, con el exacto en el `title`) y el tope total
// de la revisión en dinero. Sin costo, una frase.
function CostoDeLaPrevia({ id, costo, tope }: { id: string; costo: string; tope: string }) {
  if (!/[1-9]/.test(costo)) {
    return (
      <p id={id} className="cds--type-body-compact-01">
        No tiene costo.
      </p>
    );
  }
  return (
    <>
      <p id={id} className="cds--type-body-compact-01" title={`Valor exacto: ${formatoEsVe(costo)} USD`}>
        {`Costo de la primera lectura: hasta ${formatoEsVe(cotaEnCentesimas(costo))} USD.`}
      </p>
      <p className="cds--type-body-compact-01">
        {`Si hace falta corregir, el total de la revisión no pasará de ${formatoEsVe(cotaEnCentesimas(tope))} USD.`}
      </p>
    </>
  );
}

interface PropsDeAviso {
  aviso: AvisoDeSentido;
  sesion: number;
  decision: Decision | undefined;
  elegido: boolean;
  alElegir: (celda: CeldaRef) => void;
  alDecidir: (avisoId: string, decision: Decision, anuncio: string) => void;
  alExpirar?: () => void;
}

// Un aviso: su título (que lleva a su celda), lo que dice la lectura automática y lo que dice el libro EN CAJAS SEPARADAS (H9: un libro con texto
// inyectado no puede hacerse pasar por Sílice ni por la lectura automática), y la decisión. Todo se pinta como texto, nunca como HTML.
function AvisoItem({ aviso, sesion, decision, elegido, alElegir, alDecidir, alExpirar }: PropsDeAviso) {
  const id = useId();
  const idTitulo = `${id}-titulo`;
  const idIa = `${id}-ia`;
  const idLibro = `${id}-libro`;
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const estado = useRef<HTMLParagraphElement>(null);
  const enfocarEstado = useRef(false);
  const destino = celdaDelAviso(aviso);
  const titulo = `${aviso.codigo}, ${aviso.tipo_texto}, fila ${aviso.fila}`;

  // Al decidir, los botones desaparecen: el foco pasa a la línea que dice qué quedó decidido.
  useEffect(() => {
    if (decision !== undefined && enfocarEstado.current) {
      enfocarEstado.current = false;
      estado.current?.focus();
    }
  }, [decision]);

  async function decidir(quiere: DecisionDeAviso) {
    setError(null);
    setEnviando(true);
    try {
      const dicha = await decidirAviso(sesion, aviso.id, quiere);
      enfocarEstado.current = true;
      alDecidir(
        aviso.id,
        { tipo: "decidido", estado: dicha.estado },
        `${titulo}: ${dicha.estado === "aceptada" ? "marcado como error" : "marcado como no es un error"}.`,
      );
    } catch (e) {
      if (e instanceof ErrorDeApi && e.estado === 401) alExpirar?.();
      if (e instanceof ErrorDeApi && e.estado === 409) {
        enfocarEstado.current = true;
        alDecidir(aviso.id, { tipo: "ya_estaba", detalle: e.detalle }, `${titulo}: ya estaba decidido.`);
      } else {
        setError(e);
      }
    } finally {
      setEnviando(false);
    }
  }

  return (
    <li className="lista-sentido__aviso" aria-labelledby={idTitulo}>
      <h3 className="lista-sentido__encabezado cds--type-heading-compact-01">
        {destino === null ? (
          <span id={idTitulo}>{titulo}</span>
        ) : (
          <button
            id={idTitulo}
            type="button"
            className="lista-sentido__titulo"
            aria-current={elegido ? "true" : undefined}
            onClick={() => alElegir(destino)}
          >
            {titulo}
          </button>
        )}
      </h3>
      <p className="lista-sentido__fila cds--type-helper-text-01">{filaEnPalabras(aviso)}</p>

      <div role="group" aria-labelledby={idIa} className="lista-sentido__caja lista-sentido__caja--ia">
        <p id={idIa} className="lista-sentido__rotulo cds--type-label-01">
          <MachineLearning size={16} aria-hidden="true" />
          <strong>Lo que dice la lectura automática</strong> <span>(puede equivocarse)</span>
        </p>
        <p className="lista-sentido__texto-ia cds--type-body-compact-01">{aviso.evidencia}</p>
      </div>

      <div role="group" aria-labelledby={idLibro} className="lista-sentido__caja lista-sentido__caja--libro">
        <p id={idLibro} className="lista-sentido__rotulo cds--type-label-01">
          <Document size={16} aria-hidden="true" />
          <strong>Lo que dice el libro</strong> <span>(tal cual, de cada celda)</span>
        </p>
        {aviso.celdas.length === 0 ? (
          <p className="cds--type-body-compact-01">Este aviso no cita ninguna celda.</p>
        ) : (
          <ul className="lista-sentido__celdas">
            {aviso.celdas.map((celda, i) => {
              const aqui = parsearCelda(celda.ref);
              return (
                <li key={`${celda.ref}-${i}`} className="lista-sentido__celda">
                  {aqui === null ? (
                    <code className="lista-sentido__ref">{celda.ref}</code>
                  ) : (
                    <button
                      type="button"
                      className="lista-sentido__ref lista-sentido__ref--boton"
                      aria-label={`Ir a la celda ${celda.ref}`}
                      onClick={() => alElegir(aqui)}
                    >
                      {celda.ref}
                    </button>
                  )}
                  <bdi className="lista-sentido__celda-texto">{celda.contenido}</bdi>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {decision === undefined ? (
        <>
          <div className="lista-sentido__botones" role="group" aria-label={`Decidir ${titulo}`}>
            <BotonOcupado kind="secondary" size="sm" ocupado={enviando} aria-label={`Es un error: ${titulo}`} onClick={() => void decidir("aceptada")}>
              Es un error
            </BotonOcupado>
            <BotonOcupado kind="ghost" size="sm" ocupado={enviando} aria-label={`No lo es: ${titulo}`} onClick={() => void decidir("rechazada")}>
              No lo es
            </BotonOcupado>
          </div>
          <AvisoError error={error} titulo="No se pudo guardar su decisión" />
        </>
      ) : (
        <p ref={estado} tabIndex={-1} className="lista-sentido__estado cds--type-body-compact-01">
          {decision.tipo === "decidido" ? (
            <>
              <CheckmarkOutline size={16} aria-hidden="true" />
              <span>{decision.estado === "aceptada" ? "Marcado como error" : "Marcado como no es un error"}</span>
            </>
          ) : (
            <>
              <InformationFilled size={16} aria-hidden="true" />
              <span>Ya estaba decidido</span>
              <span className="lista-sentido__detalle cds--type-helper-text-01">{decision.detalle}</span>
            </>
          )}
        </p>
      )}
    </li>
  );
}
