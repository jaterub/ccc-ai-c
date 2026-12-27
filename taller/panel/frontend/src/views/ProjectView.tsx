import { useState } from 'react'
import { api, type Check, type Project, type Task } from '../api'
import { mergeQuestion } from '../format'
import { ActionError, Async, go, useAction, useData } from '../hooks'

const TABS = { check: 'Check', tablero: 'Kanban', prs: 'PR', actions: 'Actions', encargar: 'Encargar' } as const
type Tab = keyof typeof TABS
const NEXT: Record<string, string> = { '☐': '⏳', '⏳': '✅', '✅': '⏸️', '⏸️': '☐' }

export function ProjectView({ project, tab, onChange }: { project: Project; tab: string; onChange: () => void }) {
  const current: Tab = tab in TABS ? (tab as Tab) : 'check'
  const { busy, error, run } = useAction()
  const hide = async () => {
    if (await run(() => api.hide(project.id), `¿Quitar ${project.nombre} del panel? La carpeta y GitHub no cambian; se recupera en Ajustes.`)) {
      onChange()
      go('hoy')
    }
  }
  return (
    <div className="card">
      <div className="row">
        <h1>{project.nombre}</h1>
        <span className="muted">{project.repo ?? 'sin repo'}</span>
        <button type="button" className="push quiet" disabled={busy} onClick={hide}>Quitar del panel</button>
      </div>
      {error && <ActionError message={error} />}
      <div className="row tabs" role="tablist">
        {(Object.keys(TABS) as Tab[]).map((t) => (
          <a key={t} role="tab" aria-selected={t === current} href={`#p:${encodeURIComponent(project.id)}${t === 'check' ? '' : `/${t}`}`}>{TABS[t]}</a>
        ))}
      </div>
      {current === 'check' && <CheckTab project={project} />}
      {current === 'tablero' && <BoardTab project={project} />}
      {current === 'prs' && <PrsTab project={project} />}
      {current === 'actions' && <ActionsTab project={project} />}
      {current === 'encargar' && <AssignTab project={project} />}
    </div>
  )
}

const derived = (statuses: string[]) =>
  statuses.every((s) => s === '✅') ? '✅' : statuses.some((s) => s === '✅' || s === '⏳') ? '⏳' : statuses.every((s) => s === '⏸️') ? '⏸️' : '☐'

function CheckTab({ project }: { project: Project }) {
  const { load } = useData(() => api.check(project.id), `check-${project.id}`)
  const [changes, setChanges] = useState<Record<string, string>>({})
  const [result, setResult] = useState('')
  const { busy, error, run } = useAction()

  const status = (t: Task) => changes[t.id] ?? t.status
  const toggle = (t: Task) => {
    const next = NEXT[status(t)] ?? '☐'
    setChanges((c) => {
      const copy = { ...c }
      if (next === t.status) delete copy[t.id]
      else copy[t.id] = next
      return copy
    })
    setResult('')
  }
  const propose = async () => {
    if (!Object.keys(changes).length) return setResult('Cambia algún estado primero')
    setResult('Creando el PR en GitHub…')
    let url = ''
    if (await run(async () => { const r = await api.propose(project.id, changes); url = `#${r.numero} ${r.url}` })) {
      setChanges({})
      setResult(`PR ${url} abierto. Fusiónalo desde la pestaña PR.`)
    } else setResult('')
  }
  const line = (t: Task) => (
    <div key={t.id} className="row line">
      <button type="button" className="status" aria-label={`Estado de ${t.id}: ${status(t)}`} onClick={() => toggle(t)}>{status(t)}</button>
      <span>{t.id} {t.title}</span>
    </div>
  )
  return (
    <Async load={load}>
      {(check: Check) => (
        <>
          {check.padres.map((x) => (
            <div key={x.id}>
              <h3>{derived(x.children.map(status))} {x.id} · {x.title}</h3>
              {x.groups.length ? (
                <>
                  {x.groups.map((g) => (
                    <div key={g.id}>
                      <div className="muted">{derived(g.children.map(status))} {g.id} {g.title}</div>
                      {g.children.map(line)}
                    </div>
                  ))}
                  {x.children.filter((t) => !t.group).map(line)}
                </>
              ) : x.children.map(line)}
            </div>
          ))}
          <div className="row">
            <button type="button" className="primary" disabled={busy} onClick={propose}>Proponer cambio (PR)</button>
            <span className="muted">{result}</span>
          </div>
          {error && <ActionError message={error} />}
        </>
      )}
    </Async>
  )
}

function BoardTab({ project }: { project: Project }) {
  const { load } = useData(() => api.board(project.id), `board-${project.id}`)
  return (
    <Async load={load}>
      {(d) => (
        <>
          <p className="muted">Tablero «{d.titulo}» · {d.tarjetas.length} tarjetas. Lo escribe la sincronización del repo, no el panel.</p>
          <div className="board">
            {d.columnas.map((c) => {
              const cards = d.tarjetas.filter((t) => t.columna === c)
              return (
                <div key={c} className="column">
                  <h3>{c} · {cards.length}</h3>
                  {cards.length ? cards.map((t, i) => (
                    <div key={`${t.number}-${i}`} className="tile">
                      {t.number && t.url ? <a href={t.url} target="_blank" rel="noreferrer">{t.tipo === 'PullRequest' ? 'PR ' : ''}#{t.number}</a> : <span className="muted">borrador</span>} {t.title}
                      {t.repo && t.repo.toLowerCase() !== d.repo.toLowerCase() && <span className="muted"> {t.repo}</span>}
                    </div>
                  )) : <p className="muted">vacía</p>}
                </div>
              )
            })}
          </div>
        </>
      )}
    </Async>
  )
}

function PrsTab({ project }: { project: Project }) {
  const { load, reload } = useData(() => api.prs(project.id), `prs-${project.id}`)
  const { busy, error, run } = useAction()
  const merge = async (numero: number, title: string, checks: string) => {
    if (await run(() => api.merge(project.id, numero), mergeQuestion(project.nombre, numero, title, checks))) {
      reload()
      go(`p:${encodeURIComponent(project.id)}/actions`)
    }
  }
  return (
    <Async load={load}>
      {(prs) => (
        <>
          {prs.length ? prs.map((r) => (
            <div key={r.numero} className="row line">
              <span>{r.checks || '—'}</span>
              <a href={r.url} target="_blank" rel="noreferrer">#{r.numero}</a>
              <span className="grow">{r.titulo}{r.borrador && <span className="muted"> borrador</span>}</span>
              <button type="button" className="primary" disabled={busy} onClick={() => merge(r.numero, r.titulo, r.checks || '—')}>Fusionar</button>
            </div>
          )) : <p className="muted">Ninguno</p>}
          {error && <ActionError message={error} />}
        </>
      )}
    </Async>
  )
}

function ActionsTab({ project }: { project: Project }) {
  const { load } = useData(() => api.actions(project.id), `actions-${project.id}`)
  return (
    <>
      <p className="muted">Tras fusionar un cambio de check, la sincronización tarda alrededor de un minuto. Cuando salga ✅, pulsa Actualizar y mira el Kanban.</p>
      <Async load={load}>
        {(runs) => runs.map((r, i) => (
          <div key={`${r.url}-${i}`} className="row line">
            <span>{r.resultado === 'success' ? '✅' : r.resultado ? '❌' : '⏳'}</span>
            <a className="grow" href={r.url} target="_blank" rel="noreferrer">{r.nombre}</a>
            <span className="muted">{r.evento} · {r.fecha.slice(0, 16).replace('T', ' ')}</span>
          </div>
        ))}
      </Async>
    </>
  )
}

const AGENT_NAMES: Record<string, string> = { coordinador: 'Coordinador (prepara el encargo)', claude: 'Claude Code', codex: 'Codex' }

export function AssignTab({ project }: { project: Project }) {
  const { load } = useData(api.agents, 'agents')
  const [agent, setAgent] = useState('')
  const [prompt, setPrompt] = useState('')
  const { busy, error, run, setError } = useAction()
  const launch = async (installed: Record<string, boolean>) => {
    const chosen = agent || (installed.coordinador ? 'coordinador' : '')
    if (!chosen) return setError('No hay ningún agente instalado')
    if (!prompt.trim()) return setError('Escribe el encargo primero')
    let runId = ''
    if (await run(async () => { runId = (await api.assign(project.id, chosen, prompt)).id }, `¿Lanzar el encargo con ${chosen} en ${project.nombre}?`)) go(`ej:${runId}`)
  }
  return (
    <Async load={load}>
      {(installed) => (
        <>
          <p className="muted">El coordinador prepara el pedido y tú lo apruebas. Claude Code y Codex empiezan a trabajar al lanzarlo.</p>
          <fieldset className="row">
            <legend className="muted">Agente</legend>
            {Object.entries(installed).map(([name, ok]) => (
              <label key={name}>
                <input type="radio" name="agent" value={name} disabled={!ok}
                  checked={(agent || (installed.coordinador ? 'coordinador' : '')) === name} onChange={() => setAgent(name)} />
                {' '}{AGENT_NAMES[name] ?? name}{!ok && <span className="muted"> (no instalado)</span>}
              </label>
            ))}
          </fieldset>
          <textarea rows={12} value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="Pega aquí el encargo para este proyecto" aria-label="Encargo" />
          <div className="row"><button type="button" className="primary" disabled={busy} onClick={() => launch(installed)}>Lanzar encargo</button></div>
          {error && <ActionError message={error} />}
        </>
      )}
    </Async>
  )
}
