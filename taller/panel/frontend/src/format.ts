import type { MissionTotal, Order, Spending } from './api'

export const spendingText = (e: Spending) =>
  `${e.tokens == null ? 'Sin dato' : `${e.tokens.toLocaleString('es-ES')} tokens`}` +
  `${e.tokens_cache == null ? '' : ` · caché: ${e.tokens_cache.toLocaleString('es-ES')}`}` +
  `${e.coste_usd == null ? '' : ` · $${e.coste_usd.toFixed(6)}`}` +
  `${e.sobre_presupuesto ? ' · sobre presupuesto' : ''}`

export const duration = (s: number | null | undefined) => s == null ? 'Sin dato' : s < 60 ? `${s} s`
  : s < 3600 ? `${Math.floor(s / 60)} min ${s % 60} s` : `${Math.floor(s / 3600)} h ${Math.floor((s % 3600) / 60)} min`

export const missionStatus = (t: MissionTotal | undefined, running: boolean) => {
  if (running) return 'En curso'
  const ev = t?.evaluacion
  if (!ev) return 'Sin evaluar'
  if (ev.cumplimiento === 'bloqueada') return 'Bloqueada'
  const nota = ev.nota == null ? 'sin nota' : `${ev.nota}/100${ev.completa ? '' : ` provisional (${ev.cobertura} %)`}`
  return ev.aceptada === true ? `✅ Aceptada · ${nota}` : ev.aceptada === false ? `❌ Rechazada · ${nota}` : nota
}

export const missionExtras = (t: MissionTotal) => [
  t.reintentos ? `${t.reintentos} ${t.reintentos === 1 ? 'reintento' : 'reintentos'}` : '',
  t.aprobaciones ? `${t.aprobaciones} aprobaciones` : '',
  t.denegaciones ? `${t.denegaciones} denegaciones` : '',
  t.correctivas ? `${t.correctivas} correctivas` : '',
  t.presupuesto === 'superado' ? 'presupuesto superado (detectado al terminar)' : t.presupuesto === 'desconocido' ? 'presupuesto: consumo desconocido' : '',
].filter(Boolean).join(' · ')

// The order fields and agents, in words. The server keeps its own names.
export const ORDER_LABELS: [key: keyof Order, label: string][] = [
  ['que', 'Qué hay que hacer'], ['para', 'Quién lo hace'], ['puede_tocar', 'Qué puede cambiar'], ['leer', 'Qué debe leer'],
  ['comprobacion', 'Cómo se comprueba'], ['presupuesto_tokens', 'Límite de tokens (avisa, no corta)'], ['entrega', 'Qué debe entregar'],
  ['de', 'Quién lo pide'], ['id', 'Identificador'],
]
export const agentName = (agent: string) => ({ codex: 'Codex', claude: 'Claude Code', coordinador: 'Coordinador' })[agent] ?? agent
export const ROOM_STATES: Record<string, string> = {
  preparado: 'espera tu aprobación', aprobado: 'aprobado', en_ejecucion: 'en ejecución', en_revision: 'en revisión',
  cumple: 'cumple, listo para publicar', no_cumple: 'no cumple', publicado: 'publicado', descartado: 'descartado',
}
export const plain = (text: string) => text.replace(/[`*]/g, '')
export const short = (text: string) => {
  const line = plain(text).trim().split(/\r?\n/)[0]
  return line.length > 90 ? `${line.slice(0, 89).trimEnd()}…` : line
}

export const ago = (iso: string) => {
  const minutes = Math.round((Date.now() - new Date(iso).getTime()) / 60000)
  if (minutes < 60) return `hace ${minutes} min`
  if (minutes < 2880) return `hace ${Math.round(minutes / 60)} h`
  return `hace ${Math.round(minutes / 1440)} d`
}

export type Step = { tipo: string; lineas: string[] }

// Splits `codex exec` output by its fixed markers; returns null for agents without them (e.g. Claude Code).
export function splitCodex(output: string): { final: string; steps: Step[] } | null {
  const lines = output.split(/\r?\n/)
  if (!lines.some((l) => l.startsWith('OpenAI Codex')) && !lines.includes('tokens used') && !(lines.includes('exec') && lines.includes('codex'))) return null
  const markers = ['user', 'codex', 'exec', 'apply patch', 'tokens used']
  const steps: Step[] = []
  let current: Step | null = null
  for (const line of lines) {
    if (current?.tipo !== 'tokens used' && markers.includes(line)) {
      current = { tipo: line, lineas: [] }
      steps.push(current)
    } else if (current) current.lineas.push(line)
  }
  const notes = steps.filter((s) => s.tipo === 'codex')
  const tokens = steps.findLast((s) => s.tipo === 'tokens used')
  const lastPatch = steps.findLast((s) => s.tipo === 'apply patch')
  const final = (tokens
    ? tokens.lineas.join('\n').replace(/^[\t ]*\d[\d.,]*[\t ]*(?:\r?\n|$)/, '')
    : (notes.at(-1)?.lineas ?? []).join('\n')).trim()
  return {
    final,
    steps: steps.filter((s) => !['user', 'tokens used'].includes(s.tipo) && s !== notes.at(-1) && (s.tipo !== 'apply patch' || s === lastPatch)),
  }
}

function splitCommands(input: string) {
  let cmd = input.trim()
  if ((cmd[0] === '"' || cmd[0] === "'") && cmd.at(-1) === cmd[0]) cmd = cmd.slice(1, -1)
  const commands: string[] = []
  let quote: string | null = null
  let start = 0
  for (let i = 0; i < cmd.length; i++) {
    const c = cmd[i]
    if (c === '`') { i++; continue }
    if (quote) {
      if (c === quote) { if (cmd[i + 1] === quote) i++; else quote = null }
    } else if (c === '"' || c === "'") quote = c
    else if (c === ';' || c === '\n' || (c === '&' && cmd[i + 1] === '&')) {
      commands.push(cmd.slice(start, i))
      if (c === '&') i++
      start = i + 1
    }
  }
  commands.push(cmd.slice(start))
  return commands.map((c) => c.trim().replace(/^["']+/, '')).filter(Boolean)
}

// Turns a shell command into what it does, in words.
export function describeCommand(cmd: string) {
  const done: string[] = []
  const read: string[] = []
  for (const c of splitCommands(cmd)) {
    const w = c.toLowerCase()
    if (w.startsWith('$')) done.push('Script')
    else if (/^get-content|^cat\b|^type\b/.test(w)) read.push(...(c.match(/[\w\-./\\]+\.\w{1,5}\b/g) ?? []).map((f) => f.split(/[\\/]/).pop() ?? f))
    else if (/^git (fetch|pull)/.test(w)) done.push('Actualizar desde GitHub')
    else if (/^git (diff|show)/.test(w)) done.push('Ver cambios')
    else if (/^git (commit|push|switch|checkout|add)/.test(w)) done.push('Guardar en Git')
    else if (w.startsWith('git ')) done.push('Revisar estado de Git')
    else if (/^(rg --files|get-childitem|ls\b|dir\b)/.test(w)) done.push('Listar archivos')
    else if (/^(rg|select-string|grep)\b/.test(w)) done.push('Buscar texto')
    else if (/parse_canonical|validar_check|ccc_sync/.test(w)) done.push('Validar')
    else if (/pytest|unittest/.test(w)) done.push('Ejecutar pruebas')
    else if (/^(python|py|uv)\b/.test(w)) done.push('Ejecutar Python')
    else if (/^gh\b/.test(w)) done.push('Consultar GitHub')
    else if (/^(get-location|cd|set-location|if\b)/.test(w)) continue
    else done.push(c.split(/\s/)[0])
  }
  if (done.some((d) => d === 'Validar' || d === 'Ejecutar pruebas')) done.splice(done.indexOf('Ejecutar Python') >>> 0, 1)
  if (read.length) done.unshift(`Leer ${[...new Set(read)].join(', ')}`)
  return [...new Set(done)].join(' · ') || 'Comando'
}

export type CoordinatorReply = { texto: string; resultado: string; encargo: Record<string, unknown> | null }

// The coordinator answers in JSON (--output-format json) with a ```json block holding the order.
export function readCoordinator(output: string): CoordinatorReply | null {
  let parsed: { result?: string }
  try { parsed = JSON.parse(output.trim()) } catch { return null }
  const texto = parsed.result ?? ''
  const match = texto.match(/```json\s*([\s\S]*?)```/)
  let encargo: Record<string, unknown> | null = null
  try { encargo = match ? JSON.parse(match[1]) : null } catch { encargo = null }
  return { texto: texto.replace(/```json[\s\S]*?```/, '').trim(), resultado: texto, encargo }
}

export const stopQuestion = (title: string, project: string) => `¿Parar «${short(title)}» en ${project}?`

export const mergeQuestion = (project: string, pr: number, title: string, checks: string) => {
  const state: Record<string, string> = { '⏳': 'en curso', '❌': 'alguno falla', '—': 'sin checks' }
  return `¿Fusionar en main de ${project} el PR #${pr}, «${title}»?` + (checks === '✅' ? '' : `\nAviso: checks ${checks} (${state[checks] ?? 'desconocidos'}).`)
}
