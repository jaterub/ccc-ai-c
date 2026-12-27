# Panel de CCC

Una vista sobre lo que GitHub ya hace. El panel **no** tiene Kanban, ni base de datos, ni lógica propia del check: lee los checks, el tablero, los PR y las Actions de cada proyecto, y propone cambios de check por PR. La sincronización de cada repo hace el resto.

## Arrancar

**En Windows:** doble clic en `panel.bat`. Compila la app React, arranca el servidor y abre el navegador; es un solo programa y se apaga cerrando su ventana. Necesita Node.js y GitHub CLI (`gh`) con la sesión iniciada. Tras un `git pull`, cierra la ventana y vuelve a abrirlo.

**Que arranque solo:** doble clic en `arranque-automatico.bat`. Crea un archivo en la carpeta Inicio de tu usuario y el panel arranca, minimizado, al iniciar sesión en Windows. Se quita con `arranque-automatico.bat quitar`.

**A mano, en cualquier sistema:**

```powershell
cd <ruta>\CCC-AI
npm --prefix taller\panel\frontend ci
npm --prefix taller\panel\frontend run build
$env:GITHUB_TOKEN = "<token de grano fino>"
python taller\panel\panel.py
```

**Programar la interfaz:** con el panel abierto, ejecuta `npm --prefix taller\panel\frontend run dev` y abre `http://localhost:5173`. Vite enseña cada cambio al guardar y pide los datos al mismo motor.

Abre `http://127.0.0.1:8765`. Si la app no está compilada, la página explica cómo hacerlo. Solo escucha en tu máquina y rechaza (403) lo que no venga del propio panel o de la app React en el puerto 5173.

**Token de grano fino** (GitHub → Settings → Developer settings → Fine-grained tokens), con acceso a tus repos:
- Contents: lectura y escritura (crear la rama y el commit del check).
- Pull requests: lectura y escritura (abrir y fusionar).
- Actions, Checks, Issues y Metadata: lectura.
- Projects: lectura (el tablero). ⚠️ Sin verificar: si el tablero es de tu cuenta personal y el token de grano fino no lo lee, usa el mismo token que ya usa tu sincronización solo para leer.

Sin dependencias: solo Python 3.10+ y su biblioteca estándar.

## Entrar desde la tablet o el Mac

Apagado de serie. El panel sigue escuchando solo en el PC; Tailscale Serve lo ofrece a tus dispositivos por HTTPS. Para abrirlo:

1. Instala Tailscale en el PC y en el otro dispositivo, con la misma cuenta.
2. En el PC, `tailscale serve --bg 8765` muestra la dirección, del tipo `https://<pc>.<red>.ts.net`.
3. Crea `taller/panel/acceso.local.json`, que no se sube a GitHub, con esa dirección sin `https://` y tu usuario de Tailscale:

```json
{"direccion": "<pc>.<red>.ts.net", "usuario": "<tu usuario de Tailscale>"}
```

El usuario es tu nombre de inicio de sesión exacto en Tailscale. `--bg` mantiene Serve activo también tras reiniciar el PC.

**Usa solo ese comando.** Nunca `tailscale funnel`, `serve --tcp` ni `serve --tls-terminated-tcp`: los modos TCP pasan la conexión sin identificar a nadie y darían control total del panel.

Desde fuera solo entra ese usuario, para consultar y permitir o denegar. Encargar, parar, publicar y fusionar se hacen en el PC. Ten en cuenta que:
- Consultar incluye leer los prompts y los registros completos.
- Permitir un `Bash` ejecuta esa orden en el PC. Lee la petición entera antes de pulsar.

Para cerrar el acceso, borra `acceso.local.json` o ejecuta `tailscale serve --https=443 off`. `tailscale serve reset` también lo cierra, pero borra toda tu configuración de Serve.

## Archivos

| Archivo | Qué hace |
|---|---|
| `proyectos.json` | Qué repo es la cúpula. Los proyectos no se listan: son las carpetas |
| `panel.py` | Servidor: lee GitHub y sirve la página. Reutiliza `piezas/check/ficha/blueprint_check_parser.py` y `piezas/check/kanban/tools/canonical_github.py` |
| `frontend/` | La app React. `panel.py` sirve su versión compilada (`frontend/dist`, no se sube a GitHub) |
| `panel.bat`, `arranque-automatico.bat` | Arrancar, y arrancar al iniciar sesión |
| `frontend/e2e.mjs` | Prueba en un navegador real, con datos simulados. También corre en la CI |
| `test_panel.py` | Pruebas sin red; corren en el CI del taller |

## Pantallas

| Menú | Qué enseña |
|---|---|
| Hoy | Lo que espera tu decisión, lo que está en marcha (con su loop de revisión, si lo tiene) y tus proyectos |
| Proyectos | Todas las carpetas. Dentro de cada una: Check, Kanban, PR, Actions y Encargar |
| Agentes | Pedidos con revisión y todos los trabajos, con tokens y tiempo |
| Empresa | Departamentos y piezas |
| Ajustes | Proyectos ocultos |

En **Hoy**, un PR espera tu decisión si no es borrador y sus comprobaciones están bien o no existen. El resto queda plegado.

## Qué proyectos aparecen

**Cada carpeta de `Documents\Projects`** (o la que digas con la variable `CCC_PROYECTOS`). No hay lista: el panel relee la carpeta en cada recarga, como cuando vuelves a lanzar un `.bat`. Carpeta nueva → aparece al pulsar **Actualizar**, que vuelve a pedir los datos de la vista en la que estás.

De cada carpeta el panel lee lo que el proyecto dice de sí mismo:

| Dato | De dónde |
|---|---|
| Repo de GitHub | `.git/config` (remoto `origin`). Sin remoto: se muestra igual, solo con su check local |
| Sección del check | `.github/canonical-check.json` (`section`) o `.claude/piezas.json` (`params.check_section`); si no, «Check canónico» |
| Tablero | `project_id` o `project_title` de `.github/canonical-check.json`; si no, el único tablero abierto del repo |
| Piezas de CCC | `.claude/piezas.json` cuando su `origen` es la cúpula |

**Quitar del panel**: botón en cada proyecto. Solo lo oculta en tu panel (`ocultos.local.json`, que no se sube a GitHub). No borra la carpeta ni toca el repo. Se recupera en **Ajustes**.

La cúpula (`proyectos.json`) sale siempre la primera.

## De dónde sale cada cosa

| En el panel | Origen en GitHub | Quién lo escribe |
|---|---|---|
| Check | `CONTEXTO.md` de `main` (API de contenidos), con la sección que declara el propio repo | Tú, por PR |
| Kanban | Projects v2 (GraphQL), tablero por título de `.github/canonical-check.json` | La Action de sincronización del repo |
| PR | API de pull requests | Tú y los agentes |
| Actions | API de workflow runs | GitHub |
| Departamentos y piezas | Carpetas locales de la cúpula (`departamentos/`, `piezas/inventario.json`) | CCC |

## Recorrido de un cambio de check

1. En **Check**, pulsas un estado (☐ → ⏳ → ✅ → ⏸️).
2. **Proponer cambio** crea la rama `panel/check-<fecha>`, el commit y el PR. Nunca escribe en `main`. Antes de enviar, valida el check con el lector canónico.
3. En **PR**, **Fusionar** (con confirmación).
4. El push a `main` dispara la sincronización del repo, que mueve Issues y tablero. Lo ves en **Actions** y en **Kanban**.

## Publicar una ejecución como PR

Al terminar una ejecución con carpeta propia, **Cambios sin publicar** muestra `git status --short` de esa carpeta, incluidos los archivos nuevos. La rama `panel/<id>` ya existe y se muestra sin edición. Puedes editar el título (primera línea de la respuesta). **Publicar como PR** pide confirmación con la lista de archivos.

El servidor ejecuta, con el usuario que arrancó el panel y en la carpeta del encargo, `git add` con esos archivos, `git commit`, `git push -u origin panel/<id>` y `gh pr create`, y muestra la URL. Usa la rama existente del encargo. Necesitas Git y GitHub CLI (`gh`) en el PATH, identidad de Git configurada y autenticación para el remoto y para `gh`. No eleva permisos. La publicación crea un PR hacia `main`; nunca fusiona, hace push a `main` ni usa `--force`.

Si no hay cambios, la carpeta está en otra rama, falta `gh` o falla un comando, se detiene y muestra el motivo; los fallos de comandos incluyen el comando y su salida. Los pasos ya completados se conservan: recarga y revisa el estado antes de reintentar. Si cambia la lista de archivos desde la confirmación, debes revisarla y confirmarla de nuevo.

**Descartar** pide confirmación y ejecuta `git worktree remove --force` y `git branch -D` para la carpeta y rama local del encargo. Incluye los cambios sin publicar. Nunca borra la rama remota. Todas las continuaciones de esa carpeta quedan marcadas como descartadas. Publicar, descartar o continuar esperan a que termine cualquier ejecución que use esa misma carpeta.

Las listas de PR muestran los checks del último commit: ⏳ en curso, ✅ todos correctos (incluidos neutral y omitido), ❌ alguno falla y — sin checks. Se consultan todas las páginas de check-runs. **Fusionar** siempre pide confirmación y añade un aviso si el estado no es ✅. Al fusionar, las ramas con prefijo `panel/` se borran mediante la función existente.

Pruebas: `python -m unittest discover -s taller/panel -p "test_*.py"`. La integración de Git corre por defecto, también en CI: usa repositorios temporales bajo `.runs/panel-publish`, con remoto local, agentes y `gh` falsos; no publica en GitHub. Comprueba aislamiento simultáneo, continuación y recuperación de carpeta, publicación de la rama existente, descarte y proyectos sin Git. Solo se omite si Git no puede escribir el repositorio temporal; otros errores fallan la prueba. Los checks y la fusión usan respuestas simuladas. La prueba del árbol de procesos intenta `taskkill` real en Windows; si el entorno lo deniega, queda omitida y debe verificarse fuera del sandbox.

## Encargos a agentes

### S3: Sala de un pedido

Prepara el pedido con **Coordinador** en **Encargar**. En su respuesta, edita los campos y pulsa **Guardar y pasar a aprobar**. Esto guarda el pedido sin lanzar B. En la columna central, **Aprobar y lanzar** lanza al ejecutor. **Agentes** recupera los pedidos guardados; cada Sala tiene un enlace `#sala:<id>`.

La Sala muestra A (coordinador con herramientas de lectura), el pedido aprobado y B (ejecutor en su worktree), con Continuar y Parar en cada columna. Los controles de agentes actúan sobre la sesión pendiente; durante una ejecución hay que pararla o esperar antes de continuar. Parar conserva el pedido y la sesión. El recorrido superior es pides → prepara → apruebas → ejecuta → revisa → publicas. Debajo figura el gasto conjunto de A y B frente al presupuesto del pedido, con aviso cuando falta uso de alguna ejecución. El presupuesto sigue siendo un aviso, no un corte automático.

Los mensajes usan campos exactos, sin campos adicionales, con `pedido_id` igual al id aprobado. El id del pedido admite letras, números, guion y guion bajo, hasta 101 caracteres, y no puede repetirse en otro pedido. B termina su respuesta con este bloque:

```json
{"pedido_id":"S3","resumen":"Cambios terminados","archivos":["src/example.py"],"comprobacion_propuesta":"python -m unittest","limitaciones":[]}
```

A devuelve únicamente este JSON (también se admite dentro de un bloque `json`):

```json
{"pedido_id":"S3","cumple":true,"motivo":"La evidencia acredita el pedido","faltas":[]}
```

Python valida tipos, campos e identidad antes de avanzar. Un mensaje inválido deja la fase intacta y muestra el error. **Reintentar** continúa la misma sesión pidiendo solo el JSON; no cuenta como devolución.

Tras una entrega válida de B, **el panel** ejecuta la orden `comprobacion` aprobada, con el usuario del servidor, dentro del worktree de B (límite de 300 segundos). No ejecuta `comprobacion_propuesta`. Guarda código de salida, salida completa y `git diff --stat`, y continúa la sesión original de A con el pedido, la entrega y esa evidencia. La comprobación necesita un worktree de Git; un proyecto sin Git se detiene con error. El panel mantiene A en su carpeta original y con herramientas de lectura. Una comprobación fallida se entrega a A con su código de error.

Solo `cumple=true` habilita **Publicar como PR**; el servidor también comprueba esa condición. `cumple=false` permite **Devolver al agente**, enviando el veredicto a su misma sesión y conservando el worktree. Se permiten dos devoluciones (hasta tres entregas de B). Si A rechaza de nuevo después de la segunda devolución, el pedido queda detenido y avisa. Publicar pide confirmación de los archivos y reutiliza la publicación existente, sin fusionar.

Cada pedido se guarda mediante sustitución atómica en `taller/panel/pedidos/<id>.json`: pedido aprobado, estado, referencias a ejecuciones de A/B, mensajes validados, comprobación, devoluciones, parada, errores y gasto. Los estados son `preparado`, `aprobado`, `en_ejecucion`, `en_revision`, `cumple`, `no_cumple`, `publicado` y `descartado`. Conserva también `ejecuciones/`, que contiene las sesiones, los registros y sus metadatos. Al reiniciar, una sesión que seguía ejecutándose aparece interrumpida; la Sala conserva la fase y permite continuar explícitamente. El servidor procesa los finales aunque no haya una Sala abierta en el navegador.

Las pruebas S3 usan agentes falsos en `.runs/panel-s3`: camino feliz, validación de ambos mensajes, reintento en la misma sesión, devolución, tope, ejecución real de una comprobación inocua desde el panel y recuperación tras reiniciar. No llaman a agentes ni publican en GitHub.

En cada proyecto, pestaña **Encargar**: eliges agente, pegas el prompt y **Lanzar encargo**. Para Codex y Claude en un proyecto con Git, el panel ejecuta `git fetch origin main` y `git worktree add -b panel/<id> <proyecto>.wt/<id> origin/main`. El agente trabaja en esa carpeta hermana, aislado de los otros encargos. El coordinador y los proyectos sin Git usan la carpeta original. Las carpetas `.wt` no aparecen como proyectos. Al fusionar un PR desde el panel, la carpeta principal permanece en `main`, sin cambios locales. La ejecución se actualiza cada 3 segundos. Todas las ejecuciones guardadas están en **Agentes**, con botón **Parar** mientras están en curso.

**El panel no añade permisos.** Cada agente usa los de su propia configuración versionada:

| Agente | Cómo lo lanza el panel | Permisos | Cuando haría falta preguntarte |
|---|---|---|---|
| Claude Code | `claude -p --settings <solo el hook de permisos>` | `.claude/settings.json` del proyecto (en CCC, pieza `permisos/settings-base`) | El hook `permiso.py` lleva la pregunta al panel: aparece arriba con **Permitir / Denegar**. Sin respuesta en casi 9 minutos, caduca: se deniega y ya no se puede aprobar. Las reglas «deny» siguen mandando |
| Codex | `codex exec -` | Su configuración (`config.toml`). Sin configuración, solo lectura | `codex exec` no pregunta: lo que su configuración no permita, no lo hace |

- El prompt se pasa por la entrada estándar, nunca en la línea de comandos.
- **Continuar la conversación:** al terminar, la ejecución muestra su sesión y una caja **Continuar en la misma sesión** (Claude: `--resume <id>`, que el panel fija con `--session-id`; Codex: `codex exec resume <id> -`, con el id de su cabecera). Conserva la carpeta y rama del encargo, también tras reiniciar el panel. El pedido completo solo se envía al lanzar por primera vez; continuar envía únicamente tu nuevo mensaje. Una sesión, un escritor a la vez. **Copiar comando** incluye la carpeta correcta y el comando para abrirla en la terminal; verla en las apps de escritorio está sin verificar.
- **Pedido**: el coordinador usa `Read,Glob,Grep` y `coordinador.md`. Devuelve `id`, `que`, `de`, `para` (`codex|claude`), `puede_tocar` y `leer` (listas de rutas), `comprobacion` (orden), `presupuesto_tokens` (entero no negativo) y `entrega`. Python valida todos los campos antes de mostrarlos; los errores indican el campo que falta o es incorrecto. Todos son editables, con una ruta por línea. **Guardar y pasar a aprobar** guarda el pedido; aprobar en la Sala envía el pedido entero y «Solo puedes tocar: …» al agente. **Rechazar** guarda el rechazo sin lanzar nada. El alcance del prompt no sustituye los permisos del agente.
- **Gasto**: cada JSON conserva `tokens`, `tokens_cache`, `uso`, `coste_usd`, `presupuesto_tokens` y `sobre_presupuesto`. El presupuesto compara tokens nuevos: entrada sin caché más salida. La lectura y creación de caché se guardan y muestran aparte, también en los totales diarios. Codex se lee tras `tokens used`, admitiendo punto o coma de miles; ese formato no ofrece el desglose de caché y se guarda como desconocido. Claude y coordinador usan su respuesta JSON con `usage` y coste si viene. Un `total_tokens` sin desglose no permite calcular tokens nuevos. Sin uso disponible se muestra «Sin dato». Cada ejecución y Agentes muestran el gasto; los totales se agrupan por proyecto y fecha de inicio UTC, con el número de ejecuciones sin dato. Superar el presupuesto muestra **sobre presupuesto**, sin parar ni sustituir el estado de la ejecución. Las continuaciones conservan el pedido y su presupuesto; cada ejecución contabiliza su propio uso.
- **Pasos legibles:** la vista de Codex traduce cada comando a lo que hace (Leer…, Revisar Git, Validar…). ⚠️ = el comando devolvió error pero también contenido útil.
- Cada encargo guarda su registro `.log` y sus datos `.json` en `ejecuciones/` (no se suben a GitHub). Al reiniciar se recuperan la lista y los enlaces `#ej:<id>`; las ejecuciones que estaban en curso aparecen como **interrumpidas**. Las vistas y pestañas siguen la URL, también con Atrás y Adelante.
- **Parar** cierra el árbol del agente en Windows con `taskkill /T /F /PID` y muestra **parado** tras finalizar. **Abrir PR** usa el PR publicado desde esa ejecución o la URL devuelta por un `gh pr create` completado en el registro de Codex; los enlaces citados en la respuesta no activan el botón.
- Si `127.0.0.1:8765` ya responde, `panel.bat` abre el navegador y termina sin arrancar otro servidor.
- Para que el agente pueda abrir PR, arranca el panel con `GITHUB_TOKEN` como siempre: el agente hereda ese token.

## Hoja de ruta

| Versión | Qué añade |
|---|---|
| v0 (esta) | Mapa, proyectos = carpetas, ocultar, check editable por PR, Kanban, PR, Actions, piezas |
| v1 | PR manager: estado del CI y si se puede fusionar, agrupado por proyecto y por pieza (subida/bajada) |
| v2 | Grafo de coordinación: qué agente de qué departamento entregó qué a quién, leído de las entregas |
| v3 (hecho, básico) | Encargos: lanzar Claude Code o Codex desde el panel y seguir su salida. Pedido editable, gasto y aviso de presupuesto. Pendiente: tope de turnos |
| — | Salir de localhost (iPad, móvil): sin decidir; hoy solo `127.0.0.1` |
