/**
 * Cuentas y modelos (fase 8b, DISENO 4.10): las cuentas del usuario, cuánto cupo le queda a cada una y qué pasa cuando
 * una se acaba. Contra API.md 12. La credencial nunca vuelve a la ventana.
 *
 * R2: la lista de cuentas no pagina ni trae buscador mientras tenga 10 o menos (DISENO 4.10: buscador y filtro por
 * proveedor recién desde 10). Los "Últimos cambios" son los 5 últimos; "Ver todos" lleva a Actividad filtrada por
 * "Cambio de cuenta", que sí cumple la regla de 10 puntos.
 *
 * Ecosistema isla y app, fase 2: con el archivo del panel de la isla (NexOS), el núcleo suma a GET /v1/cuentas las
 * conexiones "de este equipo", la incluida y las de servidor (`solo_lectura`). Van en su propia lista, "Conexiones de este
 * equipo" (TablaPaginada sobre GET /v1/conexiones: paginación, buscador, filtros, orden y estados), sin menú de quitar ni
 * de iniciar sesión y sin los avisos de cupo y de sesión. Sin ese archivo (la app de escritorio) no aparece nada nuevo.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import type { Cliente } from "../api/cliente";
import type { Actividad, Cuenta, Cupo, ParamsListado, SesionCodex } from "../api/esquemas";
import { nombreVisible } from "../api/doble";
import { Boton } from "../componentes/Boton";
import { TablaPaginada, type Columna } from "../componentes/TablaPaginada";
import { Cajon } from "../componentes/Cajon";
import { Dialogo } from "../componentes/Dialogo";
import { useFranja } from "../componentes/Franja";
import { Interruptor } from "../componentes/Interruptor";
import { Menu, type ItemMenu } from "../componentes/Menu";
import { irA } from "../rutas";
import { CajonSesion, MotoresAPedido } from "./SesionConexion";
import { es, t } from "../textos/es";

const C = es.cuentas;
const PROV: Record<Cuenta["motor"], string> = { claude: C.proveedor.claude, codex: C.proveedor.codex, local: C.proveedor.local, antigravity: C.proveedor.antigravity, servidor: C.proveedor.servidor };
const CX = C.conexiones;

/** Uso sin inventar (spec 3.7): la incluida no cuesta; un plan con sesión no informa su uso al núcleo; un servidor, sin dato. */
function usoDe(c: Cuenta): string {
  if (c.origen === "incluida") return CX.sinCosto;
  if (c.origen === "equipo") return CX.planNoInforma;
  return CX.sinDato;
}

/** Las conexiones que informa la isla: solo lectura, con toda la regla de listados (R2). */
/** El estado de una conexión del panel; el modelo local que se baja en el primer arranque dice cuánto falta, no "Lista". */
export function textoEstadoConexion(c: Pick<Cuenta, "estado" | "avance" | "origen">): string {
  if (!c.estado) return "";
  if (c.estado === "preparando" && c.avance != null) return t(c.origen === "incluida" ? CX.preparandoLocal : CX.preparandoAvance, { n: c.avance });
  return CX.estado[c.estado];
}

function ConexionesDelEquipo({ cliente, vuelta, alSesion }: { cliente: Cliente; vuelta: number; alSesion?(c: Cuenta): void }) {
  const cargar = useCallback((p: ParamsListado) => cliente.listar("conexiones", p), [cliente, vuelta]); // eslint-disable-line react-hooks/exhaustive-deps
  const columnas: Columna<Cuenta>[] = useMemo(() => [
    { id: "etiqueta", titulo: CX.columnas.conexion, principal: true, csv: (c) => c.etiqueta,
      celda: (c) => <span className="titulo-fila">{c.etiqueta}{c.elegida && <span className="marca-tipo uso">{CX.predeterminada}</span>}</span> },
    { id: "origen", titulo: CX.columnas.origen, csv: (c) => (c.origen ? CX.origen[c.origen as keyof typeof CX.origen] : ""),
      celda: (c) => (c.origen && c.origen !== "propia" ? CX.origen[c.origen] : "") },
    { id: "estado", titulo: CX.columnas.estado, csv: (c) => textoEstadoConexion(c),
      celda: (c) => c.estado ? <span className="estado"><i className={"punto " + (c.estado === "lista" ? "ok" : c.estado === "sin-cupo" || c.estado === "preparando" ? "aviso" : "error")} aria-hidden="true" />{textoEstadoConexion(c)}</span> : null },
    { id: "modelo", titulo: CX.columnas.modelo, ordena: false, csv: (c) => c.modelo ?? "", celda: (c) => c.modelo ?? "" },
    { id: "uso", titulo: CX.columnas.uso, ordena: false, celda: (c) => <span className="apoyo">{usoDe(c)}</span> },
    { id: "usan", titulo: CX.columnas.usan, ordena: false,
      celda: (c) => (c.agentes?.length ? (c.agentes.length > 3 ? CX.todos : c.agentes.map(nombreVisible).join(", ")) : C.tarjeta.nadie) },
    // NexOS, login sin terminal: una cuenta del panel sin sesión se inicia desde acá (con el sí de la isla)
    { id: "sesion", titulo: "", ordena: false, der: true, arriba: true,
      celda: (c) => alSesion && (c.motor === "claude" || c.motor === "codex") && (c.estado === "sin-sesion" || c.estado === "error")
        && <Boton chico onClick={() => alSesion(c)} aria-label={t(es.sesionPanel.iniciarDe, { conexion: c.etiqueta })}>{es.sesionPanel.iniciar}</Boton> },
  ], [alSesion]);
  const opciones = <K extends string>(o: Record<K, string>) => (Object.keys(o) as K[]).map((valor) => ({ valor, texto: o[valor] }));
  return (
    <section className="conexiones-equipo" aria-labelledby="et-conexiones">
      <h2 className="titulo-seccion" id="et-conexiones">{CX.titulo}</h2>
      <p className="apoyo">{CX.explica}</p>
      <TablaPaginada<Cuenta> clave="cx" titulo={CX.titulo} columnas={columnas} cargar={cargar} idDe={(c) => c.id}
        ordenInicial="etiqueta:asc" placeholder={CX.buscar}
        filtros={[{ id: "origen", tipo: "chips", contar: true, titulo: CX.columnas.origen, opciones: opciones(CX.origen) },
                  { id: "estado", tipo: "chips", contar: true, titulo: CX.columnas.estado, opciones: opciones(CX.estado) }]}
        vacio={{ titulo: CX.vacio }} />
    </section>
  );
}
const TIPOS: { tipo: Cuenta["tipo"]; texto: string; clave: boolean; pronto?: boolean }[] = [
  { tipo: "plan-claude", texto: C.tipos.planClaude, clave: false }, { tipo: "clave-anthropic", texto: C.tipos.claveAnthropic, clave: true },
  { tipo: "chatgpt", texto: C.tipos.chatgpt, clave: false }, { tipo: "clave-openai", texto: C.tipos.claveOpenai, clave: true },
  { tipo: "local", texto: C.tipos.local, clave: false, pronto: true },
];
const UMBRALES = [50, 55, 60, 65, 70, 75, 80, 85, 90, 95];   // DISENO 4.10: de 50 a 95 (lista fija, no pagina)

const horaCorta = new Intl.DateTimeFormat("es", { hour: "2-digit", minute: "2-digit" });
const diaHora = new Intl.DateTimeFormat("es", { weekday: "short", hour: "2-digit", minute: "2-digit" });
function cuando(iso?: string | null): string {
  if (!iso) return "";
  const d = new Date(iso), hoy = new Date();
  return d.toDateString() === hoy.toDateString() ? horaCorta.format(d) : diaHora.format(d);
}
const nivel = (pct: number | null) => (pct == null ? "sin-dato" : pct >= 90 ? "limite" : pct >= 80 ? "aviso" : "");

function Medidor({ nombre, pct, renueva, cifra }: { nombre: string; pct: number | null; renueva?: string | null; cifra?: string }) {
  return (
    <div className={"medidor " + nivel(pct)} role="meter" aria-label={nombre} aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct ?? undefined}
      aria-valuetext={pct == null ? C.sinDato : cifra ?? `${pct} %`}>
      <span>{nombre}</span>
      <span className="barra">{pct != null && <span className="relleno" style={{ transform: `scaleX(${Math.min(1, pct / 100)})` }} />}</span>
      <span className="cifra">{pct == null ? C.sinDato : cifra ?? `${pct} %`}</span>
      {renueva && <span className="renueva">{t(C.tarjeta.renueva, { cuando: cuando(renueva) })}</span>}
    </div>
  );
}

function Medidores({ c, alReintentar, alSesion }: { c: Cuenta; alReintentar(): void; alSesion(): void }) {
  const q: Cupo | undefined = c.cupo;
  if (q?.error) return <div className="aviso-error" role="alert"><i className="punto" aria-hidden="true" /><p>{C.estados.noCupo}</p><Boton chico onClick={alReintentar}>{es.errores.reintentar}</Boton></div>;
  if (q?.sesion_vencida) return <div className="aviso-error" role="alert"><i className="punto" aria-hidden="true" /><p>{C.estados.sesionOtraVez}</p><Boton chico onClick={alSesion}>{C.menu.iniciarSesion}</Boton></div>;
  if (!q) return <p className="apoyo">{C.sinMedidor.texto}</p>;
  if (q.estimado && q.tope) return <Medidor nombre={C.tarjeta.gastoMes} pct={q.pct} renueva={q.renueva} cifra={`${t(C.gasto, { gasto: q.gasto ?? 0, tope: q.tope })} (${C.tarjeta.estimado})`} />;
  const v = q.ventanas ?? {};
  if (!q.medido && !v.five_hour && !v.seven_day) return <p className="apoyo">{q.agotada ? C.sinMedidor.limite : C.sinMedidor.texto}</p>;
  return (
    <>
      {v.five_hour && <Medidor nombre={C.tarjeta.ventanaCorta} pct={v.five_hour.pct} renueva={v.five_hour.renueva} />}
      <Medidor nombre={C.tarjeta.semana} pct={v.seven_day?.pct ?? null} renueva={v.seven_day?.renueva} />
    </>
  );
}

const esCodex = (c: { tipo?: Cuenta["tipo"] | null; motor?: Cuenta["motor"] }) => c.tipo === "chatgpt" || c.motor === "codex";

/** NexOS 10g: inicio de sesión de Codex sin terminal. Lanza el flujo oficial por código de dispositivo en la carpeta de la
 * cuenta y muestra el enlace de OpenAI y el código de un solo uso; consulta hasta que la sesión queda iniciada. */
function CodigoCodex({ cliente, cuenta, alListo, alError }: { cliente: Cliente; cuenta: string; alListo(): void; alError(): void }) {
  const [s, setS] = useState<SesionCodex | null>(null);
  const [vencio, setVencio] = useState(false);
  const [copiado, setCopiado] = useState(false);
  const pedir = useCallback(() => {
    setVencio(false); setS(null);
    cliente.iniciarSesionCodex(cuenta).then(setS).catch(alError);
  }, [cliente, cuenta, alError]);
  useEffect(pedir, [pedir]);
  useEffect(() => {
    if (!s?.esperando) return;
    const r = setInterval(() => {
      cliente.sesionCodex(cuenta).then((x) => {
        if (x.sesion !== "sin-sesion") { setS(x); alListo(); }
        else if (!x.esperando) { setS(x); setVencio(true); }
      }).catch(() => {});
    }, 1500);
    return () => clearInterval(r);
  }, [s?.esperando, cliente, cuenta, alListo]);
  if (s && s.sesion !== "sin-sesion") return <span className="nota" role="status"><i className="punto ok" aria-hidden="true" />{es.extra.listo}</span>;
  if (vencio || s?.error) return (
    <div className="aviso-error" role="alert"><i className="punto" aria-hidden="true" /><p>{es.errores.sesion}</p><Boton chico onClick={pedir}>{C.codigo.otro}</Boton></div>
  );
  if (!s?.url || !s.codigo) return <span className="apoyo" role="status" aria-busy="true">{es.asistente.paso5.espera}</span>;
  return (
    <div className="codigo-codex">
      <a className="boton principal" href={s.url} target="_blank" rel="noopener noreferrer">{C.codigo.abrir}</a>
      <p className="apoyo">{C.codigo.escribe}</p>
      <p className="codigo mono" aria-live="polite">{s.codigo}</p>
      <Boton chico onClick={() => void navigator.clipboard?.writeText(s.codigo ?? "").then(() => setCopiado(true)).catch(() => {})}>{copiado ? C.codigo.copiado : C.codigo.copiar}</Boton>
      <p className="apoyo">{C.codigo.vence}</p>
    </div>
  );
}

export function Cuentas({ cliente }: { cliente: Cliente }) {
  const franja = useFranja();
  const [cuentas, setCuentas] = useState<Cuenta[] | null>(null);
  const [falla, setFalla] = useState(false);
  const [umbral, setUmbral] = useState(90);
  const [automatico, setAutomatico] = useState(true);
  const [cambios, setCambios] = useState<Actividad[]>([]);
  const [menu, setMenu] = useState<{ ancla: HTMLElement; c: Cuenta } | null>(null);
  const [quitar, setQuitar] = useState<Cuenta | null>(null);
  const [renombrar, setRenombrar] = useState<{ c: Cuenta; nombre: string } | null>(null);
  const [alta, setAlta] = useState(false);
  const [sesionCodex, setSesionCodex] = useState<Cuenta | null>(null);

  const cargar = useCallback(() => {
    setFalla(false);
    cliente.cuentas().then((cs) => {
      setCuentas(cs);
      setVueltaCx((v) => v + 1);
      const primera = cs.find((c) => c.tipo !== "local" && !c.solo_lectura);
      if (primera) cliente.cupoCuenta(primera.id).then((q) => { setUmbral(q.umbral); setAutomatico(q.automatico); }).catch(() => {});
    }).catch(() => setFalla(true));
    cliente.listar("actividad", { pagina: 1, por_pagina: 10, orden: "hora:desc", filtros: { tipo: "cambio-cuenta" } }).then((r) => setCambios(r.items.slice(0, 5))).catch(() => setCambios([]));
  }, [cliente]);
  useEffect(cargar, [cargar]);

  /** Cada cambio de cuentas es un plan que aprueba el dueño (con su llave): aquí se aprueba al confirmar. */
  const conPlan = useCallback(async (pedido: Promise<{ plan: { huella: string } }>) => {
    try { const p = await pedido; await cliente.aprobar(p.plan.huella); franja({ texto: es.equipo.deshacer.listo }); cargar(); }
    catch { franja({ texto: es.errores.guardar }); }
  }, [cliente, franja, cargar]);

  const [vueltaCx, setVueltaCx] = useState(0);
  const [sesionDe, setSesionDe] = useState<{ id: string; etiqueta: string } | null>(null);
  const propias = useMemo(() => (cuentas ?? []).filter((c) => !c.solo_lectura), [cuentas]);
  const delPanel = (cuentas ?? []).filter((c) => c.solo_lectura);
  // NexOS: Antigravity no se ofrece si el panel no lo trae (la imagen pública no lo trae); la app de escritorio sigue igual
  const [nexos, setNexos] = useState(false);
  useEffect(() => { cliente.estado().then((e) => setNexos(!!e.isla)).catch(() => {}); }, [cliente]);
  const usadas = propias.filter((c) => c.tipo !== "local");
  const sinCupo = usadas.length > 0 && usadas.every((c) => c.cupo?.agotada);
  const vuelve = useMemo(() => usadas.map((c) => c.cupo?.renueva).filter(Boolean).sort()[0], [usadas]);
  const avisos = usadas.filter((c) => (c.cupo?.pct ?? 0) >= 80 && !c.cupo?.agotada);

  const itemsMenu = (c: Cuenta): ItemMenu[] => [
    { texto: C.menu.renombrar, alElegir: () => setRenombrar({ c, nombre: c.etiqueta }) },
    ...(c.papel !== "principal" ? [{ texto: C.menu.principal, alElegir: () => void conPlan(cliente.editarCuenta(c.id, { principal: true })) }] : []),
    { texto: C.menu.iniciarSesion, alElegir: () => (esCodex(c) ? setSesionCodex(c)
      : void cliente.iniciarSesion().then(() => franja({ texto: es.asistente.paso5.espera })).catch(() => franja({ texto: es.errores.sesion }))) },
    { texto: C.menu.quitar, peligro: true, separado: true, alElegir: () => setQuitar(c) },
  ];

  return (
    <div className="cascaron cuentas">
      <div className="barra-pantalla"><span className="separa" /><Boton variante="principal" icono="mas" onClick={() => setAlta(true)}>{C.accion}</Boton></div>
      {sinCupo && <div className="aviso-error" role="alert"><i className="punto" aria-hidden="true" /><p>{t(C.avisos.ninguna, { hora: cuando(vuelve) })}</p></div>}
      {!sinCupo && avisos.map((c) => <div key={c.id} className="caja-aviso atencion" role="status"><i className="punto" aria-hidden="true" /><p>{t(C.avisos.va, { cuenta: c.etiqueta, n: c.cupo!.pct! })}</p></div>)}

      <section className="cambio-auto" aria-label={C.cambioAuto.titulo}>
        <div className="cambio-fila">
          <span className="titulo-seccion">{C.cambioAuto.titulo}</span>
          <Interruptor nombre={C.cambioAuto.titulo} activo={automatico} alCambiar={(v) => void conPlan(cliente.cambiarCupo({ automatico: v }))} />
          <span className="apoyo">{automatico ? C.cambioAuto.activado : C.cambioAuto.apagado}</span>
          <label className="umbral">
            <span>{C.umbralEtiqueta}</span>
            <select className="entrada" value={Math.min(95, umbral)} disabled={!automatico} onChange={(e) => void conPlan(cliente.cambiarCupo({ umbral: Number(e.target.value) }))}>
              {UMBRALES.map((n) => <option key={n} value={n}>{n} %</option>)}
            </select>
          </label>
        </div>
        <p className="apoyo">{C.cambioAuto.explica}</p>
      </section>

      {falla ? (
        <div className="aviso-error" role="alert"><i className="punto" aria-hidden="true" /><p>{es.errores.carga}</p><Boton chico onClick={cargar}>{es.errores.reintentar}</Boton></div>
      ) : cuentas === null ? (
        <section className="lista-cuentas" aria-busy="true">{[0, 1, 2, 3].map((i) => <div key={i} className="cuenta cuenta-esq" aria-hidden="true" />)}</section>
      ) : propias.length === 0 && delPanel.length > 0 ? (
        <><MotoresAPedido cliente={cliente} alCambio={() => { cargar(); setVueltaCx((v) => v + 1); }} />
        <ConexionesDelEquipo cliente={cliente} vuelta={vueltaCx} alSesion={(c) => setSesionDe({ id: c.id, etiqueta: c.etiqueta })} /></>
      ) : propias.length === 0 ? (
        <div className="vacio"><h2>{C.estados.vacio}</h2><Boton variante="principal" onClick={() => setAlta(true)}>{C.estados.agregarPrimera}</Boton></div>
      ) : (
        <>
        {delPanel.length > 0 && <MotoresAPedido cliente={cliente} alCambio={() => { cargar(); setVueltaCx((v) => v + 1); }} />}
        {delPanel.length > 0 && <ConexionesDelEquipo cliente={cliente} vuelta={vueltaCx} alSesion={(c) => setSesionDe({ id: c.id, etiqueta: c.etiqueta })} />}
        <section className="lista-cuentas" aria-label={C.titulo}>
          {propias.map((c) => (
            <article key={c.id} className="cuenta" data-cuenta={c.id}>
              <div className="cuenta-cabeza">
                <h2>{PROV[c.motor]} <span className="prov">· {c.etiqueta}</span></h2>
                <span className="marca-tipo">{c.papel === "principal" ? C.tarjeta.principal : C.tarjeta.respaldo}</span>
                {c.en_uso && <span className="marca-tipo uso">{C.tarjeta.enUso}</span>}
                <Boton variante="fantasma" soloIcono icono="puntos" aria-haspopup="menu" aria-label={es.extra.masAcciones + ": " + c.etiqueta} onClick={(e) => setMenu({ ancla: e.currentTarget, c })} />
              </div>
              <Medidores c={c} alReintentar={cargar} alSesion={() => (esCodex(c) ? setSesionCodex(c) : void cliente.iniciarSesion().catch(() => franja({ texto: es.errores.sesion })))} />
              <p className="usan">{t(C.tarjeta.usan, { agentes: c.agentes?.length ? c.agentes.map(nombreVisible).join(", ") : C.tarjeta.nadie })}</p>
            </article>
          ))}
          {delPanel.length === 0 && <>
          {!nexos && <article className="cuenta pronto"><div className="cuenta-cabeza"><h2>{es.extra.motores.antigravity.nombre}</h2><span className="marca-tipo">{C.tarjeta.pronto}</span></div></article>}
          <article className="cuenta pronto"><div className="cuenta-cabeza"><h2>{C.tipos.local}</h2><span className="marca-tipo">{C.tarjeta.pronto}</span></div></article>
          </>}
        </section>
        </>
      )}

      <section className="ultimos" aria-labelledby="et-ultimos">
        <div className="ultimos-cabeza">
          <h2 className="titulo-seccion" id="et-ultimos">{C.ultimos.titulo}</h2>
          <button type="button" className="enlace" onClick={() => irA("actividad", new URLSearchParams({ tipo: "cambio-cuenta" }))}>{C.ultimos.verTodos}</button>
        </div>
        {/* los 5 últimos: lista fija y corta, no pagina ("Ver todos" va a Actividad, que pagina) */}
        {cambios.length ? <ul className="renglones-cambio">{cambios.map((a) => <li key={a.id}><span className="hora">{cuando(a.hora)}</span><span>{a.resumen}</span></li>)}</ul>
          : <p className="vacio-linea">{es.extra.historialVacio}</p>}
      </section>

      {menu && <Menu ancla={menu.ancla} nombre={es.extra.masAcciones} items={itemsMenu(menu.c)} alCerrar={() => setMenu(null)} />}
      <Dialogo abierto={!!quitar} peligro texto={quitar ? t(C.quitar.pregunta, { cuenta: quitar.etiqueta }) : ""} si={C.quitar.si} no={C.quitar.no}
        alCancelar={() => setQuitar(null)} alAceptar={() => { const c = quitar!; setQuitar(null); void conPlan(cliente.quitarCuenta(c.id)); }} />
      <Cajon abierto={!!renombrar} alCerrar={() => setRenombrar(null)} titulo={C.menu.renombrar}
        pie={<><span className="estado-pie" /><Boton onClick={() => setRenombrar(null)}>{C.quitar.no}</Boton><Boton variante="principal" disabled={!renombrar?.nombre.trim()}
          onClick={() => { const r = renombrar!; setRenombrar(null); void conPlan(cliente.editarCuenta(r.c.id, { etiqueta: r.nombre.trim() })); }}>{es.equipo.pie.guardar}</Boton></>}>
        {renombrar && <div className="campo"><label htmlFor="ren-nombre">{C.alta.nombre}</label><input id="ren-nombre" className="entrada" maxLength={40} value={renombrar.nombre} data-foco-inicial
          onChange={(e) => setRenombrar({ ...renombrar, nombre: e.target.value })} /></div>}
      </Cajon>
      <Cajon abierto={!!sesionCodex} alCerrar={() => setSesionCodex(null)} titulo={sesionCodex ? `${C.menu.iniciarSesion} · ${sesionCodex.etiqueta}` : ""}
        pie={<><span className="estado-pie" /><Boton onClick={() => setSesionCodex(null)}>{es.extra.cerrar}</Boton></>}>
        {sesionCodex && <CodigoCodex cliente={cliente} cuenta={sesionCodex.id} alListo={() => { franja({ texto: es.extra.listo }); cargar(); }}
          alError={() => franja({ texto: es.errores.sesion })} />}
      </Cajon>
      <AltaCuenta abierto={alta} cliente={cliente} hay={propias} alCerrar={() => setAlta(false)} alListo={() => { setAlta(false); franja({ texto: es.equipo.deshacer.listo }); cargar(); }} />
      <CajonSesion cliente={cliente} conexion={sesionDe} alCerrar={() => { setSesionDe(null); setVueltaCx((v) => v + 1); }} />
    </div>
  );
}

/** "+ Cuenta": cajón de 3 pasos (tipo, sesión o clave, nombre). La clave va al llavero por /v1/credenciales y no vuelve. */
function AltaCuenta({ abierto, cliente, hay, alCerrar, alListo }: { abierto: boolean; cliente: Cliente; hay: Cuenta[]; alCerrar(): void; alListo(): void }) {
  const [paso, setPaso] = useState(1);
  const [tipo, setTipo] = useState<Cuenta["tipo"] | null>(null);
  const [clave, setClave] = useState("");
  const [nombre, setNombre] = useState("");
  const [esperando, setEsperando] = useState(false);
  const [conSesion, setConSesion] = useState(false);
  const [idCodex, setIdCodex] = useState<string | null>(null);   // Codex: la cuenta se fija al iniciar sesión (su carpeta)
  // impeccable (crítica): "Continuar" recién con la sesión confirmada por el motor, no al tocar "Abrir navegador"
  useEffect(() => {
    if (!esperando || conSesion || idCodex) return;
    const r = setInterval(() => { cliente.sesionMotor().then((s) => { if (s.sesion !== "sin-sesion") { setConSesion(true); setEsperando(false); } }).catch(() => {}); }, 800);
    return () => clearInterval(r);
  }, [esperando, conSesion, cliente]);
  const [avisoVisto, setAvisoVisto] = useState(false);
  const [error, setError] = useState(false);
  useEffect(() => { if (abierto) { setPaso(1); setTipo(null); setClave(""); setNombre(""); setEsperando(false); setConSesion(false); setError(false); setIdCodex(null); } }, [abierto]);
  const idLibre = (texto: string) => {
    const base = texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 28) || "cuenta";
    let id = base, i = 2;
    while (hay.some((c) => c.id === id)) id = `${base}-${i++}`;
    return id;
  };
  const T = TIPOS.find((x) => x.tipo === tipo);
  const motor = tipo === "chatgpt" || tipo === "clave-openai" ? "codex" : "claude";
  // el aviso de condiciones, una sola vez: al sumar la segunda suscripción de un mismo proveedor (DISENO 4.10)
  const segunda = !!tipo && !T?.clave && hay.some((c) => c.suscripcion && c.motor === motor);
  const bloqueado = paso === 1 ? !tipo || (segunda && !avisoVisto) : paso === 2 ? (T?.clave ? clave.trim().length < 20 : !conSesion) : !nombre.trim();

  async function seguir() {
    if (paso < 3) { setPaso(paso + 1); if (paso === 2 && !nombre) setNombre(T?.texto ?? ""); return; }
    setError(false);
    const id = idCodex ?? idLibre(nombre);
    try {
      const p = await cliente.sumarCuenta({ id, tipo: tipo!, etiqueta: nombre });
      await cliente.aprobar(p.plan.huella);
      if (T?.clave && (tipo === "clave-anthropic" || tipo === "clave-openai")) { await cliente.guardarCredencial({ tipo, cuenta: id, valor: clave.trim() }); }
      setClave("");
      alListo();
    } catch { setError(true); }
  }

  return (
    <Cajon abierto={abierto} alCerrar={alCerrar} titulo={C.alta.agregar}
      cabeceraFin={<span className="pasos-cuenta" role="img" aria-label={t(C.pasoDe, { n: paso })}><i className="hecho" /><i className={paso > 1 ? "hecho" : undefined} /><i className={paso > 2 ? "hecho" : undefined} /></span>}
      pie={<><span className="estado-pie" />{paso > 1 && <Boton onClick={() => setPaso(paso - 1)}>{es.asistente.atras}</Boton>}
        <Boton variante="principal" disabled={bloqueado} onClick={() => void seguir()}>{paso === 3 ? C.alta.agregar : es.asistente.pasos[1].accion}</Boton></>}>
      {error && <div className="aviso-error" role="alert"><i className="punto" aria-hidden="true" /><p>{es.errores.guardar}</p></div>}
      {paso === 1 && (
        <div className="campo">
          <span className="etiqueta" id="et-tipo-c">{C.alta.tipo}</span>
          <div className="radio-lista" role="radiogroup" aria-labelledby="et-tipo-c">
            {TIPOS.map((x) => (
              <button key={x.tipo} type="button" className="opcion" role="radio" aria-checked={tipo === x.tipo} disabled={x.pronto} aria-disabled={x.pronto || undefined} onClick={() => setTipo(x.tipo)}>
                {x.texto}{x.pronto && <span className="marca-tipo">{C.tarjeta.pronto}</span>}
              </button>
            ))}
          </div>
          {segunda && !avisoVisto && (
            <div className="aviso-condiciones" role="note">
              <p>{C.condiciones.texto}</p>
              <div className="botonera"><button type="button" className="enlace" onClick={() => irA("proveedores")}>{C.condiciones.enlace}</button><Boton chico onClick={() => setAvisoVisto(true)}>{C.condiciones.entendido}</Boton></div>
            </div>
          )}
        </div>
      )}
      {paso === 2 && (T?.clave ? (
        <div className="campo">
          <label htmlFor="c-clave">{C.alta.pegaClave}</label>
          <input id="c-clave" className="entrada mono" type="password" autoComplete="off" spellCheck={false} maxLength={300} value={clave} data-foco-inicial onChange={(e) => setClave(e.target.value)} />
          <span className="apoyo">{C.alta.llavero}</span>
        </div>
      ) : (
        <div className="campo">
          <span className="etiqueta">{C.alta.sesion}</span>
          {tipo === "chatgpt" ? (idCodex ? <CodigoCodex cliente={cliente} cuenta={idCodex} alListo={() => setConSesion(true)} alError={() => setError(true)} />
            : <div><Boton onClick={() => setIdCodex(idLibre(T?.texto ?? "chatgpt"))}>{es.asistente.pasos[4].accion}</Boton></div>) : <>
          <div><Boton onClick={() => { setEsperando(true); void cliente.iniciarSesion().catch(() => setError(true)); }}>{es.asistente.pasos[4].accion}</Boton></div>
          {esperando && <span className="apoyo" role="status">{es.asistente.paso5.espera}</span>}
          {conSesion && <span className="nota" role="status"><i className="punto ok" aria-hidden="true" />{es.extra.listo}</span>}
          </>}
        </div>
      ))}
      {paso === 3 && (
        <div className="campo">
          <label htmlFor="c-nombre">{C.alta.nombre}</label>
          <input id="c-nombre" className="entrada" maxLength={40} value={nombre} data-foco-inicial onChange={(e) => setNombre(e.target.value)} />
        </div>
      )}
    </Cajon>
  );
}
