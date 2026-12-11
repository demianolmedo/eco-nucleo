interface Props { activo: boolean; alCambiar: (v: boolean) => void; nombre: string; deshabilitado?: boolean; id?: string }

/** Interruptor con role="switch" y su nombre (DISENO 6). */
export function Interruptor({ activo, alCambiar, nombre, deshabilitado, id }: Props) {
  return (
    <button
      type="button" role="switch" id={id} className="interruptor" aria-checked={activo} aria-label={nombre}
      aria-disabled={deshabilitado || undefined} onClick={() => { if (!deshabilitado) alCambiar(!activo); }}
    />
  );
}
