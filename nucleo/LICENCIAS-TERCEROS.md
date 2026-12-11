# Software de terceros

El paquete no incluye código de terceros. Usa estos programas, que cada empresa instala por su cuenta:

| Programa | Licencia | Para qué |
|---|---|---|
| Claude Code | De Anthropic; cada empresa lo usa con su propia cuenta y bajo sus condiciones | El agente |
| Plugin de Telegram para Claude Code (`telegram@claude-plugins-official`) | Apache-2.0 | El canal de cada agente; lo instala el instalador desde su fuente oficial |
| tmux | ISC | Mantiene viva cada sesión |
| bun | MIT | Lo necesita el plugin de Telegram |
| Python 3 | PSF | El lenguaje del kit (solo biblioteca estándar) |
| git | GPL-2.0 | Respaldo local de las memorias |
| SQLite | Dominio público | El buscador |
| OpenSSH (`ssh-keygen`) | BSD | Verifica la firma de cada versión |

Regla para versiones futuras: antes de agregar al kit una skill o un recurso de terceros se revisa su licencia. Lo que tenga una licencia no comercial no puede entrar en un producto que se vende.
