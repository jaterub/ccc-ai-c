export type Project = {
  id: string
  nombre: string
  carpeta: string
  seccion: string
  tocado: string
  cupula: boolean
  kanban: boolean
  piezas: string[]
  repo: string | null
  tablero: string | null
  version: string | null
  aviso: string | null
  hechas: number | null
  total: number | null
  sigue: string | null
  prs: number | null
}

export type Spending = {
  tokens: number | null
  tokens_cache: number | null
  coste_usd: number | null
  sobre_presupuesto?: boolean
  sin_dato?: number
}

export type Verdict = 'cumple' | 'incumple' | null
export type Evaluation = {
  rubrica: string
  puntuaciones: Record<string, number | null>
  cumplimiento: Record<string, Verdict>
  criterios: { texto: string; resultado: 'cumple' | 'incumple' | 'pendiente'; evidencia: string }[]
  metodo: string
  evaluador: string
  fecha: string
  aceptada: boolean | null
}
export type MissionTotal = {
  intentos: number; reintentos: number; agentes: number; tokens: number; sin_dato: number
  coste_usd: number | null; segundos: number | null; segundos_agente: number | null; titulo?: string | null
  aprobaciones: number; denegaciones: number; correctivas: number
  presupuesto: 'superado' | 'dentro' | 'desconocido' | null
  evaluacion: { nota: number | null; cobertura: number; completa: boolean; rubrica: string
    cumplimiento: 'conforme' | 'pendiente' | 'bloqueada'; aceptada: boolean | null } | null
}

export type RunSummary = Spending & {
  id: string
  proyecto: string
  agente: string
  inicio: string
  estado: string
  total_dia?: Spending
  mision?: string | null
  modelo?: string | null
  fin?: string | null
  total_mision?: MissionTotal
  pedido_por_decidir?: boolean
}

export type Order = {
  id: string
  que: string
  de: string
  para: string
  puede_tocar: string[]
  leer: string[]
  comprobacion: string
  presupuesto_tokens: number | null
  entrega: string
}

export type RunDetail = RunSummary & {
  fin?: string | null
  modelo?: string | null
  mision?: string | null
  padre?: string | null
  evaluacion?: Evaluation | null
  proyecto_id: string
  prompt: string
  salida: string
  salida_recortada: boolean
  sesion: string | null
  pedido: Order | null
  pedido_error: string | null
  pedido_rechazado: boolean | null
  presupuesto_tokens: number | null
  workspace: { folder: string; branch?: string } | null
  descartada: boolean | null
  timbre: string | null
  sala: string | null
  pr_url: string | null
  abrir: string | null
}

export type RoomMessage = { agente: string; ejecucion?: string; json: Record<string, unknown> }

export type Room = {
  id: string
  estado: string
  proyecto: { nombre: string }
  pedido: Order
  vueltas: number
  gasto: Spending
  ejecuciones: { A: string[]; B: string[] }
  mensajes: RoomMessage[]
  pendiente: string | null
  parado: boolean
  error: string | null
  pr_url?: string | null
  comprobacion?: unknown
}

export type Permission = {
  id: string
  proyecto: string
  agente: string
  herramienta: string
  detalle: { campo: string; texto: string; lineas: number; caracteres: number; raro: boolean }[]
}

export type Task = { id: string; title: string; status: string; group?: string }
export type Group = { id: string; title: string; status: string; children: Task[] }
export type Parent = Group & { groups: Group[] }
export type Check = { seccion: string; padres: Parent[] }
export type Card = { number: number | null; title: string; url: string | null; tipo: string; repo: string | null; columna: string }
export type Board = { titulo: string; repo: string; columnas: string[]; tarjetas: Card[] }
export type PullRequest = { numero: number; titulo: string; url: string; borrador: boolean; checks: string }
export type WorkflowRun = { nombre: string; evento: string; resultado: string | null; fecha: string; url: string }
export type Department = { id: string; nombre: string; estado: string }
export type Piece = { id: string; dueno: string; usada_por: string[] }
export type Hidden = { id: string; nombre: string }
export type Changes = { status: string; files: string[]; snapshot: string; branch: string }

async function call<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api/${path}`, body === undefined ? {} : {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const data = await response.json().catch(() => ({ error: `HTTP ${response.status}` }))
  if (!response.ok) throw new Error(data.error ?? `HTTP ${response.status}`)
  return data as T
}

const id = encodeURIComponent

export const api = {
  projects: () => call<Project[]>('proyectos'),
  departments: () => call<Department[]>('departamentos'),
  pieces: () => call<Piece[]>('piezas'),
  hidden: () => call<Hidden[]>('ocultos'),
  agents: () => call<Record<string, boolean>>('agentes'),
  permissions: () => call<Permission[]>('permisos'),
  runs: () => call<RunSummary[]>('ejecuciones'),
  run: (runId: string) => call<RunDetail>(`ejecuciones/${id(runId)}`),
  fullOutput: (runId: string) => call<{ salida: string }>(`ejecuciones/${id(runId)}/output`),
  changes: (runId: string) => call<Changes>(`ejecuciones/${id(runId)}/changes`),
  rooms: () => call<Room[]>('pedidos'),
  room: (roomId: string) => call<Room>(`pedidos/${id(roomId)}`),
  check: (p: string) => call<Check>(`p/${id(p)}/check`),
  board: (p: string) => call<Board>(`p/${id(p)}/tablero`),
  prs: (p: string) => call<PullRequest[]>(`p/${id(p)}/prs`),
  actions: (p: string) => call<WorkflowRun[]>(`p/${id(p)}/actions`),

  decide: (permId: string, verdict: 'permitir' | 'denegar') => call<{ estado: string }>(`permisos/${id(permId)}/${verdict}`, {}),
  hide: (p: string) => call(`ocultar/${id(p)}`, {}),
  show: (p: string) => call(`mostrar/${id(p)}`, {}),
  assign: (p: string, agente: string, prompt: string) => call<{ id: string }>(`p/${id(p)}/encargar`, { agente, prompt }),
  propose: (p: string, cambios: Record<string, string>) =>
    call<{ numero: number; url: string; cambios: Record<string, string> }>(`p/${id(p)}/proponer`, { cambios }),
  merge: (p: string, pr: number) => call(`p/${id(p)}/fusionar/${pr}`, {}),
  continueRun: (runId: string, prompt: string) => call<{ id: string }>(`ejecuciones/${id(runId)}/continuar`, { prompt }),
  stopRun: (runId: string) => call(`ejecuciones/${id(runId)}/parar`, {}),
  evaluate: (runId: string, body: Partial<Evaluation>) => call<Evaluation>(`ejecuciones/${id(runId)}/evaluar`, body),
  rejectRun: (runId: string) => call(`ejecuciones/${id(runId)}/rechazar`, {}),
  discardRun: (runId: string) => call(`ejecuciones/${id(runId)}/descartar`, {}),
  publishRun: (runId: string, branch: string, title: string, snapshot: string) =>
    call<{ url: string }>(`ejecuciones/${id(runId)}/publish`, { branch, title, snapshot }),
  openRoom: (coordinador: string, pedido: Order) => call<{ id: string }>('pedidos', { coordinador, pedido }),
  roomAction: (roomId: string, action: string, body: Record<string, unknown> = {}) => call(`pedidos/${id(roomId)}/${action}`, body),
}
