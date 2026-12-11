/**
 * C2/C4 y C3: dar o quitar capacidades de la isla. Lo usan "Dar a…" (sección Capacidades) y la pestaña Capacidades de la
 * ficha. Los cambios se juntan (cada interruptor queda marcado como cambio sin aplicar) y se aplican todos juntos con
 * "Aplicar N cambios": una sola solicitud, que la persona confirma con UNA tarjeta en la isla (fase C3: la llave sola no
 * aprueba; el núcleo lo verifica con el panel). Mientras espera, la app dice "Confírmalo en la isla".
 */
import { useCallback, useState, type ReactNode } from "react";
import type { Cliente } from "../../api/cliente";
import { Boton } from "../../componentes/Boton";
import { useFranja } from "../../componentes/Franja";
import { es, t } from "../../textos/es";

const D = es.capacidades.dar;
export interface PedidoDar { cap: string; capNombre: string; agente: string; agenteNombre: string; dar: boolean }
type Cambio = { capacidad: string; agente: string; dar: boolean } | { capacidad: string; todos: true };

export interface DarCapacidad {
  /** Toca un interruptor: lo marca como cambio sin aplicar (o lo desmarca si vuelve a como estaba). */
  pedir(p: PedidoDar & { actual: boolean }): void;
  /** "Para todos": un cambio más, sin aplicar todavía. */
  todos(cap: string, capNombre: string): void;
  /** Lo que muestra el interruptor: el cambio sin aplicar, si hay, o lo de ahora. */
  valor(cap: string, agente: string, actual: boolean): boolean;
  esPendiente(cap: string, agente: string): boolean;
  pendientes: number;
  ocupado: boolean;
  barra: ReactNode;
}

export function useDarCapacidad(cliente: Cliente, alListo: () => void): DarCapacidad {
  const franja = useFranja();
  const [cambios, setCambios] = useState<Map<string, Cambio & { texto: string }>>(new Map());
  const [ocupado, setOcupado] = useState(false);
  const aplicar = useCallback(async () => {
    const lista = [...cambios.values()].map(({ texto: _t, ...c }) => c as Cambio);
    if (!lista.length) return;
    setOcupado(true);
    try {
      await cliente.asignarCapacidades(lista);
      franja({ texto: lista.length === 1 ? [...cambios.values()][0].texto : t(D.aplicados, { n: lista.length }) });
      setCambios(new Map());
      alListo();
    } catch (e) {
      franja({ texto: String((e as Error).message) === "cancelado" ? D.cancelado : es.errores.guardar });
    } finally { setOcupado(false); }
  }, [cambios, cliente, franja, alListo]);
  const n = cambios.size;
  return {
    pedir: (p) => setCambios((m) => {
      const x = new Map(m);
      const k = p.cap + ":" + p.agente;
      if (x.has(k) || p.dar === p.actual) x.delete(k);
      else x.set(k, { capacidad: p.cap, agente: p.agente, dar: p.dar, texto: t(p.dar ? D.dada : D.quitada, { capacidad: p.capNombre, agente: p.agenteNombre }) });
      return x;
    }),
    todos: (cap, capNombre) => setCambios((m) => {
      const x = new Map([...m].filter(([k]) => !k.startsWith(cap + ":")));
      x.set(cap + ":*", { capacidad: cap, todos: true, texto: t(D.paraTodos, { capacidad: capNombre }) });
      return x;
    }),
    valor: (cap, agente, actual) => {
      if (cambios.has(cap + ":*")) return true;
      const c = cambios.get(cap + ":" + agente);
      return c && "dar" in c ? c.dar : actual;
    },
    esPendiente: (cap, agente) => cambios.has(cap + ":" + agente) || cambios.has(cap + ":*"),
    pendientes: n,
    ocupado,
    barra: n > 0 ? (
      <div className="barra-cambios" role="status">
        <span>{n === 1 ? D.unCambio : t(D.cambios, { n })}</span>
        <Boton chico variante="fantasma" disabled={ocupado} onClick={() => setCambios(new Map())}>{D.descartar}</Boton>
        <Boton chico variante="principal" disabled={ocupado} onClick={() => void aplicar()}>{n === 1 ? D.aplicarUno : t(D.aplicar, { n })}</Boton>
      </div>
    ) : null,
  };
}
