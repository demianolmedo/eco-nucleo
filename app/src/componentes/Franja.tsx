import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { es } from "../textos/es";
import { Boton } from "./Boton";

interface Aviso { texto: string; deshacer?: () => void }
const Ctx = createContext<(a: Aviso) => void>(() => {});

/** Franja discreta abajo con "Deshacer" durante 10 segundos (DISENO 4.2). Se anuncia con aria-live. */
export function ProveedorFranja({ children }: { children: ReactNode }) {
  const [aviso, setAviso] = useState<Aviso | null>(null);
  const [resta, setResta] = useState(10);
  const reloj = useRef<number | null>(null);
  const mostrar = useCallback((a: Aviso) => { setAviso(a); setResta(10); }, []);
  useEffect(() => {
    if (!aviso) return;
    reloj.current = window.setInterval(() => setResta((r) => { if (r <= 1) { setAviso(null); return 10; } return r - 1; }), 1000);
    return () => { if (reloj.current) clearInterval(reloj.current); };
  }, [aviso]);
  return (
    <Ctx.Provider value={mostrar}>
      {children}
      {createPortal(
        <div className={"franja" + (aviso ? " abierta" : "")} role="status" aria-live="polite">
          <span>{aviso?.texto}</span>
          {aviso?.deshacer && <><span className="resta num" aria-hidden="true">{resta}</span><Boton chico onClick={() => { aviso.deshacer!(); setAviso(null); }}>{es.equipo.deshacer.deshacer}</Boton></>}
        </div>,
        document.body,
      )}
    </Ctx.Provider>
  );
}
export const useFranja = () => useContext(Ctx);
