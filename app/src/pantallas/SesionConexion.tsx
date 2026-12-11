/**
 * NexOS: motores a pedido y login sin terminal (las cuentas son del panel). "Bajar" instala el motor por la puerta única
 * (tarjeta en la isla, lo instala el sistema) y "Iniciar sesión" pide el sí de la isla; después el panel corre el login del
 * motor en segundo plano y aquí se ve el enlace, el código de un solo uso o el campo para pegar el código. Nunca se abre
 * una terminal y el código que se pega solo pasa: no se guarda.
 */
import { useCallback, useEffect, useState } from "react";
import type { Cliente } from "../api/cliente";
import type { Motor, SesionConexion } from "../api/esquemas";
import { Boton } from "../componentes/Boton";
import { Cajon } from "../componentes/Cajon";
import { Campo } from "../componentes/Campo";
import { useFranja } from "../componentes/Franja";
import { es, t } from "../textos/es";

const S = es.sesionPanel;
const NOMBRE: Record<string, string> = { claude: "Claude Code", codex: "Codex" };

/** Los motores que el panel ofrece y todavía no están: "Bajar". */
export function MotoresAPedido({ cliente, alCambio }: { cliente: Cliente; alCambio(): void }) {
  const franja = useFranja();
  const [motores, setMotores] = useState<Motor[]>([]);
  const [ocupado, setOcupado] = useState<string | null>(null);
  const cargar = useCallback(() => { cliente.motoresTodos().then((ms) => setMotores(ms.filter((m) => m.capacidad && !m.instalado))).catch(() => {}); }, [cliente]);
  useEffect(cargar, [cargar]);
  if (!motores.length) return null;
  async function bajar(m: Motor) {
    setOcupado(m.id);
    try {
      await cliente.solicitarCapacidad({ accion: "instalar", capacidades: [m.capacidad!] });
      franja({ texto: t(S.bajado, { motor: NOMBRE[m.id] ?? m.id }) });
    } catch (e) {
      const x = String((e as Error).message);
      franja({ texto: x === "cancelado" ? es.capacidades.dar.cancelado : t(es.capacidades.instalar.fallo, { capacidad: NOMBRE[m.id] ?? m.id, motivo: x }) });
    } finally { setOcupado(null); cargar(); alCambio(); }
  }
  return (
    <section className="motores-a-pedido" aria-labelledby="et-motores" data-motores>
      <h2 className="titulo-seccion" id="et-motores">{S.motores}</h2>
      <p className="apoyo">{S.motoresExplica}</p>
      <ul className="lista-motores">
        {motores.map((m) => (
          <li key={m.id} className="tarjeta motor-a-pedido">
            <span className="texto"><b>{NOMBRE[m.id] ?? m.id}</b><span className="apoyo">{S.noEsta}{m.descarga_mb ? " · " + t(S.pesa, { n: Math.round(m.descarga_mb) }) : ""}</span></span>
            <Boton chico ocupado={ocupado === m.id} disabled={!!ocupado} aria-label={t(S.bajarDe, { motor: NOMBRE[m.id] ?? m.id })} onClick={() => void bajar(m)}>{S.bajar}</Boton>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** El cajón del inicio de sesión de una cuenta del panel. */
export function CajonSesion({ cliente, conexion, alCerrar }: { cliente: Cliente; conexion: { id: string; etiqueta: string } | null; alCerrar(): void }) {
  const [s, setS] = useState<SesionConexion | null>(null);
  const [isla, setIsla] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [codigo, setCodigo] = useState("");
  const [enviando, setEnviando] = useState(false);
  useEffect(() => {
    setS(null); setError(null); setCodigo("");
    if (!conexion) return;
    let vivo = true;
    setIsla(true);
    cliente.sesionConexion(conexion.id).then((x) => { if (vivo) setS(x); })
      .catch((e) => { if (vivo) setError(String((e as Error).message) === "cancelado" ? S.cancelada : t(S.fallo, { motivo: "" })); })
      .finally(() => { if (vivo) setIsla(false); });
    return () => { vivo = false; };
  }, [cliente, conexion]);
  const esperando = s?.estado === "esperando_navegador" || s?.estado === "esperando_codigo";
  useEffect(() => {
    if (!conexion || !esperando) return;
    const r = setInterval(() => { cliente.estadoSesionConexion(conexion.id).then(setS).catch(() => {}); }, 1500);
    return () => clearInterval(r);
  }, [cliente, conexion, esperando]);
  async function enviar() {
    if (!conexion) return;
    setEnviando(true);
    try { setS(await cliente.codigoSesionConexion(conexion.id, codigo)); setCodigo(""); }
    catch { setError(t(S.fallo, { motivo: "" })); }
    finally { setEnviando(false); }
  }
  const cerrar = () => { if (conexion && esperando) void cliente.cancelarSesionConexion(conexion.id).catch(() => {}); alCerrar(); };
  return (
    <Cajon abierto={!!conexion} alCerrar={cerrar} titulo={conexion ? t(S.titulo, { conexion: conexion.etiqueta }) : ""}
      pie={<><span className="estado-pie" /><Boton onClick={cerrar}>{esperando ? S.cancelar : S.cerrar}</Boton></>}>
      <div className="grupo-campos sesion-conexion" data-sesion>
        {isla && <p className="nota" role="status"><span className="ocupado" aria-hidden="true" />{S.esperandoIsla}</p>}
        {error && <p className="nota error" role="alert">{error}</p>}
        {s?.estado === "lista" && <p className="nota" role="status"><i className="punto ok" aria-hidden="true" />{S.lista}</p>}
        {s?.estado === "fallo" && <p className="nota error" role="alert">{t(S.fallo, { motivo: s.error ?? "" })}</p>}
        {s?.estado === "cancelada" && <p className="nota" role="status">{S.cancelada}</p>}
        {esperando && (
          <>
            <p>{S.abreEnlace}</p>
            {s?.enlace && <p><a className="boton principal" href={s.enlace} target="_blank" rel="noopener noreferrer">{S.abrir}</a></p>}
            {s?.codigo_usuario && <p>{S.codigoUsuario} <b className="cifra mono" data-codigo-usuario>{s.codigo_usuario}</b></p>}
            {s?.pide_codigo && (
              <div className="fila-codigo">
                <Campo etiqueta={S.pega} className="mono" autoComplete="off" spellCheck={false} maxLength={512} value={codigo} onChange={(ev) => setCodigo(ev.target.value)} />
                <Boton onClick={() => void enviar()} disabled={codigo.trim().length < 6} ocupado={enviando}>{es.extra.enviarCodigo}</Boton>
              </div>
            )}
            <p className="apoyo">{S.vence}</p>
          </>
        )}
      </div>
    </Cajon>
  );
}
