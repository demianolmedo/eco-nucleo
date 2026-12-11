/**
 * Capacidades (NexOS, sección 4c de la spec del ecosistema isla y app).
 *
 * Por programa ("todo es un ecosistema junto"): un renglón por programa (Blender,
 * Firefox, LibreOffice...) que al abrirlo muestra lo que TIENE (la app, su skill y su conector instalados, con su estado,
 * "La usan" y "Dar a…"), lo que PUEDE TENER (lo del catálogo para ese programa, con "Instalar", que no instala: abre la
 * tarjeta de la isla, que sigue pidiendo el sí) o "Nada conocido", y qué pueden hacer los agentes con él, en palabras y
 * solo con lo comprobado. Aparte, las Generales (lo que no es de un programa y las de fábrica) y Para instalar. Cada lista
 * con la regla de listados (TablaPaginada: paginación, buscador, filtros, orden y los estados vacío, cargando y error).
 *
 * C1: si el archivo de la isla falta, está viejo o es de otra versión, lo dice arriba y quedan solo las de fábrica.
 * C4: dar y quitar lo hace solo el dueño (cada cambio es un plan que se aprueba con su llave y queda en la auditoría).
 * Solo aparece con isla (la app de escritorio no la tiene).
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import type { Cliente } from "../api/cliente";
import { nombreVisible } from "../api/doble";
import type { AgenteDeCapacidad, Capacidad, Forma, IslaCapacidades, ParamsListado, ProgramaCapacidad } from "../api/esquemas";
import { Boton } from "../componentes/Boton";
import { Cajon } from "../componentes/Cajon";
import { Dialogo } from "../componentes/Dialogo";
import { useFranja } from "../componentes/Franja";
import { Interruptor } from "../componentes/Interruptor";
import { TablaPaginada, type Columna } from "../componentes/TablaPaginada";
import { useDarCapacidad } from "./capacidades/dar";
import { CajonInstalar, useSolicitud, type NivelHerramienta, type PedidoInstalar, type Solicitar } from "./capacidades/instalar";
import { es, miles, t } from "../textos/es";

const K = es.capacidades;
const P = K.programa;
const PUNTO: Record<Capacidad["estado"], string> = { prendida: "ok", apagada: "apagado", disponible: "", con_problemas: "error" };
export function textoUsan(c: Pick<Capacidad, "para" | "estado" | "revisar">): string {
  if (c.revisar) return K.revisar.nadie;     // una skill de afuera sin aceptar: no la usa nadie
  // apagada en la isla: no la usa nadie aunque tenga agentes asignados (vuelven a tenerla al prenderla)
  if (c.estado === "disponible") return K.usan.nadie;
  if (c.estado === "apagada") return K.usan.apagada;
  if (c.para === "todos") return K.usan.todos;
  if (c.para.length === 0) return K.usan.nadie;
  return c.para.length === 1 ? t(K.usan.uno, { agente: nombreVisible(c.para[0]) }) : t(K.usan.varios, { n: c.para.length });
}
/** Qué pueden hacer los agentes con un programa, en palabras. Solo se afirma lo comprobado: "sin probar" lo dice. */
export function textoForma(f: Forma): string {
  if (f.via === "pantalla") {
    const base = P.formas[f.estado as keyof typeof P.formas] as string;
    return f.control === "apagado" && ["comprobado", "sin_probar", "no_anda"].includes(f.estado) ? `${base} ${P.formas.controlApagado}` : base;
  }
  if (f.via === "extra") return P.nadaConocido;
  return P.formas[f.via][f.estado as "prendida" | "apagada" | "con_problemas" | "disponible"];
}
/** La versión corta, para la columna de la lista (solo lo que se puede hacer). */
export function textoFormasCorto(fs: Forma[]): string {
  const C = K.programas.corto;
  const res: string[] = [];
  for (const f of fs) {
    if (f.via === "pantalla" && (f.estado === "comprobado" || f.estado === "sin_probar" || f.estado === "no_anda")) res.push(C[f.estado]);
    else if ((f.via === "skill" || f.via === "conector") && f.estado === "prendida") res.push(C[f.via]);
    else if (f.via === "extra") res.push(C.nada);
  }
  return res.join(" · ");
}
const opciones = <T extends string>(o: Record<T, string>) => (Object.keys(o) as T[]).map((valor) => ({ valor, texto: o[valor] }));
const TIPOS_PARTE = { app: K.tipos.app, skill: K.tipos.skill, conector: K.tipos.conector };
const puedeDarse = (c: Capacidad) => c.tipo !== "fabrica" && !c.fija && c.nivel !== "otro_programa" && c.estado === "prendida" && !c.revisar;


/** Fase I1: aceptar una skill de afuera (o sus cambios). Siempre con la pregunta, que dice qué es. */
function useAceptar(cliente: Cliente, alListo: () => void) {
  const franja = useFranja();
  const [pregunta, setPregunta] = useState<Capacidad | null>(null);
  const [ocupado, setOcupado] = useState<string | null>(null);
  const hacer = useCallback(async (c: Capacidad) => {
    setOcupado(c.id);
    try {
      await cliente.aceptarCapacidad(c.id);
      franja({ texto: t(K.revisar.aceptada, { capacidad: c.nombre }) });
      alListo();
    } catch { franja({ texto: es.errores.guardar }); } finally { setOcupado(null); }
  }, [cliente, franja, alListo]);
  return {
    pedir: (c: Capacidad) => setPregunta(c), ocupado,
    dialogo: (
      <Dialogo abierto={!!pregunta} texto={pregunta ? t(pregunta.revisar === "cambio" ? K.revisar.preguntaCambio : K.revisar.pregunta, { capacidad: pregunta.nombre }) : ""}
        si={K.revisar.si} no={K.revisar.no} alCancelar={() => setPregunta(null)} alAceptar={() => { const c = pregunta!; setPregunta(null); void hacer(c); }} />
    ),
  };
}
type Aceptar = ReturnType<typeof useAceptar>;

/** Las marcas de una capacidad de la isla: tipo, "Pide tu OK" (del catálogo o una skill de afuera), "Agregada por fuera". */
function Marcas({ c }: { c: Capacidad }) {
  return (
    <>
      <span className="marca-tipo">{K.tipos[c.tipo]}</span>
      {c.revisar && <span className="marca-tipo propuesta">{K.revisar[c.revisar]}</span>}
      {!c.revisar && c.pide_ok && c.estado === "disponible" && <span className="marca-tipo propuesta">{K.marcas.pideOk}</span>}
      {c.instalada_por === "por_fuera" && <span className="marca-tipo">{K.revisar.porFuera}</span>}
    </>
  );
}

function CeldaPrograma({ f, alVer }: { f: ProgramaCapacidad; alVer(): void }) {
  return (
    <div className="capacidad">
      <span className="linea">
        <button type="button" className="enlace titulo-fila" onClick={alVer} aria-label={t(K.programas.verDe, { programa: f.nombre })}>{f.nombre}</button>
      </span>
      <span className="sub">{f.origen === "sistema" ? K.programas.origen.sistema : f.de ?? K.programas.origen[f.origen]}</span>
    </div>
  );
}

export function Capacidades({ cliente }: { cliente: Cliente }) {
  const [isla, setIsla] = useState<IslaCapacidades | null>(null);
  const [vuelta, setVuelta] = useState(0);
  const franja = useFranja();
  const [quien, setQuien] = useState<Capacidad | null>(null);
  const [elegido, setAbierto] = useState<ProgramaCapacidad | null>(null);
  const [volver, setVolver] = useState<ProgramaCapacidad | null>(null);
  const [alDia, setAlDia] = useState<ProgramaCapacidad[]>([]);
  // una capacidad general abierta (sin programa): su renglón con prender, apagar, quitar y el permiso por herramienta
  const [capId, setCapId] = useState<string | null>(null);
  const [generalesAlDia, setGeneralesAlDia] = useState<Capacidad[]>([]);
  const capAbierta = capId ? generalesAlDia.find((c) => c.id === capId && c.estado !== "disponible") ?? null : null;   // quitada: se cierra
  const alCambio = useCallback(() => setVuelta((v) => v + 1), []);
  const sol = useSolicitud(cliente, alCambio);
  const [aInstalar, setAInstalar] = useState<PedidoInstalar | null>(null);
  const acc: Acciones = useMemo(() => ({ sol, instalar: (p: PedidoInstalar) => { setAbierto(null); setAInstalar(p); } }), [sol]);
  const acep = useAceptar(cliente, alCambio);
  // fase I1: al abrir la sección, el panel vuelve a mirar el sistema (lo agregado por fuera aparece sin esperar)
  useEffect(() => {
    let r: ReturnType<typeof setTimeout> | undefined;
    cliente.refrescarCapacidades().then((x) => { if (x.pedido) r = setTimeout(alCambio, 4000); }).catch(() => {});
    return () => clearTimeout(r);
  }, [cliente, alCambio]);
  // el cajón del programa muestra la fila al día (después de dar, quitar o instalar), si sigue en alguna de las listas
  const alCargarProgramas = useCallback((r: { items: ProgramaCapacidad[] }) => {
    setAlDia((xs) => [...r.items, ...xs.filter((x) => !r.items.some((y) => y.id === x.id))].slice(0, 200));
  }, []);
  const abierto = elegido ? alDia.find((x) => x.id === elegido.id) ?? elegido : null;

  const cargarProgramas = useCallback((p: ParamsListado) => cliente.listar("programas", { ...p, filtros: { ...p.filtros, grupo: "programa" } }), [cliente]);
  const cargarParaInstalar = useCallback((p: ParamsListado) => cliente.listar("programas", { ...p, filtros: { ...p.filtros, grupo: "para_instalar" } }), [cliente]);
  const cargarGenerales = useCallback((p: ParamsListado) => cliente.listar("capacidades", { ...p, filtros: { ...p.filtros, grupo: "general" } }), [cliente]);

  const colProgramas: Columna<ProgramaCapacidad>[] = useMemo(() => [
    { id: "nombre", titulo: K.programas.columnas.programa, principal: true, csv: (f) => f.nombre, celda: (f) => <CeldaPrograma f={f} alVer={() => setAbierto(f)} /> },
    { id: "tiene", titulo: K.programas.columnas.tiene, ordena: false, csv: (f) => f.tiene_tipos.join(", "),
      celda: (f) => (
        <span className="marcas-programa">
          {f.tiene_tipos.map((x) => <span key={x} className="marca-tipo">{K.tipos[x]}</span>)}
          {f.puede_sumar === "si" && <span className="marca-tipo propuesta">{t(K.programas.suma, { que: f.partes.filter((c) => c.estado === "disponible").map((c) => K.tipos[c.tipo]).join(", ") })}</span>}
        </span>
      ) },
    { id: "hacer", titulo: K.programas.columnas.hacer, ordena: false, csv: (f) => f.formas.map(textoForma).join(" "),
      celda: (f) => <span className="hacer-corto">{textoFormasCorto(f.formas)}</span> },
    { id: "estado", titulo: K.programas.columnas.estado, csv: (f) => K.estados[f.estado],
      celda: (f) => <span className="estado">{PUNTO[f.estado] && <i className={"punto " + PUNTO[f.estado]} aria-hidden="true" />}{K.estados[f.estado]}</span> },
    { id: "ver", titulo: "", ordena: false, der: true, arriba: true,
      celda: (f) => <Boton chico onClick={() => setAbierto(f)} aria-label={t(K.programas.verDe, { programa: f.nombre })}>{K.programas.ver}</Boton> },
  ], []);

  const colParaInstalar: Columna<ProgramaCapacidad>[] = useMemo(() => [
    { id: "nombre", titulo: K.programas.columnas.programa, principal: true, csv: (f) => f.nombre,
      celda: (f) => (
        <div className="capacidad">
          <span className="linea"><span className="titulo-fila">{f.nombre}</span>{f.partes.some((c) => c.pide_ok) && <span className="marca-tipo propuesta">{K.marcas.pideOk}</span>}
            {f.partes.some((c) => c.no_ofrecer) && <span className="marca-tipo">{K.marcas.noOfrecer}</span>}</span>
          {f.partes[0]?.puede.length ? <span className="sub">{f.partes[0].puede.join(". ")}</span> : null}
        </div>
      ) },
    { id: "trae", titulo: K.paraInstalar.trae, ordena: false, csv: (f) => f.tipos.join(", "),
      celda: (f) => <span className="marcas-programa">{f.tipos.map((x) => <span key={x} className="marca-tipo">{K.tipos[x]}</span>)}</span> },
    { id: "nivel", titulo: K.columnas.nivel, ordena: false, csv: (f) => K.niveles[f.partes[0].nivel],
      celda: (f) => <><span>{K.niveles[f.partes[0].nivel]}</span>{f.de && <span className="sub">{f.de}</span>}</> },
    { id: "peso", titulo: K.columnas.version, ordena: false, der: true, csv: (f) => f.partes[0].version ?? "",
      celda: (f) => {
        const peso = f.partes.reduce((n, c) => n + (c.peso_mb ?? 0), 0);
        return <span className="cifra">{f.partes[0].version ?? <span className="apoyo">{K.version.sinDato}</span>}{peso > 0 && <span className="sub">{t(K.peso, { n: miles(Math.round(peso)) })}</span>}</span>;
      } },
    { id: "accion", titulo: "", ordena: false, der: true, arriba: true,
      celda: (f) => (
        <span className="acciones-fila">
          {f.partes.some((c) => c.no_ofrecer) && <Boton chico variante="fantasma" aria-label={`${K.marcas.volverOfrecer}: ${f.nombre}`}
            onClick={() => void Promise.all(f.partes.filter((c) => c.no_ofrecer).map((c) => cliente.volverAOfrecer(c.id)))
              .then(() => { franja({ texto: t(K.marcas.vuelveOfrecer, { capacidad: f.nombre }) }); alCambio(); }).catch(() => franja({ texto: es.errores.guardar }))}>{K.marcas.volverOfrecer}</Boton>}
          <Boton chico onClick={() => acc.instalar({ titulo: f.nombre, partes: f.partes, programa: f.partes.length > 1 ? f.id : undefined })}
            aria-label={t(P.instalarDe, { capacidad: f.nombre })}>{P.instalar}</Boton>
        </span>
      ) },
  ], [acc, cliente, franja, alCambio]);

  const colGenerales: Columna<Capacidad>[] = useMemo(() => [
    { id: "nombre", titulo: K.columnas.capacidad, principal: true, csv: (c) => c.nombre,
      celda: (c) => (
        <div className="capacidad">
          <span className="linea">
            <span className="titulo-fila">{c.nombre}</span>
            {c.tipo === "fabrica" ? <span className="marca-tipo">{K.tipos.fabrica}</span> : <Marcas c={c} />}
            {c.hay_actualizacion && c.version_nueva && <span className="marca-tipo">{t(K.marcas.actualizacion, { v: c.version_nueva })}</span>}
            {(c.avisos ?? []).map((a) => <span key={a} className="marca-tipo aviso-cap">{K.avisos[a]}</span>)}
          </span>
          {c.puede.length > 0 && <span className="sub">{c.puede.join(". ")}</span>}
        </div>
      ) },
    { id: "nivel", titulo: K.columnas.nivel, csv: (c) => K.niveles[c.nivel],
      celda: (c) => (
        <>
          <span>{K.niveles[c.nivel]}</span>
          {(c.fija || c.nivel === "otro_programa") && <span className="sub">{c.fija ? K.marcas.fija : K.marcas.soloSeMuestra}</span>}
        </>
      ) },
    { id: "estado", titulo: K.columnas.estado, csv: (c) => K.estados[c.estado],
      celda: (c) => <span className="estado">{PUNTO[c.estado] && <i className={"punto " + PUNTO[c.estado]} aria-hidden="true" />}{K.estados[c.estado]}</span> },
    { id: "usan", titulo: K.columnas.usan, ordena: false, csv: (c) => textoUsan(c),
      celda: (c) => (
        <div className="usan">
          <span className={c.estado === "disponible" || c.estado === "apagada" || (c.para !== "todos" && !c.para.length) ? "apoyo" : undefined}>{textoUsan(c)}</span>
          {c.tipo === "fabrica" ? <span className="sub">{K.usan.enFicha}</span>
            : c.revisar === "sin_huella" ? <span className="sub">{K.revisar.sinHuella}</span>
            : c.revisar ? <Boton chico onClick={() => acep.pedir(c)} disabled={acep.ocupado === c.id} aria-label={t(K.revisar.aceptarDe, { capacidad: c.nombre })}>{K.revisar.aceptar}</Boton>
            : puedeDarse(c) && <Boton chico onClick={() => setQuien(c)} aria-label={`${K.dar.accion} ${c.nombre}`}>{K.dar.accion}</Boton>}
        </div>
      ) },
    { id: "version", titulo: K.columnas.version, ordena: false, der: true, csv: (c) => c.version ?? "",
      celda: (c) => <span className="cifra">{c.version ?? <span className="apoyo">{c.tipo === "fabrica" ? K.version.nucleo : K.version.sinDato}</span>}</span> },
    { id: "ver", titulo: "", ordena: false, der: true, arriba: true,
      celda: (c) => c.tipo !== "fabrica" && c.nivel !== "otro_programa" && c.estado !== "disponible"
        && <Boton chico onClick={() => setCapId(c.id)} aria-label={t(K.programas.verDe, { programa: c.nombre })}>{K.programas.ver}</Boton> },
  ], [acep]);

  return (
    <div className="cascaron capacidades">
      <div className="capacidades-cabeza">
        <p className="apoyo">{K.explica}</p>
        <div className="caja-aviso" role="note"><i className="punto" aria-hidden="true" /><p>{K.soloIsla}</p></div>
        {isla && isla.estado !== "ok" && (
          <div className="caja-aviso atencion" role="status" data-isla={isla.estado}>
            <i className="punto" aria-hidden="true" />
            <p><b>{isla.estado === "version_distinta" ? K.version.titulo : K.sinDatos.titulo}.</b> {isla.estado === "version_distinta" ? K.version.texto : K.sinDatos.texto}</p>
          </div>
        )}
        {isla?.estado === "ok" && isla.descartadas > 0 && <p className="apoyo" role="status">{isla.descartadas === 1 ? K.descartadaUna : t(K.descartadas, { n: isla.descartadas })}</p>}
      </div>

      <section className="grupo-capacidades" aria-labelledby="et-programas">
        <h2 className="titulo-seccion" id="et-programas">{K.programas.titulo}</h2>
        <TablaPaginada<ProgramaCapacidad> clave="pg" titulo={K.programas.titulo} columnas={colProgramas} cargar={cargarProgramas} idDe={(f) => f.id} vuelta={vuelta}
          ordenInicial="nombre:asc" placeholder={K.programas.buscar} alCargar={(r) => { setIsla(r.isla ?? null); alCargarProgramas(r); }}
          exportar={{ archivo: "programas" }}
          filtros={[
            { id: "tipos", tipo: "chips", contar: true, titulo: K.programas.filtros.tipos, opciones: opciones(TIPOS_PARTE) },
            { id: "estado", tipo: "chips", contar: true, titulo: K.columnas.estado, opciones: opciones({ prendida: K.estados.prendida, apagada: K.estados.apagada, con_problemas: K.estados.con_problemas }) },
            { id: "puede_sumar", tipo: "chips", contar: true, titulo: K.programas.filtros.puedeSumar, opciones: [{ valor: "si", texto: K.programas.puedeSumar.si }] },
            { id: "extra", tipo: "select", titulo: K.programas.filtros.extra, opciones: opciones(K.programas.extra) },
            { id: "origen", tipo: "select", titulo: K.programas.filtros.origen, opciones: opciones({ sistema: K.programas.origen.sistema, catalogo: K.programas.origen.catalogo, por_fuera: K.programas.origen.por_fuera }) },
          ]}
          vacio={{ titulo: K.programas.vacio }} />
      </section>

      <section className="grupo-capacidades" aria-labelledby="et-generales">
        <h2 className="titulo-seccion" id="et-generales">{K.generales.titulo}</h2>
        <p className="apoyo">{K.generales.explica}</p>
        <TablaPaginada<Capacidad> clave="cp" titulo={K.generales.titulo} columnas={colGenerales} cargar={cargarGenerales} idDe={(c) => c.id} vuelta={vuelta}
          ordenInicial="nombre:asc" placeholder={K.generales.buscar} exportar={{ archivo: "capacidades-generales" }}
          alCargar={(r) => setGeneralesAlDia((xs) => [...r.items, ...xs.filter((x) => !r.items.some((y) => y.id === x.id))].slice(0, 200))}
          filtros={[
            { id: "tipo", tipo: "chips", contar: true, titulo: K.columnas.tipo, opciones: opciones({ skill: K.tipos.skill, conector: K.tipos.conector, fabrica: K.tipos.fabrica }) },
            { id: "estado", tipo: "chips", contar: true, titulo: K.columnas.estado, opciones: opciones({ prendida: K.estados.prendida, apagada: K.estados.apagada, con_problemas: K.estados.con_problemas }) },
            { id: "revisar", tipo: "chips", contar: true, titulo: K.revisar.nueva, opciones: [{ valor: "nueva", texto: K.revisar.nueva }, { valor: "cambio", texto: K.revisar.cambio }, { valor: "sin_huella", texto: K.revisar.sin_huella }] },
            { id: "nivel", tipo: "select", titulo: K.columnas.nivel, opciones: opciones(K.niveles) },
          ]}
          vacio={{ titulo: K.vacio }} />
      </section>

      <section className="grupo-capacidades" aria-labelledby="et-para-instalar">
        <h2 className="titulo-seccion" id="et-para-instalar">{K.paraInstalar.titulo}</h2>
        <p className="apoyo">{K.paraInstalar.explica}</p>
        <TablaPaginada<ProgramaCapacidad> clave="pi" titulo={K.paraInstalar.titulo} columnas={colParaInstalar} cargar={cargarParaInstalar} idDe={(f) => f.id} vuelta={vuelta}
          ordenInicial="nombre:asc" placeholder={K.paraInstalar.buscar} alCargar={alCargarProgramas}
          filtros={[{ id: "tipos", tipo: "chips", contar: true, titulo: K.programas.filtros.tipos, opciones: opciones(TIPOS_PARTE) }]}
          vacio={{ titulo: K.paraInstalar.vacio }} />
      </section>

      {acep.dialogo}
      <CajonInstalar cliente={cliente} pedido={aInstalar} alCerrar={() => setAInstalar(null)} solicitar={sol} />
      <Cajon abierto={!!capAbierta} alCerrar={() => setCapId(null)} titulo={capAbierta?.nombre ?? ""}
        pie={<><span className="estado-pie" /><Boton onClick={() => setCapId(null)}>{es.extra.cerrar}</Boton></>}>
        {capAbierta && (
          <div className="programa-detalle">
            <ul className="partes"><Parte c={capAbierta} acc={acc} aceptar={acep} alDar={(c) => { setCapId(null); setQuien(c); }} /></ul>
          </div>
        )}
      </Cajon>
      <CajonPrograma f={abierto} alCerrar={() => setAbierto(null)} acc={acc} aceptar={acep}
        alDar={(c) => { setVolver(abierto); setAbierto(null); setQuien(c); }} />
      <QuienUsa cliente={cliente} cap={quien} alCerrar={() => { setQuien(null); if (volver) { setAbierto(volver); setVolver(null); } }} alCambio={alCambio} />
    </div>
  );
}

/** Un programa abierto: qué pueden hacer los agentes, lo que tiene y lo que puede tener (o "Nada conocido"). */
type Acciones = { sol: Solicitar; instalar(p: PedidoInstalar): void };
// se quita lo que instaló NexOS, o una skill propia (puesta a mano o creada por la persona: por_fuera con se_quita)
const sePuedeQuitar = (c: Capacidad) => c.estado !== "disponible" && !c.fija && (c.instalada_por === "nexos" || (c.tipo === "skill" && c.instalada_por === "por_fuera"))
  && c.se_quita === true && c.nivel !== "sistema" && c.nivel !== "otro_programa";
const sePrendeApaga = (c: Capacidad) => (c.tipo === "conector" || c.tipo === "skill") && !c.fija && c.nivel !== "otro_programa" && !c.revisar && (c.estado === "prendida" || c.estado === "apagada");

function CajonPrograma({ f, alCerrar, alDar, acc, aceptar }: { f: ProgramaCapacidad | null; alCerrar(): void; alDar(c: Capacidad): void; acc: Acciones; aceptar: Aceptar }) {
  const tiene = f?.partes.filter((c) => c.estado !== "disponible") ?? [];
  const puede = f?.partes.filter((c) => c.estado === "disponible") ?? [];
  const nada = !!f && !f.partes.some((c) => c.tipo === "skill" || c.tipo === "conector");
  return (
    <Cajon abierto={!!f} alCerrar={alCerrar} titulo={f?.nombre ?? ""} pie={<><span className="estado-pie" /><Boton onClick={alCerrar}>{es.extra.cerrar}</Boton></>}>
      {f && (
        <div className="programa-detalle">
          <p className="apoyo">{f.origen === "sistema" ? K.programas.origen.sistema : f.de ?? K.programas.origen[f.origen]}</p>
          <section aria-labelledby="et-prog-hacer">
            <h3 className="titulo-seccion" id="et-prog-hacer">{P.hacer}</h3>
            <ul className="formas">
              {f.formas.filter((x) => x.via !== "extra").map((x, i) => (
                <li key={i} data-via={x.via} data-estado={x.estado}>
                  <i className={"punto " + (x.estado === "comprobado" || x.estado === "prendida" ? "ok" : x.estado === "no_anda" || x.estado.endsWith("problemas") ? "error" : "apagado")} aria-hidden="true" />
                  <span>{textoForma(x)}</span>
                </li>
              ))}
            </ul>
          </section>
          {tiene.length > 0 && (
            <section aria-labelledby="et-prog-tiene">
              <div className="cabeza-seccion">
                <h3 className="titulo-seccion" id="et-prog-tiene">{P.tiene}</h3>
                {tiene.length > 1 && tiene.every(sePuedeQuitar) && (
                  <Boton chico variante="fantasma" disabled={!!acc.sol.ocupado} onClick={() => acc.sol.pedir("quitar", tiene, f.id)}>{K.instalar.quitarPrograma}</Boton>
                )}
              </div>
              <ul className="partes">{tiene.map((c) => <Parte key={c.id} c={c} alDar={alDar} acc={acc} aceptar={aceptar} />)}</ul>
            </section>
          )}
          <section aria-labelledby="et-prog-puede">
            <h3 className="titulo-seccion" id="et-prog-puede">{P.puedeTener}</h3>
            {puede.length > 0 ? <ul className="partes">{puede.map((c) => <Parte key={c.id} c={c} alDar={alDar} acc={acc} aceptar={aceptar} />)}</ul>
              : <p className="apoyo nada-conocido">{nada ? `${P.nadaConocido} ${textoForma(f.formas.find((x) => x.via === "pantalla") ?? { via: "pantalla", estado: "sin_probar" })}` : P.nadaMas}</p>}
          </section>
        </div>
      )}
    </Cajon>
  );
}

function Parte({ c, alDar, acc, aceptar }: { c: Capacidad; alDar(c: Capacidad): void; acc: Acciones; aceptar: Aceptar }) {
  const ocupado = !!acc.sol.ocupado;
  return (
    <li className="parte" data-parte={c.id}>
      <div className="capacidad">
        <span className="linea">
          <span className="titulo-fila">{c.nombre}</span>
          <Marcas c={c} />
          {(c.avisos ?? []).map((a) => <span key={a} className="marca-tipo aviso-cap">{K.avisos[a]}</span>)}
        </span>
        {c.puede.length > 0 && <span className="sub">{c.puede.join(". ")}</span>}
        <span className="sub">{K.niveles[c.nivel]}{c.de && !(c.nivel === "nexos" && c.de === "NexOS") ? ` · ${c.de}` : ""}{c.fija ? ` · ${K.marcas.fija}` : ""}{c.instalada_por === "por_fuera" ? ` · ${K.revisar.quitaFuera}` : ""}</span>
      </div>
      <div className="parte-pie">
        <span className="estado">{PUNTO[c.estado] && <i className={"punto " + PUNTO[c.estado]} aria-hidden="true" />}{K.estados[c.estado]}</span>
        {c.estado !== "disponible" && <span className="apoyo">{t(P.usan, { quien: textoUsan(c) })}</span>}
        {c.estado === "disponible"
          ? <Boton chico onClick={() => acc.instalar({ titulo: c.nombre, partes: [c] })} aria-label={t(P.instalarDe, { capacidad: c.nombre })}>{P.instalar}</Boton>
          : c.revisar === "sin_huella" ? <span className="apoyo">{K.revisar.sinHuella}</span>
          : c.revisar ? <Boton chico onClick={() => aceptar.pedir(c)} disabled={aceptar.ocupado === c.id} aria-label={t(K.revisar.aceptarDe, { capacidad: c.nombre })}>{K.revisar.aceptar}</Boton>
          : puedeDarse(c) && <Boton chico onClick={() => alDar(c)} aria-label={`${K.dar.accion} ${c.nombre}`}>{K.dar.accion}</Boton>}
        {sePrendeApaga(c) && <Boton chico variante="fantasma" disabled={ocupado} onClick={() => acc.sol.pedir(c.estado === "prendida" ? "apagar" : "prender", [c])}
          aria-label={`${c.estado === "prendida" ? K.instalar.apagar : K.instalar.prender} ${c.nombre}`}>{c.estado === "prendida" ? K.instalar.apagar : K.instalar.prender}</Boton>}
        {sePuedeQuitar(c) && <Boton chico variante="fantasma" disabled={ocupado} onClick={() => acc.sol.pedir("quitar", [c])}
          aria-label={t(K.instalar.quitarDe, { capacidad: c.nombre })}>{K.instalar.quitar}</Boton>}
      </div>
      {c.tipo === "conector" && c.estado !== "disponible" && !!c.herramientas?.length && (
        <div className="herramientas-conector" data-herramientas={c.id}>
          <span className="sub">{K.instalar.permiso.explica}</span>
          <ul>
            {c.herramientas.map((h) => (
              <li key={h.nombre}>
                <span className="texto"><span className="nombre-herr">{h.nombre}</span>{h.importante && <span className="marca-tipo">{K.instalar.permiso.importante}</span>}<span className="sub">{h.que}</span></span>
                <select className="entrada chica" aria-label={t(K.instalar.permiso.de, { herramienta: h.nombre })} value={h.nivel ?? "importante"} disabled={ocupado}
                  onChange={(e) => acc.sol.permiso(c, h.nombre, e.target.value as NivelHerramienta)}>
                  {(["importante", "siempre", "apagada"] as const).map((n) => <option key={n} value={n}>{K.instalar.permiso.niveles[n]}</option>)}
                </select>
              </li>
            ))}
          </ul>
        </div>
      )}
    </li>
  );
}

/** "Dar a…": los agentes y si tienen la capacidad, con un interruptor por agente y "Para todos". Lista con la regla de
 * listados (GET /v1/capacidades/{id}/agentes: paginación, buscador, filtro "La tiene", orden y estados). */
function QuienUsa({ cliente, cap, alCerrar, alCambio }: { cliente: Cliente; cap: Capacidad | null; alCerrar(): void; alCambio(): void }) {
  const [vuelta, setVuelta] = useState(0);
  const [faltan, setFaltan] = useState(0);   // cuántos no la tienen (de la lista al día, no de la fila que abrió el cajón)
  const [paraTodos, setParaTodos] = useState<boolean | null>(null);   // "todos" (también los nuevos) o una lista elegida
  useEffect(() => { setFaltan(0); setParaTodos(null); }, [cap?.id]);
  const listo = useCallback(() => { setVuelta((v) => v + 1); alCambio(); }, [alCambio]);
  const d = useDarCapacidad(cliente, listo);
  const id = cap?.id ?? "";
  const cargar = useCallback((p: ParamsListado) => cliente.listar("agentes-capacidad", { ...p, filtros: { ...p.filtros, cap: id } }), [cliente, id]);
  const columnas: Columna<AgenteDeCapacidad>[] = useMemo(() => [
    { id: "nombre_visible", titulo: K.dar.columnas.agente, principal: true, celda: (a) => <span className="titulo-fila">{a.nombre_visible}</span> },
    { id: "tiene", titulo: K.dar.columnas.tiene, der: true,
      celda: (a) => cap && (
        <span className={"interruptor-cambio" + (d.esPendiente(cap.id, a.nombre) ? " pendiente" : "")}>
          <Interruptor activo={d.valor(cap.id, a.nombre, a.tiene === "si")} nombre={`${cap.nombre}: ${a.nombre_visible}`} deshabilitado={d.ocupado}
            alCambiar={(v) => d.pedir({ cap: cap.id, capNombre: cap.nombre, agente: a.nombre, agenteNombre: a.nombre_visible, dar: v, actual: a.tiene === "si" })} />
        </span>
      ) },
  ], [cap, d]);
  return (
    <Cajon abierto={!!cap} alCerrar={alCerrar} titulo={cap ? t(K.dar.titulo, { capacidad: cap.nombre }) : ""}
      pie={<>{d.barra ?? <span className="estado-pie" />}{cap && faltan > 0 && !d.esPendiente(cap.id, "*") && <Boton onClick={() => d.todos(cap.id, cap.nombre)} disabled={d.ocupado}>{K.dar.todos}</Boton>}<Boton onClick={alCerrar}>{es.extra.cerrar}</Boton></>}>
      {cap && (
        <div className="grupo-campos">
          <p className="apoyo">{cap.tipo === "conector" ? K.dar.regla.conector : K.dar.regla.resto} {K.dar.explica}</p>
          {/* lo que se dio uno por uno no pasa solo a "todos": un agente nuevo no lo recibe sin que se elija */}
          {faltan === 0 && paraTodos === false && !d.esPendiente(cap.id, "*") && (
            <div className="caja-aviso" role="note">
              <i className="punto" aria-hidden="true" />
              <p>{K.dar.cubreTodos}</p>
              <Boton chico onClick={() => d.todos(cap.id, cap.nombre)} disabled={d.ocupado}>{K.dar.todos}</Boton>
            </div>
          )}
          <TablaPaginada<AgenteDeCapacidad> key={id} clave="qu" titulo={t(K.dar.titulo, { capacidad: cap.nombre })} columnas={columnas} cargar={cargar}
            idDe={(a) => a.nombre} ordenInicial="nombre_visible:asc" placeholder={K.dar.buscar} vuelta={vuelta}
            alCargar={(r) => { setFaltan(r.conteos?.tiene?.no ?? 0); setParaTodos(r.capacidad ? r.capacidad.para === "todos" : null); }}
            filtros={[{ id: "tiene", tipo: "chips", contar: true, titulo: K.dar.columnas.tiene, opciones: [{ valor: "si", texto: K.dar.filtro.si }, { valor: "no", texto: K.dar.filtro.no }] }]}
            vacio={{ titulo: K.dar.vacio }} />
        </div>
      )}
    </Cajon>
  );
}
