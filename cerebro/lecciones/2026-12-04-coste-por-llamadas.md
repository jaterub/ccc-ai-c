---
titulo: El gasto de un agente lo decide el número de llamadas, no lo que lee
proyecto: CCC
departamento: "10"
etiquetas: [costes, tokens, cache, codex, claude-code, coordinador, finops]
fecha: 2026-12-04
revisar: 2027-03-04
---
# El gasto de un agente lo decide el número de llamadas, no lo que lee

**Qué pasó:** un encargo de una línea costó 6 llamadas al modelo y unos 160.000 tokens de entrada. Se midió el contenido de cada llamada con los registros de sesión de Codex y con `/context` de Claude Code, y se probaron palancas de configuración una a una.

**Qué aprendimos:**
- Cada llamada reenvía un bloque fijo (Codex ~19.000 tokens; Claude Code ~47.000 con todas sus herramientas). Cada lectura o comando exploratorio añade otra llamada completa.
- La caché cubre el 80–90 % de ese bloque. Una palanca que reduce tokens pero cambia el principio del paquete puede romper la caché y salir más cara: apagar varias funciones de Codex a la vez bajó la entrada un 20 % y la hizo 2,5 veces más cara.
- Palancas medidas que sí compensan: instrucciones sin «reconocimiento» previo ni `git fetch` en el sandbox (−49 % en un turno real); Codex con `--disable plugins` (−20–30 % por llamada, conserva la caché); Claude Code con `--tools` acotado a las herramientas de código (−57 %, caché intacta desde la segunda ejecución).
- Palancas descartadas: apagar multiagente o el MCP de control del ordenador por separado (no bajan), y todas juntas (rompen la caché).

**Qué hacer la próxima vez:**
- Medir antes de recortar: registro de sesión o `/context`, y dos ejecuciones seguidas para ver la caché.
- Dar al agente el contexto preparado («lee solo esto», rutas exactas) en vez de dejarle explorar.
- Mantener cortos y estables los archivos que se cargan en cada turno (`AGENTS.md`, `CLAUDE.md`, `CONTEXTO.md`).
