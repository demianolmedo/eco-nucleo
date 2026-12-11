---
name: guardar-handoff
description: Usar al terminar un bloque de trabajo, antes de limpiar el contexto, o cuando el sistema lo pide ("guarda tu handoff"). Reescribe handoff_latest.md completo con el formato fijo, sin acumular historia, y lo verifica con `eco handoff revisar`.
---

# Guardar el handoff

El handoff es lo único que vas a leer después de que se limpie tu contexto. Tiene que alcanzar para retomar sin preguntar.

## Cuándo usarla
- Al terminar un bloque de trabajo.
- Cuando llega el pedido del sistema de guardar el handoff (limpieza nocturna o actualización).
- Antes de un cambio largo de tema.

## Cuándo no
- Para guardar un aprendizaje duradero: eso es una memoria aparte.
- Para llevar un diario: el handoff no acumula historia.

## Pasos
1. Abre `handoff_latest.md` de tu memoria.
2. **Reescríbelo completo** (no agregues al final) con estas secciones, en este orden:
   - `## Hecho`: lo terminado en este bloque, en una línea cada cosa.
   - `## Pendiente`: cada pendiente con el archivo y el paso exacto que sigue.
   - `## Falla`: lo que no funciona o está bloqueado, y por qué.
   - `## Decisiones`: qué se decidió, quién lo decidió y cuándo.
   - `## Conversación en curso`: con quién estabas hablando y qué espera esa persona.
   - `## Archivos`: rutas de lo que tocaste.
3. Mantén el encabezado con `name`, `description` (una línea que resuma dónde quedó todo) y `type: handoff`.
4. Máximo 10 KB. Sin claves, tokens ni contraseñas.

## Cómo se verifica
Corre `eco handoff revisar`. Tiene que decir que tu handoff está bien. Si marca un problema, corrígelo y vuelve a correrlo.

## Errores conocidos
- Agregar un bloque nuevo debajo del anterior: el archivo crece y tapa lo importante. Siempre se reemplaza.
- Escribir "seguir con lo de ayer": sin archivo y paso exacto, no sirve.
