/** Vista "Lista" del equipo: la misma información que el mapa, para lectores de pantalla, movimiento reducido y ventana chica. Pagina (sin tope de agentes). */
import { useCallback, useMemo } from "react";
import type { Cliente } from "../api/cliente";
import type { AgenteEquipo, ParamsListado } from "../api/esquemas";
import { Boton } from "../componentes/Boton";
import { TablaPaginada, type Columna } from "../componentes/TablaPaginada";
import { es } from "../textos/es";
import { metaAgente, PUNTO_ESTADO, TEXTO_ESTADO } from "./Mapa";

interface Props { cliente: Cliente; vuelta: number; aPedido?: boolean; alAbrir(id: string): void; alMenu(id: string, b: HTMLButtonElement): void; alCrear(): void }

export function ListaEquipo({ cliente, vuelta, aPedido, alAbrir, alMenu, alCrear }: Props) {
  const cargar = useCallback((p: ParamsListado) => cliente.listar("agentes", p), [cliente, vuelta]); // eslint-disable-line react-hooks/exhaustive-deps
  const columnas: Columna<AgenteEquipo>[] = useMemo(() => [
    { id: "nombre_visible", titulo: es.equipo.identidad.nombre, principal: true, celda: (a) => <button type="button" className="enlace titulo-fila" onClick={() => alAbrir(a.nombre)}>{a.nombre_visible}</button> },
    { id: "estado", titulo: es.tareas.columnas.estado, celda: (a) => <span className="estado"><i className={"punto " + PUNTO_ESTADO[a.estado]} aria-hidden="true" />{TEXTO_ESTADO[a.estado]}</span> },
    { id: "funcion", titulo: es.equipo.rol.queHace, ordena: false, celda: (a) => a.funcion },
    { id: "meta", titulo: es.equipo.pestanas.canal, ordena: false, celda: (a) => <>{metaAgente(a)}{a.en_respaldo && <span className="marca-tipo">{es.cuentas.mapa}</span>}</> },
    { id: "acciones", titulo: es.extra.menuAgente, ordena: false, der: true, arriba: true, celda: (a) => <Boton variante="fantasma" soloIcono icono="puntos" aria-haspopup="menu" aria-label={es.extra.masAcciones + ": " + a.nombre_visible} onClick={(e) => alMenu(a.nombre, e.currentTarget)} /> },
  ], [alAbrir, alMenu]);
  // a pedido (NexOS) los estados son otros: listo y sin conexión en lugar de dormido, sin cupo y detenido
  const estados = (aPedido ? (["pide-permiso", "sin-conexion", "trabajando", "esperando", "listo", "pausa"] as const)
    : (["trabajando", "esperando", "pide-permiso", "dormido", "pausa", "sin-cupo", "detenido"] as const)).map((e) => ({ valor: e, texto: TEXTO_ESTADO[e] }));
  return (
    <TablaPaginada<AgenteEquipo> key={vuelta} clave="l" titulo={es.extra.agentes} columnas={columnas} cargar={cargar} idDe={(a) => a.nombre}
      ordenInicial="nombre_visible:asc" placeholder={es.equipo.acciones.buscar}
      filtros={[{ id: "estado", tipo: "chips", contar: true, titulo: es.tareas.columnas.estado, opciones: estados }]}
      vacio={{ titulo: es.equipo.vacio.titulo, accion: { texto: es.equipo.vacio.accion, alHacer: alCrear } }} />
  );
}
