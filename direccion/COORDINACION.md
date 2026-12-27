# Coordinación común de CCC

Coordinación convierte un brief aprobado en encargos verificables y conserva la responsabilidad sobre las entregas que delega. La [ficha de Dirección y Coordinación](FICHA.md) fija sus límites. Este procedimiento aplica a CCC la regla de ECC sobre el [cierre de la delegación](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/rules/common/agents.md#delegation-completion-contract).

Aplica el procedimiento desde el primer encargo real. Si el trabajo pasa a otra sesión, comprueba con la entrega y sus fuentes si el receptor puede continuar y registra qué información le faltó.

## Responsabilidades

| Rol | Responsabilidad |
|---|---|
| Dirección | Aprueba el alcance y las decisiones reservadas en [FUNCIONAMIENTO.md](../FUNCIONAMIENTO.md#7-qué-solo-decide-dirección). |
| Coordinación | Reutiliza el brief, el plan y las fichas del [catálogo](../CATALOGO.md). Escribe el [encargo](../moldes/tarea.md), asigna un responsable, recoge el resultado y lo integra cuando se verifica. |
| Agente ejecutor | Trabaja dentro del encargo, guarda la [entrega](../moldes/entrega.md) y devuelve estado, ruta, evidencia y pendientes o bloqueo en cinco líneas como máximo. |
| Calidad | Contrasta la entrega y su evidencia con los criterios del encargo. Deja un dictamen independiente. |

Cada agente que delega recoge y comprueba el trabajo que encargó. Coordinación sigue siendo responsable de integrar la entrega que recibió.

## Del encargo al cierre

0. **Buscar un proyecto parecido.** Con las etiquetas del brief: `python taller/portfolio/registro.py --buscar <etiquetas>`. Si hay coincidencias, citar en el plan qué departamentos, piezas y lecciones se reutilizan. Si el proyecto necesita algo de otro, se tramita como [petición](../proyectos/README.md#pedir-algo-a-otro-proyecto).
1. **Concretar.** Referenciar los criterios y fuentes vigentes. Fijar agente, proyecto, destino, acciones autorizadas, presupuesto cuando aplique y condición de parada. Comprobar el alcance antes de delegar.
2. **Recibir.** Localizar el archivo de entrega, conservar la evidencia y contrastarla con el encargo. Registrar los hallazgos fuera de alcance en la entrega, sin ampliar el encargo.
3. **Verificar e integrar.** Calidad comprueba la evidencia. Coordinación devuelve para corregir lo que no cumple e integra lo verificado en el destino previsto por el encargo. La fusión y las excepciones mantienen su aprobación propia.
4. **Retomar.** La sesión receptora abre el encargo, la entrega y las fuentes indicadas. Comprueba el estado, la vigencia de la autorización y la siguiente acción. Si hace falta una aprobación, conserva el bloqueo y la solicita por el cauce previsto.

## Estados y evidencia

| Estado | Qué lo acredita |
|---|---|
| Pendiente | Encargo identificado y con responsable previsto. Puede tener una aprobación pendiente. |
| En curso | Inicio registrado con autorización vigente para las acciones que se van a realizar. |
| Entregado | Archivo en la ruta acordada y resumen devuelto a Coordinación. |
| Verificado | Dictamen independiente que acredita cada criterio exigido y enlaza su evidencia. |
| Integrado | Coordinación registra dónde incorporó el resultado verificado. |
| Bloqueado | Estado previo, motivo, responsable de resolverlo y condición para reanudar. Tras resolverlo, se comprueba la autorización y se vuelve al estado que acredite la evidencia. |

El avance normal es pendiente → en curso → entregado → verificado → integrado. Si Calidad pide una corrección, la tarea vuelve a en curso y la nueva entrega requiere otro dictamen. Si falta autorización, un requisito o una decisión imprescindible, registra el bloqueo en lugar de avanzar el estado.

El estado de cada tarea se registra en su entrega. El avance del proyecto se rige por su check: Coordinación propone un cambio de fase cuando la evidencia acredita sus criterios y lo registra tras la aprobación prevista. Gobierno mantiene el [procedimiento de validación local del check](../departamentos/10-gobierno/PROCEDIMIENTO-KANBAN.md#validar-el-check-local).
