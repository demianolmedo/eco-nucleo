/** El motor de la skill espera GSAP en `window.gsap`: este módulo se importa ANTES que el motor. */
import { gsap } from "gsap";
window.gsap = gsap;
export { gsap };
