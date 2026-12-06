import { Button } from "@carbon/react";
import type { ColumnaDensa } from "../../comun/TablaDensa";
import { leerCifra } from "../../indicadores/cifraEscrita";
import { formatoEsVe } from "../../indicadores/formatoEsVe";
import { CampoDeCelda } from "./CampoDeCelda";
import { Cifra } from "./Cifra";
import { TablaPaginada } from "./TablaPaginada";
import { enteroDeDigitos } from "./logica";
import type { DesgloseGuardado, DesperdicioDeApu, GrupoApu } from "./logica";
import { textoDelDesgloseGuardado } from "./logicaApu";
import type { EdicionDeApu, LineaApu, UbicacionDeApu } from "./logicaApu";

// Una tabla del APU por rubro (materiales, equipos, mano de obra) con su subtotal. Sale de `PestanaApu.tsx` en la Tarea 7
// del plan F4 junto con `EditorDeApu`, que la usa en la pestaña y en el panel lateral; aparte porque es una pieza con sus
// propias columnas y el editor ya es largo.

// Dos textos que escriben la misma cifra («0,5» y «0,50», «1234,5» y «1.234,5», « 4» y «4»), con la regla de
// `leerCifra` y sin ceros decimales de más: solo texto, sin aritmética (árbitro del 2026-11-13, M5). Lo que no se lee
// como cifra solo es igual a sí mismo.
function mismaCifra(a: string, b: string): boolean {
  const canonica = (texto: string) => {
    const lectura = leerCifra(texto);
    return "valor" in lectura ? lectura.valor.replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "") : null;
  };
  const [x, y] = [canonica(a), canonica(b)];
  return x !== null && y !== null ? x === y : a === b;
}

const NUMERICAS = new Set(["precio", "depreciacion", "sueldo"]);

export const ID_DEL_RENDIMIENTO = "hoja-apu-rendimiento";
const idDeCantidad = (rubro: string, n: number) => `hoja-apu-${rubro.replace(/\s+/g, "-")}-${n}`;
const idDeDesperdicio = (rubro: string, n: number) => `hoja-apu-desperdicio-${rubro.replace(/\s+/g, "-")}-${n}`;
const idDeCambiar = (rubro: string, n: number) => `hoja-apu-cambiar-${rubro.replace(/\s+/g, "-")}-${n}`;
const idDeQuitar = (rubro: string, n: number) => `hoja-apu-quitar-${rubro.replace(/\s+/g, "-")}-${n}`;

// El campo del APU que el servidor rechazó, para llevarle el foco desde el aviso (la cantidad de la línea, su desperdicio o el
// rendimiento de la partida).
export function idDelCampoRechazado(ubicacion: UbicacionDeApu): string {
  if (ubicacion.campo === "rendimiento") return ID_DEL_RENDIMIENTO;
  if (ubicacion.campo === "desperdicio") return idDeDesperdicio("materiales", ubicacion.fila);
  return idDeCantidad(ubicacion.grupo, ubicacion.fila);
}

export function TablaDelRubro({
  grupo,
  moneda,
  edicion,
  ubicacion,
  idDelError,
  quitable,
  soloLectura,
  alCambiar,
  alRestaurar,
  alQuitar,
  quitarImpedidoPor,
  alCambiarInsumo,
  conDesperdicio = false,
  desperdicios = [],
  desgloseGuardado = null,
  alCambiarDesperdicio,
  alRestaurarDesperdicio,
}: {
  grupo: GrupoApu;
  moneda: string;
  edicion: EdicionDeApu;
  ubicacion: UbicacionDeApu | null;
  idDelError: string;
  // Las líneas se quitan solo en el borrador de una versión guardada (Tarea 26).
  quitable: boolean;
  // F4 2b: sin permiso de edición la cantidad de cada línea es texto.
  soloLectura: boolean;
  alCambiar: (indice: number, texto: string) => void;
  alRestaurar: (indice: number) => void;
  alQuitar: (linea: LineaApu) => void;
  // Un rechazo del servidor sin corregir impide quitar (el id del texto que lo dice): «Quitar» queda `aria-disabled` y su clic
  // no abre la confirmación (lo resuelve `alQuitar`, que lleva el foco al campo rechazado).
  quitarImpedidoPor?: string | undefined;
  // Abre el diálogo único de las líneas en modo «cambiar» (Tarea 8); se pinta donde se pinta «Quitar».
  alCambiarInsumo: (linea: LineaApu) => void;
  // Solo Materiales edita el porcentaje de desperdicio junto a su cantidad neta.
  conDesperdicio?: boolean;
  // F5 vial: la neta, el porcentaje y la traza de cada fila (desde 1) que el servidor reconoce como de su desperdicio.
  desperdicios?: DesperdicioDeApu[];
  // Acta DS-48g: quién guardó el desglose de la base que muestra la tabla (null: ninguno).
  desgloseGuardado?: DesgloseGuardado | null;
  alCambiarDesperdicio?: (indice: number, texto: string) => void;
  alRestaurarDesperdicio?: (indice: number) => void;
}) {
  const mover = (idDe: (rubro: string, n: number) => string, desde: number, paso: 1 | -1) =>
    document.getElementById(idDe(grupo.clave, desde + paso))?.focus();
  const porFila = new Map(desperdicios.map((d) => [d.fila, d]));
  const columnas: ColumnaDensa[] = grupo.columnas.map((c) => {
    if (c.clave === "cantidad") {
      return {
        clave: c.clave,
        titulo: c.rotulo,
        ordenable: false,
        numerica: true,
        celda: (f) => {
          const n = enteroDeDigitos(f.n!);
          const tieneDesperdicio = conDesperdicio && (edicion.desperdicios[n - 1] ?? "").trim() !== "";
          const rotulo = tieneDesperdicio ? "Cantidad neta" : "Cantidad";
          return (
            <CampoDeCelda
              soloLectura={soloLectura}
              id={idDeCantidad(grupo.clave, n)}
              etiqueta={`${rotulo}, ${grupo.rotulo} fila ${n}`}
              valor={edicion.cantidades[grupo.clave]?.[n - 1] ?? f.cantidad!}
              invalido={ubicacion?.campo === "linea" && ubicacion.grupo === grupo.clave && ubicacion.fila === n}
              descripcionId={idDelError}
              alCambiar={(texto) => alCambiar(n - 1, texto)}
              alRestaurar={() => alRestaurar(n - 1)}
              alMover={(paso) => mover(idDeCantidad, n, paso)}
            />
          );
        },
      };
    }
    return {
      clave: c.clave,
      titulo: c.rotulo,
      ordenable: false,
      // Las filas del APU llegan escritas como en los campos (coma decimal y punto de miles: `texto_de_cifra` en
      // `filas_desde_composicion`); se muestran tal cual. Volver a formatearlas convertia «1.500» en «1,500» (B3).
      ...(NUMERICAS.has(c.clave) ? { numerica: true } : {}),
    };
  });
  if (conDesperdicio) {
    const despues = columnas.findIndex((c) => c.clave === "cantidad") + 1;
    columnas.splice(despues, 0, {
      clave: "desperdicio",
      titulo: "Desperdicio (%)",
      ordenable: false,
      numerica: true,
      celda: (f) => {
        const n = enteroDeDigitos(f.n!);
        return (
          <CampoDeCelda
            soloLectura={soloLectura}
            id={idDeDesperdicio(grupo.clave, n)}
            etiqueta={`Desperdicio en porcentaje, ${grupo.rotulo} fila ${n}`}
            valor={edicion.desperdicios[n - 1] ?? ""}
            invalido={ubicacion?.campo === "desperdicio" && ubicacion.fila === n}
            descripcionId={idDelError}
            alCambiar={(texto) => alCambiarDesperdicio?.(n - 1, texto)}
            alRestaurar={() => alRestaurarDesperdicio?.(n - 1)}
            alMover={(paso) => mover(idDeDesperdicio, n, paso)}
          />
        );
      },
    });
  }
  if (desperdicios.length > 0) {
    const tras = columnas.findIndex((c) => c.clave === (conDesperdicio ? "desperdicio" : "cantidad")) + 1;
    columnas.splice(tras, 0, {
      clave: "cantidad_con_desperdicio",
      titulo: "Cantidad con desperdicio",
      ordenable: false,
      numerica: true,
      // Si se cambia la neta o el porcentaje, el producto calculado por el servidor ya no corresponde a lo escrito.
      celda: (f) => {
        const n = enteroDeDigitos(f.n!);
        const traza = porFila.get(n);
        if (!traza) return "";
        const neta = edicion.cantidades[grupo.clave]?.[n - 1] ?? f.cantidad;
        const porcentaje = edicion.desperdicios[n - 1] ?? "";
        return mismaCifra(neta, traza.neta) && mismaCifra(porcentaje, traza.porcentaje) ? (f.cantidad ?? "") : "";
      },
    });
  }
  if (quitable) {
    columnas.push({
      clave: "cambiar",
      titulo: "Cambiar",
      ordenable: false,
      celda: (f) => {
        const n = enteroDeDigitos(f.n!);
        const descripcion = f.descripcion ?? "";
        return (
          <Button
            id={idDeCambiar(grupo.clave, n)}
            kind="ghost"
            size="sm"
            aria-label={`Cambiar el insumo de ${descripcion}, ${grupo.rotulo} fila ${n}`}
            onClick={() => alCambiarInsumo({ grupo: grupo.clave, indice: n - 1, descripcion, boton: idDeCambiar(grupo.clave, n) })}
          >
            Cambiar
          </Button>
        );
      },
    });
    columnas.push({
      clave: "quitar",
      titulo: "Quitar",
      ordenable: false,
      celda: (f) => {
        const n = enteroDeDigitos(f.n!);
        const descripcion = f.descripcion ?? "";
        return (
          <Button
            id={idDeQuitar(grupo.clave, n)}
            kind="ghost"
            size="sm"
            aria-label={`Quitar ${descripcion}, ${grupo.rotulo} fila ${n}`}
            {...(quitarImpedidoPor !== undefined ? { "aria-disabled": true, "aria-describedby": quitarImpedidoPor, className: "silice-hoja__quitar-impedido" } : {})}
            onClick={() => alQuitar({ grupo: grupo.clave, indice: n - 1, descripcion, boton: idDeQuitar(grupo.clave, n) })}
          >
            Quitar
          </Button>
        );
      },
    });
  }
  return (
    <section className="silice-hoja__seccion">
      <h3 className="cds--type-heading-compact-01">
        {grupo.rotulo} · {formatoEsVe(String(grupo.filas.length))} {grupo.filas.length === 1 ? "línea" : "líneas"}
      </h3>
      {grupo.filas.length === 0 ? (
        <p className="cds--type-body-compact-01">Sin líneas.</p>
      ) : (
        <TablaPaginada
          etiqueta={grupo.rotulo}
          desplazable
          columnas={columnas}
          filas={grupo.filas.map((f, i) => ({ ...f, id: `${grupo.clave}-${i}`, n: String(i + 1) }))}
        />
      )}
      {desgloseGuardado && <p className="cds--type-helper-text-01">{textoDelDesgloseGuardado(desgloseGuardado)}</p>}
      <p className="cds--type-body-compact-01">
        <span>Subtotal de {grupo.rotulo.toLowerCase()}:</span> <Cifra monto={grupo.subtotal} unidad={moneda} />
      </p>
    </section>
  );
}
