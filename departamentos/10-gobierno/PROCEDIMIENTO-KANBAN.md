# Procedimiento · Check y Kanban (v2, candidato)

Gobierno es dueño del método; Coordinación y Plataforma ejecutan la instalación aprobada; Calidad verifica. No se crea un agente adicional ni se amplían permisos departamentales.

## Validar el check local

Desde la raíz de CCC, lee el nombre de la sección en la [configuración del check](../../.github/canonical-check.json) y ejecuta el validador del taller:

```powershell
$canonicalCheckConfig = Get-Content -LiteralPath '.github/canonical-check.json' -Raw | ConvertFrom-Json
python -B taller/check/validar_check.py --check CONTEXTO.md --section "$($canonicalCheckConfig.section)"
```

El validador comprueba en local el formato y los estados derivados. Si devuelve `[STOP]`, corrige el check antes de publicar el cambio o solicitar un plan de sincronización. La [comprobación automática del taller](../../.github/workflows/taller.yml) ejecuta el mismo validador.

La validación local no consulta GitHub. Si el encargo incluye consultar qué cambiaría en el tablero, sigue el paso de plan en modo lectura de la sección siguiente.

## Preparar el Kanban de un proyecto cliente

1. En GitHub Projects, crear o seleccionar el tablero del proyecto, vincular el repositorio (no basta configurar el Default repository) y comprobar `Status` con Backlog, In progress y Done. Obtener el ID PVT y el título exacto.
2. Aprobar el check propio del proyecto en `CONTEXTO.md`. Usar IDs Pn/Pn.x estables, cajas opcionales y estados derivados. La fuente de verdad es main; no se copia el check de otro cliente.
3. Desde CCC en una versión aprobada, ejecutar `python taller/instalador/ccc_sync.py inventory` y `compare --proyecto RUTA --piezas check/ficha,check/kanban`. Revisar conflictos antes de `bajada ... --apply`; conservar la declaración local y las demás piezas del cliente.
4. En el repo cliente, crear `.github/canonical-check.json` con los datos no secretos: `repository`, `project_id`, `project_title`, `section`, `marker`. Ejemplo: `{"repository":"owner/repo","project_id":"PVT_example","project_title":"Product Hub","section":"Check canónico","marker":"CHECK-ID"}`. Opcionales: `retired_ids` (lista explícitamente aprobada) e `ignore_legacy_m` (solo migraciones históricas). Nunca publicar la declaración privada de piezas ni datos de otro cliente.
5. Configurar el secreto de Actions `CANONICAL_PROJECTS_TOKEN` con acceso mínimo necesario al Project; el token de Actions del repo gestiona Issues. Mantener `CANONICAL_SYNC_ENABLED` sin activar hasta aprobar el plan. No copiar tokens de otros proyectos ni introducirlos en el check.
6. Ejecutar la suite instalada sin red (workflow check-hierarchy-tests). Abrir PR y revisar. Tras integrar en main, lanzar Sync canonical check manualmente en modo plan. Revisar destino, snapshot, plan y permisos; se exige vínculo real del tablero al repo y permiso de actualización para apply; ninguna escritura en este modo.
7. Con aprobación de Dirección, fijar variable `CANONICAL_SYNC_ENABLED=true`, lanzar modo apply y verificar el resultado y un segundo plan vacío. Cambios de main y eventos de Issues reconcilian el mismo estado con un bloqueo común. No se escriben datos en PRs ni otras ramas.
8. Para actualización de cliente existente: antes de activar, ejecutar localmente `python agentic-loop/tools/canonical_backup.py --repo OWNER/REPO --out RUTA_PRIVADA_FUERA_DEL_REPO.json` con `PROJECTS_TOKEN` de lectura. Guarda tarjetas activas y archivadas, campos soportados y SHA-256; `--compare` verifica contra una copia previa. Si falta acceso o hay campos no soportados, STOP. Nunca subir este backup a GitHub ni al almacén. Después, revisión explícita de identidades y retiradas, desactivar escritores antiguos antes de activar v2. Nunca borrar Issues. Las tarjetas no deseadas se archivan y conservan sus campos; si hay identidades ambiguas, STOP y revisión humana. No reejecutar migraciones históricas.
9. Ante error parcial, revisar el journal y la copia de los campos mutables, corregir causa y volver a plan; un nuevo apply recalcula desde GitHub, no repite ciegamente el journal. La evidencia pública del workflow registra estado, jerarquía y tarjetas canónicas; otros contenidos del tablero se representan por huella. La copia local de migración es distinta y debe mantenerse privada. No es un backup integral de GitHub ni garantiza restaurar IDs de tarjetas borradas por terceros.
10. Conservar el PR, la ejecución de tests y la evidencia de validación; limpiar ramas temporales solo tras integrar y verificar. Los clientes mantienen sus propios checks, IDs, tokens y datos.

