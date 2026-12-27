# Entrada a CCC
> Se carga siempre (Claude vía `CLAUDE.md`; Codex lo lee solo). Mantener corto: se paga en cada llamada.

## Qué es
- La cúpula de una empresa virtual de agentes: 10 departamentos con un molde común, un catálogo de skills, un registro de proyectos y un cerebro.
- Dirección: una persona. Nada se fusiona, publica ni gasta fuera de presupuesto sin su ok.
- Taller con almacén de piezas: los agentes, skills, orquestadores, reglas y permisos viven en `piezas/` (con dueño, origen y huella) y cada proyecto monta solo las que necesita. El check de cada proyecto vive en su repo; entre CCC y los proyectos solo viajan piezas, siempre por PR.

## Palabras propias (una por cosa)
- **cúpula** = este repo.
- **departamento** = carpeta con `FICHA.md`, `LIMITES.md` y `PRUEBA.md`.
- **molde** = plantilla vacía, en `moldes/`.
- **puesto** = rol dentro de un departamento. **agente** = puesto ya escrito y ejecutable.
- **catálogo** = todas las skills y agentes de la empresa (`CATALOGO.md`).
- **dueño** = departamento que mantiene una skill. Usarla puede cualquiera.
- **encendido / apagado / reservado** = estados de un departamento.
- **entrega** = archivo que un departamento deja en `entregas/` del proyecto.
- **coordinador** = agente que reparte el trabajo y recibe resúmenes.
- **cerebro** = `cerebro/`: **lecciones** (qué aprendimos) y **soluciones** (qué sabemos resolver ya).
- **registro** = `proyectos/registro.md`.
- **pieza** = agente, skill, orquestador, regla o permisos con versión y dueño; se monta en un proyecto.
- **almacén** = `piezas/` (con `piezas/inventario.json`). **taller** = `taller/`: lo que trabaja en CCC y no se monta (instalador, validador del check).

## Reglas propias
- Al cerebro suben lecciones y métodos. Nunca datos.
- Ningún departamento comprueba su propio trabajo.
- Antes de crear una skill, un agente o un departamento: mirar el catálogo. Si existe, se usa.
- Un departamento nuevo se crea copiando `moldes/departamento/`, nunca desde cero.

## Qué leer
Lee solo lo que el encargo indique. Si no indica nada, basta con este archivo. No leas el README ni recorras el repositorio para orientarte.

| Si la tarea… | Lee |
|---|---|
| toca el avance, el check o la madurez de departamentos | [CONTEXTO.md](CONTEXTO.md) |
| prepara, delega o retoma un encargo | [direccion/COORDINACION.md](direccion/COORDINACION.md) |
| crea o cambia una pieza, un agente o un departamento | [CATALOGO.md](CATALOGO.md) |
| necesita entender cómo funciona la empresa | [FUNCIONAMIENTO.md](FUNCIONAMIENTO.md) |
