# eco-nucleo, de AgentesNexo

El núcleo del equipo de agentes de AgentesNexo: el motor que usan **NexOS** y la **app de escritorio** para que varios
agentes de IA trabajen juntos para una persona o una empresa, cada uno con su rol, su memoria y sus permisos, con un
cerebro común y con la persona aprobando lo que importa.

## Qué trae
- **El núcleo** (`nucleo/`, Python sin dependencias): los agentes (un coordinador, agentes por área y un revisor), los
  mensajes entre ellos, la memoria de cada uno y el cerebro común con buscador, el relevo entre motores (Claude, Codex y
  un modelo local), las tareas programadas, el circuito de permisos y una API local con su servidor MCP.
- **La app de escritorio** (`app/`, React y Tauri): la ventana para ver y ordenar el equipo, las cuentas, las aprobaciones,
  la memoria, las capacidades y el historial de conversaciones.
- **El anfitrión** (`anfitrion/`, Rust): mantiene viva la sesión de cada agente.

Nada cambia sin que la persona lo apruebe: cada cambio se muestra antes como un plan y se puede deshacer. En NexOS, el sí
se da en la isla y el núcleo lo verifica.

## Cómo se usa
- **En NexOS** viene instalado: el sistema arranca el núcleo y la app se abre desde la isla. No hace falta ningún comando.
- **Con la app de escritorio**, la app trae el núcleo y su asistente de instalación arma el equipo paso a paso: el motor,
  las cuentas, los agentes y sus canales.
- **Para instalarlo sin la app** (por ejemplo, en un equipo de una empresa), ver [nucleo/LEEME.md](nucleo/LEEME.md) y las
  instrucciones del instalador en [nucleo/INSTALAR.md](nucleo/INSTALAR.md).

## Cómo se prueba
```
cd nucleo
python3 -m unittest discover -s pruebas/unitarias
python3 pruebas/instalacion/prueba_punta_a_punta.py
```
Las dos corren sin gastar uso de ningún modelo. La app tiene las suyas en `app/`: `npm test` y `npm run e2e`.

## Licencia
Apache-2.0: ver [LICENSE](LICENSE) y [NOTICE](NOTICE). La app usa GSAP, que tiene su propia licencia (no libre) y no está
cubierto por la Apache-2.0: el texto está en [TERCEROS.md](TERCEROS.md). Las licencias de los programas que usa el núcleo
están en [nucleo/LICENCIAS-TERCEROS.md](nucleo/LICENCIAS-TERCEROS.md).
