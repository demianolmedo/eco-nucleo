/**
 * Ficha del agente (DISENO 4.3): cajón lateral con 6 pestañas. Cada pestaña edita un borrador; "Guardar" pide el plan al núcleo,
 * lo muestra en palabras simples ("Esto va a cambiar") y "Aplicar cambios" lo aprueba y lo aplica. La misma ficha sirve para crear
 * (pie "Borrador", botón "Crear agente"). Esc cierra; con cambios sin guardar, pregunta.
 */
import { useEffect, useState, type ReactNode } from "react";
import type { Cliente } from "../../api/cliente";
import type { AgenteEquipo, Ficha as TFicha, PlanPropuesto } from "../../api/esquemas";
import { Boton } from "../../componentes/Boton";
import { Cajon } from "../../componentes/Cajon";
import { Dialogo } from "../../componentes/Dialogo";
import { EstadoError } from "../../componentes/EstadoError";
import { useFranja } from "../../componentes/Franja";
import { Pestanas } from "../../componentes/Pestanas";
import { PUNTO_ESTADO, TEXTO_ESTADO } from "../../mapa/Mapa";
import type { Pestana } from "../../mapa/puesto";
import { es, t } from "../../textos/es";
import { useVentanaChica } from "../../util/ganchos";
import { guardarBorradorLocal, nombreInterno, useBorrador } from "./borrador";
import { Canal } from "./Canal";
import { Herramientas } from "./Herramientas";
import { CapacidadesFicha } from "./Capacidades";
import { EquipoMaquina } from "./EquipoMaquina";
import { FiguraAgente, Identidad } from "./Identidad";
import { Memoria } from "./Memoria";
import { Permisos } from "./Permisos";
import { Rol } from "./Rol";

export const PESTANAS: Pestana[] = ["identidad", "rol", "memoria", "herramientas", "permisos", "canal"];
/** Conciencia de la máquina: la ficha del coordinador, con la isla, suma "Este equipo" (#/nexo/equipo). */
export type PestanaFicha = Pestana | "equipo";
export const PESTANAS_FICHA: PestanaFicha[] = [...PESTANAS, "equipo"];
const textoPestana = (x: PestanaFicha, isla?: boolean) => (x === "equipo" ? es.maquina.pestana : x === "herramientas" && isla ? es.equipo.pestanaCapacidades : es.equipo.pestanas[x]);

interface Props {
  abierta: boolean;
  modo: "editar" | "borrador";
  agente: AgenteEquipo | null;       // al editar
  inicial: TFicha | null;            // ficha de partida (la del núcleo, o el borrador)
  sugerido?: TFicha | null;          // NexOS, pedido 8: el borrador que dejó un agente, ya cargado sobre la ficha (se ve como cambios sin guardar)
  claveBorrador: string;             // para retomar un borrador
  pestana: PestanaFicha;
  alPestana(p: PestanaFicha): void;
  alCerrar(): void;
  alAplicado(): void;
  cliente: Cliente;
  hayOtroCoordinador: boolean;
  totalAgentes: number;
  alMenu?(boton: HTMLButtonElement): void;
  /** C2: con isla (NexOS), la pestaña Herramientas se llama Capacidades y suma lo instalado en la isla. */
  isla?: boolean;
}

export function Ficha(p: Props) {
  const { borrador, setBorrador, cambiar, cambios } = useBorrador(p.inicial);
  const [plan, setPlan] = useState<PlanPropuesto | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState(false);
  const [preguntar, setPreguntar] = useState(false);
  const chica = useVentanaChica();
  const franja = useFranja();
  useEffect(() => { setBorrador(p.sugerido ?? p.inicial); setPlan(null); setError(false); }, [p.inicial, p.sugerido, setBorrador]);
  // un borrador de agente nuevo se puede cerrar y retomar
  useEffect(() => { if (p.modo === "borrador" && borrador && cambios > 0) guardarBorradorLocal(p.claveBorrador, borrador); }, [borrador, cambios, p.modo, p.claveBorrador]);

  const nombre = p.modo === "editar" ? p.agente?.nombre ?? null : null;
  const cerrar = () => { if (cambios > 0 && p.modo === "editar") setPreguntar(true); else p.alCerrar(); };
  async function guardar() {
    if (!borrador) return;
    setGuardando(true); setError(false);
    try {
      const f = p.modo === "borrador" ? { ...borrador, nombre: nombreInterno(borrador.identidad.nombre_visible || "agente") } : borrador;
      const propuesta = /^propuesta-(P-\d+)$/.exec(p.claveBorrador)?.[1];
      if (propuesta) {
        // viene de una "Propuesta de agente": aprobar la propuesta (con las correcciones del dueño) arma el plan
        const r = await p.cliente.decidir(propuesta, "aprobar", f);
        if (!("plan" in r)) throw new Error("sin plan");
        setPlan(r);
      } else setPlan(p.modo === "borrador" ? await p.cliente.crearAgente(f) : await p.cliente.guardarFicha(nombre!, f));
    } catch { setError(true); } finally { setGuardando(false); }
  }
  async function aplicar() {
    if (!plan) return;
    setGuardando(true);
    try {
      await p.cliente.aprobar(plan.plan.huella);
      setPlan(null);
      if (p.modo === "borrador") guardarBorradorLocal(p.claveBorrador, null);
      franja({ texto: es.equipo.confirmar.aplicados, deshacer: () => { void p.cliente.deshacer().then(p.alAplicado); } });
      p.alAplicado();
      if (p.modo === "borrador") p.alCerrar();
    } catch { setError(true); } finally { setGuardando(false); }
  }

  const props = borrador ? { ficha: borrador, cambiar, nombre, cliente: p.cliente, hayOtroCoordinador: p.hayOtroCoordinador } : null;
  const conEquipo = !!p.isla && p.modo === "editar" && p.agente?.rol === "coordinador";
  const pestanas: PestanaFicha[] = conEquipo ? PESTANAS_FICHA : PESTANAS;
  const activa: PestanaFicha = pestanas.includes(p.pestana) ? p.pestana : "identidad";
  const contenido: Record<PestanaFicha, ReactNode> = props ? {
    identidad: <Identidad {...props} />, rol: <Rol {...props} />, memoria: <Memoria {...props} />,
    herramientas: p.isla ? <CapacidadesFicha {...props} nombreVisible={p.agente?.nombre_visible ?? nombre ?? ""} /> : <Herramientas {...props} />, permisos: <Permisos {...props} />, canal: <Canal {...props} />,
    equipo: conEquipo ? <EquipoMaquina cliente={p.cliente} /> : null,
  } : { identidad: null, rol: null, memoria: null, herramientas: null, permisos: null, canal: null, equipo: null };
  const titulo = p.modo === "borrador" ? (borrador?.identidad.nombre_visible || es.equipo.crear.nuevo) : (p.agente?.nombre_visible ?? "");
  const textoPlan = plan ? (Array.isArray(plan.plan.texto) ? plan.plan.texto : plan.plan.texto.split("\n")) : [];
  const pie = (
    <>
      <span className="estado-pie" aria-live="polite">
        {p.modo === "borrador" ? es.equipo.crear.borrador : cambios === 1 ? es.equipo.pie.cambio : cambios ? t(es.equipo.pie.cambios, { n: cambios }) : es.equipo.pie.sinCambios}
        {p.modo === "borrador" && p.totalAgentes >= 4 && <span className="aviso-gasto">{es.asistente.paso6.gasto}</span>}
      </span>
      {p.modo === "editar" && <Boton disabled={!cambios} onClick={() => setBorrador(p.inicial)}>{es.equipo.pie.descartar}</Boton>}
      <Boton variante="principal" ocupado={guardando} disabled={p.modo === "editar" ? !cambios : !borrador?.identidad.nombre_visible.trim()} onClick={guardar}>
        {p.modo === "borrador" ? es.equipo.crear.crear : es.equipo.pie.guardar}
      </Boton>
    </>
  );

  return (
    <>
      <Cajon abierto={p.abierta} alCerrar={cerrar} titulo={titulo} pie={pie} cabecera={
        <div className={"foto" + (borrador?.identidad.foto ? "" : " vacia")}><FiguraAgente foto={borrador?.identidad.foto ?? null} /></div>
      } cabeceraFin={<>
        {p.agente && <span className="estado"><i className={"punto " + PUNTO_ESTADO[p.agente.estado]} aria-hidden="true" />{TEXTO_ESTADO[p.agente.estado]}</span>}
        {p.alMenu && p.agente && <Boton variante="fantasma" soloIcono icono="puntos" aria-haspopup="menu" aria-label={es.extra.menuAgente} onClick={(e) => p.alMenu!(e.currentTarget)} />}
      </>}>
        {error && <EstadoError texto={es.errores.guardar} alReintentar={plan ? aplicar : guardar} />}
        {chica && (
          <label className="selector-pestana">
            <span className="solo-lector">{es.extra.pestanaFicha}</span>
            <select className="entrada" value={activa} onChange={(e) => p.alPestana(e.target.value as PestanaFicha)}>
              {pestanas.map((x) => <option key={x} value={x}>{textoPestana(x, p.isla)}</option>)}
            </select>
          </label>
        )}
        <div className={chica ? "pestanas-chica" : undefined}>
          <Pestanas nombre={titulo} activa={activa} alCambiar={(x) => p.alPestana(x as PestanaFicha)}
            pestanas={pestanas.map((x) => ({ id: x, texto: textoPestana(x, p.isla), contenido: contenido[x] }))} />
        </div>
      </Cajon>
      <Cajon forma="hoja" abierto={!!plan} alCerrar={() => setPlan(null)} titulo={es.equipo.confirmar.titulo}
        pie={<><Boton onClick={() => setPlan(null)}>{es.equipo.confirmar.cancelar}</Boton><Boton variante="principal" ocupado={guardando} onClick={aplicar} data-aplicar>{es.equipo.confirmar.aplicar}</Boton></>}>
        <ul className="plan-texto">{textoPlan.map((x, i) => <li key={i}>{x}</li>)}</ul>
      </Cajon>
      <Dialogo abierto={preguntar} texto={t(es.equipo.pie.cambios, { n: cambios })} si={es.equipo.pie.descartar} no={es.asistente.salir.seguir}
        alCancelar={() => setPreguntar(false)} alAceptar={() => { setPreguntar(false); setBorrador(p.inicial); p.alCerrar(); }} />
    </>
  );
}
