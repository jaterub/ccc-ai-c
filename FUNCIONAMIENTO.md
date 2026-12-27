# Cómo funciona la empresa

## 1. Tres capas

| Capa | Quién | Qué hace |
|---|---|---|
| Dirección | una persona | Decide qué se hace, aprueba, pone presupuesto. Ver [direccion/FICHA.md](direccion/FICHA.md) |
| Coordinación | un agente | Lee el proyecto, enciende departamentos, reparte y recoge resúmenes |
| Departamentos | agentes o personas | Hacen el trabajo y dejan su entrega |

## 2. El ciclo de un proyecto

```mermaid
flowchart TD
  A[Alta en el registro] --> B[01 Producto: brief]
  B --> C{Coordinación: qué departamentos se encienden}
  C --> D[Departamentos encendidos trabajan y entregan]
  D --> E[08 Calidad verifica]
  E -->|falla| D
  E -->|vale| F[Dirección aprueba]
  F --> G[10 Gobierno: cierre]
  G --> H[Cerebro: lección y solución]
  H -.-> A
```

| Fase | Departamentos | Entrega |
|---|---|---|
| 1 Descubrir y definir | 01 Producto | `01-brief.md` |
| 2 Diseñar y evaluar impacto | 02 Arquitectura · 03 Impacto · 07 Seguridad | `02-diseno.md` · `03-impacto.md` · `07-seguridad.md` |
| 3 Construir | 04 Ingeniería · 06 Datos e IA · 05 Plataforma | código · `04-construccion.md` · `06-ia.md` |
| 4 Verificar y cuestionar | 08 Calidad · 07 Seguridad | `08-verificacion.md` |
| 5 Desplegar y operar | 05 Plataforma · 09 Operación | `05-entrega.md` · `09-operacion.md` |
| 6 Medir, aprender y evolucionar | 10 Gobierno · 01 Producto | `10-cierre.md` + cerebro |

Las fases son un orden, no una obligación. Un proyecto pequeño enciende 01, 08 y el cierre de 10, y se salta el resto. Cada ficha dice cuándo se activa su departamento.

## 3. Cómo se hablan

### Intercambio de entregas

- **Por archivos.** Cada departamento escribe su entrega en `entregas/` del repo del proyecto. El siguiente la lee. No hay conversación entre departamentos.
- **Con un coordinador.** Reparte el trabajo, recibe un resumen de cada uno y decide el siguiente paso.
- Por qué: es lo más barato, deja rastro, y la misma entrega la lee un agente o una persona.

## 4. Cómo se trocea el contexto

| Nivel | Qué | Cuándo entra |
|---|---|---|
| Siempre | Lo que importa `CLAUDE.md` y las descripciones del catálogo | al arrancar |
| Bajo demanda | el cuerpo de una skill, una ficha, una lección | solo cuando la tarea lo pide |
| Aislado | búsquedas, lecturas largas, pruebas | las hace un subagente en su propia ventana; vuelve solo el resumen |

Regla: nada grande en el nivel «siempre».

## 5. El catálogo: cómo un departamento encuentra lo de otro

- Las skills son de toda la empresa. Cada una tiene un departamento **dueño**, que la mantiene.
- Lo que conecta es la **descripción** de la skill: qué hace y cuándo usarla. El agente la ve aunque nunca la haya usado.
- Una skill mal descrita no existe. Cada skill nueva se prueba con una tarea que debería encontrarla.
- Detalle y lista: [CATALOGO.md](CATALOGO.md).

## 6. Cómo crece

| Situación | Qué se hace |
|---|---|
| Hace falta un departamento nuevo | Copiar `moldes/departamento/` a `departamentos/NN-nombre/` y rellenar |
| Uno reservado pasa a existir | Igual, partiendo de su ficha en `reservados/` |
| Se externaliza | Cambiar «Quién lo ocupa» a la persona o proveedor. Sus entregas y su prueba no cambian |
| Entra una persona real | Igual: mismo puesto, misma entrega, misma prueba |
| Un departamento no se enciende en 5 proyectos seguidos | Revisar: fusionarlo o pasarlo a reservado |
| Un departamento pasa de 12 skills | Revisar: partirlo en dos |
| Cambia una ficha | Subir su `version`. Los proyectos en marcha siguen con la que arrancaron |

Los números (5 y 12) son un punto de partida, sin evidencia todavía.

## 7. Qué solo decide Dirección

- Aprobar un brief y dar por cerrado un proyecto.
- Fusionar en la rama principal de cualquier repo.
- Levantar un bloqueo de Seguridad o aceptar un riesgo.
- Fijar o superar un presupuesto.
- Crear, fusionar o eliminar un departamento.
- Qué sube al cerebro.

### Política común de permisos

Si una acción no aparece ni aquí ni en el `LIMITES.md` del departamento, se pregunta. «Con aprobación» es el ok de Dirección para esa acción concreta. El detalle de cada departamento está en su `LIMITES.md`; si se contradicen, se aplica lo más estricto. Un ok no levanta lo que un `LIMITES.md` prohíbe: esa acción la hace Dirección u otra función que sí pueda.

| Función | Permitido | Con aprobación | Prohibido |
|---|---|---|---|
| Todas | Leer el proyecto, y el cerebro si su `LIMITES.md` lo incluye (Coordinación, siempre). Escribir su propia entrega en `entregas/` | Subir una rama y abrir un PR (el ok al encargo ya lo incluye); si su `LIMITES.md` no incluye git, lo hace Coordinación. Fusionar un PR en la rama principal. Publicar. Superar el presupuesto. Borrar archivos | Escribir directamente en la rama principal, forzar un push o reescribir su historia. Leer secretos o guardarlos en el repo. Usar datos reales de terceros. Comprobar su propio trabajo. Levantar un bloqueo de Seguridad o aceptar un riesgo: lo decide Dirección |
| Coordinación | Encender departamentos según su ficha, encargar y recoger entregas | Cambiar una fase del check | Aprobar o fusionar |
| Producto (01) | Buscar en la web | Cambiar un brief ya aprobado | Tocar código o diseño técnico |
| Diseño e impacto (02, 03) | Diseñar y evaluar | — | Construir |
| Ingeniería (04) | Escribir código en su rama. Ejecutar pruebas y analizadores de código | — | Fusionar, borrar o desplegar |
| Plataforma (05) | Configurar entornos. Construir y desplegar en prueba | Desplegar en real | — |
| Datos e IA (06) | Escribir componentes de datos e IA en su rama. Ejecutar pruebas y evaluaciones | — | Dar por bueno un modelo sin medirlo |
| Seguridad (07) | Buscar secretos y analizar dependencias | — | Corregir el código que revisa |
| Calidad (08) | Ejecutar pruebas | — | Arreglar lo que encuentra |
| Operación (09) | Consultar el estado del servicio | — | Cambiar lo que opera sin pasar por 04 |
| Gobierno (10) | Leer toda la cúpula y proponer lecciones y cambios del registro en su entrega | Escribirlos en `cerebro/` o en el registro, siempre en una rama | Subir datos de un proyecto |

**Qué lo hace cumplir hoy.** Esta tabla es una norma, no un bloqueo. En los repos que lo montan, `.claude/settings.json` (pieza `permisos/settings-base`):
- deniega `rm`, `Remove-Item`, `git push --force`, `git push -f`, `git reset --hard` y leer el `.env` de la raíz;
- pide confirmación antes de `git push`.

Solo se aplica a Claude Code: Codex usa su propia configuración. Son reglas sobre comandos concretos: otra orden con el mismo efecto puede no estar cubierta, y tampoco lo están otros archivos de secretos, como `.env.*` o un `.env` en una subcarpeta. La lista `tools:` de un agente decide qué herramientas usa, no en qué carpeta escribe. El bloqueo por carpeta está pendiente.

## 8. Huecos conocidos

- **Cómo llegan las skills y los agentes de la cúpula a cada repo de proyecto.** Sin decidir (copia con sello de versión o paquete instalable).
- **Búsqueda en el cerebro.** Hoy por carpetas y etiquetas. Cuando haya muchas notas hará falta otra cosa; sin elegir.
- **Presupuestos.** El campo existe en cada ficha; ninguna cifra fijada.
- **Ningún proyecto real ha recorrido todavía el ciclo completo.** El panel, el instalador y las peticiones tienen pruebas automáticas; la organización por departamentos es un diseño.
