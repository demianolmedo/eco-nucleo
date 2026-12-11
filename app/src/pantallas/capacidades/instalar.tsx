/**
 * Fase C3: instalar, quitar, prender y apagar desde Agentes. La app no instala ni aprueba: deja una solicitud y la
 * persona dice que sí en la tarjeta de la isla (el núcleo lo verifica con el panel); después el panel lo hace y la app
 * muestra el avance (en cola, bajando, armando, aplicando) sin inventar porcentajes.
 *
 * "Instalar" abre esta tarjeta en Agentes: qué es, de quién, qué va a poder hacer, a qué accede, cuánto pesa (solo si
 * todas las partes están medidas) y "Lo van a usar", que acá se puede cambiar antes de pedirlo (decisión 17).
 */
import { useCallback, useEffect, useState } from "react";
import type { Cliente } from "../../api/cliente";
import type { Capacidad } from "../../api/esquemas";
import { Boton } from "../../componentes/Boton";
import { Cajon } from "../../componentes/Cajon";
import { useFranja } from "../../componentes/Franja";
import { es, miles, t } from "../../textos/es";

const K = es.capacidades;
const I = K.instalar;
export interface PedidoInstalar { titulo: string; partes: Capacidad[]; programa?: string }
type Accion = "instalar" | "quitar" | "prender" | "apagar";
export type NivelHerramienta = "importante" | "siempre" | "apagada";

/** Pide una acción, espera el sí de la isla y que el panel termine; avisa con la franja. */
export function useSolicitud(cliente: Cliente, alListo: () => void) {
  const franja = useFranja();
  const [ocupado, setOcupado] = useState<string | null>(null);
  const pedir = useCallback(async (accion: Accion, partes: Capacidad[], programa?: string, para?: "todos" | string[]) => {
    const clave = accion + ":" + partes.map((c) => c.id).join(",");
    setOcupado(clave);
    const nombre = programa ? (partes.find((c) => c.tipo === "app")?.nombre ?? partes[0].nombre) : partes[0].nombre;
    try {
      await cliente.solicitarCapacidad({ accion, capacidades: partes.map((c) => c.id), programa, para });
      franja({ texto: t(I.listo[accion], { capacidad: nombre }) });
      alListo();
    } catch (e) {
      const m = String((e as Error).message);
      franja({ texto: m === "cancelado" ? es.capacidades.dar.cancelado : t(I.fallo, { capacidad: nombre, motivo: m }) });
      alListo();
    } finally { setOcupado(null); }
  }, [cliente, franja, alListo]);
  /** El permiso de una herramienta de un conector (Lo importante, Siempre o Apagada), con el sí de la isla. */
  const permiso = useCallback(async (c: Capacidad, herramienta: string, nivel: NivelHerramienta) => {
    setOcupado("permiso:" + c.id + ":" + herramienta);
    try {
      await cliente.solicitarCapacidad({ accion: "permiso", capacidades: [c.id], herramienta, nivel });
      franja({ texto: t(I.permiso.listo, { herramienta, nivel: I.permiso.niveles[nivel] }) });
    } catch (e) {
      const m = String((e as Error).message);
      franja({ texto: m === "cancelado" ? es.capacidades.dar.cancelado : t(I.fallo, { capacidad: c.nombre, motivo: m }) });
    } finally { setOcupado(null); alListo(); }
  }, [cliente, franja, alListo]);
  return { pedir: (a: Accion, p: Capacidad[], prog?: string, para?: "todos" | string[]) => void pedir(a, p, prog, para),
    permiso: (c: Capacidad, h: string, n: NivelHerramienta) => void permiso(c, h, n), ocupado };
}
export type Solicitar = ReturnType<typeof useSolicitud>;

const medido = (cs: Capacidad[]) => cs.every((c) => c.descarga_mb != null && c.disco_mb != null);

/** La tarjeta de instalar en Agentes. */
export function CajonInstalar({ cliente, pedido, alCerrar, solicitar }: { cliente: Cliente; pedido: PedidoInstalar | null; alCerrar(): void; solicitar: Solicitar }) {
  const [modo, setModo] = useState<"fabrica" | "todos" | "algunos">("fabrica");
  const [elegidos, setElegidos] = useState<Set<string>>(new Set());
  const [agentes, setAgentes] = useState<{ nombre: string; nombre_visible: string }[]>([]);
  useEffect(() => { setModo("fabrica"); setElegidos(new Set()); }, [pedido]);
  useEffect(() => {
    if (modo !== "algunos" || agentes.length) return;
    cliente.equipo().then((e) => setAgentes(e.agentes.map((a) => ({ nombre: a.nombre, nombre_visible: a.nombre_visible })))).catch(() => {});
  }, [modo, agentes.length, cliente]);
  const partes = pedido?.partes ?? [];
  const conector = partes.some((c) => c.tipo === "conector");
  const fabrica = conector ? (partes.some((c) => c.tipo !== "conector") ? I.fabrica.mixto : I.fabrica.conector) : I.fabrica.todos;
  const listo = modo !== "algunos" || elegidos.size > 0;
  const enviar = () => {
    if (!pedido) return;
    const para = modo === "todos" ? "todos" as const : modo === "algunos" ? [...elegidos] : undefined;
    solicitar.pedir("instalar", partes, pedido.programa, para);
    alCerrar();
  };
  return (
    <Cajon abierto={!!pedido} alCerrar={alCerrar} titulo={pedido ? t(I.titulo, { capacidad: pedido.titulo }) : ""}
      pie={<><span className="estado-pie" /><Boton onClick={alCerrar}>{I.cancelar}</Boton><Boton variante="principal" disabled={!listo} onClick={enviar}>{I.pedir}</Boton></>}>
      {pedido && (
        <div className="programa-detalle">
          <p className="apoyo">{I.explica}</p>
          <section aria-labelledby="et-inst-que">
            <h3 className="titulo-seccion" id="et-inst-que">{I.que}</h3>
            <ul className="partes">
              {partes.map((c) => (
                <li key={c.id} className="parte" data-parte={c.id}>
                  <div className="capacidad">
                    <span className="linea"><span className="titulo-fila">{c.nombre}</span><span className="marca-tipo">{K.tipos[c.tipo]}</span></span>
                    {c.puede.length > 0 && <span className="sub">{c.puede.join(". ")}</span>}
                    <span className="sub">{K.niveles[c.nivel]}{c.de ? ` · ${c.de}` : ""}{c.version ? ` · ${t(I.version, { v: c.version })}` : ""}</span>
                    {c.accede && <span className="sub">{[c.accede.casa && I.casa[c.accede.casa], c.accede.red && I.red[c.accede.red],
                      c.accede.escribe_en.length ? t(I.escribe, { carpetas: c.accede.escribe_en.join(", ") }) : null].filter(Boolean).join(" · ")}</span>}
                    {(c.herramientas?.length ?? 0) > 0 && <span className="sub">{t(I.herramientas, { lista: c.herramientas!.slice(0, 5).map((h) => h.que || h.nombre).join("; ") })}</span>}
                  </div>
                </li>
              ))}
            </ul>
            {medido(partes)
              ? <p className="apoyo cifra">{t(I.peso, { bajar: miles(Math.round(partes.reduce((n, c) => n + (c.descarga_mb ?? 0), 0))), disco: miles(Math.round(partes.reduce((n, c) => n + (c.disco_mb ?? 0), 0))) })}</p>
              : null}
          </section>
          <fieldset className="lo-van-a-usar">
            <legend className="titulo-seccion">{I.usan}</legend>
            <label><input type="radio" name="usan" checked={modo === "fabrica"} onChange={() => setModo("fabrica")} /> {t(I.comoViene, { regla: fabrica })}</label>
            <label><input type="radio" name="usan" checked={modo === "todos"} onChange={() => setModo("todos")} /> {K.dar.todos}</label>
            <label><input type="radio" name="usan" checked={modo === "algunos"} onChange={() => setModo("algunos")} /> {I.algunos}</label>
            {modo === "algunos" && (
              <div className="elegir-agentes">
                {agentes.map((a) => (
                  <label key={a.nombre}><input type="checkbox" checked={elegidos.has(a.nombre)}
                    onChange={(e) => setElegidos((s) => { const n = new Set(s); if (e.target.checked) n.add(a.nombre); else n.delete(a.nombre); return n; })} /> {a.nombre_visible}</label>
                ))}
              </div>
            )}
          </fieldset>
        </div>
      )}
    </Cajon>
  );
}
