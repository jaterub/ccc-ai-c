import type { ReactNode } from 'react'
import { api, type Project, type PullRequest, type Room, type RunSummary } from '../api'
import { agentName, ago, mergeQuestion, short, stopQuestion } from '../format'
import { ActionError, useAction, useData } from '../hooks'
import { ProjectCard } from './ProjectsView'
import { Steps } from './Steps'

type Waiting = { key: string; title: string; why: string; action: ReactNode }

const CLOSED = ['publicado', 'descartado']
const ready = (pr: PullRequest) => !pr.borrador && (pr.checks === '✅' || pr.checks === '—' || !pr.checks)

// What a room needs from you, or null when it does not need anything.
function roomQuestion(r: Room): [title: string, why: string] | null {
  const name = `«${short(r.pedido.que)}»`
  if (CLOSED.includes(r.estado)) return null
  if (r.error) return [`Revisar un fallo en ${name}`, r.error]
  if (r.parado) return [`Continuar o descartar ${name}`, 'El pedido está parado.']
  if (r.estado === 'preparado') return [`Aprobar ${name}`, `Lo hará ${agentName(r.pedido.para)}. Puede cambiar: ${r.pedido.puede_tocar.join(', ') || 'nada'}.`]
  if (r.estado === 'cumple') return [`Publicar ${name}`, 'El coordinador lo ha revisado y cumple.']
  if (r.estado === 'no_cumple') return [`Decidir si se devuelve ${name}`, `El coordinador dice que no cumple. Devoluciones: ${r.vueltas} de 2.`]
  return null
}

export function TodayView({ projects, permissions }: { projects: Project[]; permissions: number }) {
  const rooms = useData(api.rooms, 'rooms', 10000)
  const runs = useData(api.runs, 'runs', 10000)
  const withRepo = projects.filter((p) => p.repo)
  // One project failing must not hide the others.
  const prs = useData(() => Promise.all(withRepo.map((p) => api.prs(p.id)
    .then((list) => ({ p, list, error: '' }))
    .catch((e: unknown) => ({ p, list: [] as PullRequest[], error: e instanceof Error ? e.message : String(e) })))),
  `today-prs-${withRepo.map((p) => p.id).join()}`, 120000)
  const { busy, error, run } = useAction()

  const roomList = rooms.load.status === 'ready' ? rooms.load.data : []
  const runList = runs.load.status === 'ready' ? runs.load.data : []
  const prBlocks = prs.load.status === 'ready' ? prs.load.data : []
  const loading = [rooms, runs, prs].some((x) => x.load.status === 'loading')
  const failures = [
    ...[rooms, runs].flatMap((x) => (x.load.status === 'error' ? [x.load.message] : [])),
    ...prBlocks.filter((b) => b.error).map((b) => `PR de ${b.p.nombre}: ${b.error}`),
  ]

  const review = (href: string) => <a className="button primary" href={href}>Revisar</a>
  const merge = async (p: Project, pr: PullRequest) => {
    if (await run(() => api.merge(p.id, pr.numero), mergeQuestion(p.nombre, pr.numero, pr.titulo, pr.checks || '—'))) prs.reload()
  }
  const waiting: Waiting[] = [
    ...roomList.flatMap((r) => {
      const question = roomQuestion(r)
      return question ? [{ key: `room-${r.id}`, title: question[0], why: `${r.proyecto.nombre}. ${question[1]}`, action: review(`#sala:${encodeURIComponent(r.id)}`) }] : []
    }),
    ...runList.filter((e) => e.pedido_por_decidir).map((e) => ({
      key: `run-${e.id}`, title: 'Revisar un pedido preparado', why: `${e.proyecto}. El coordinador lo dejó listo ${ago(e.inicio)}.`, action: review(`#ej:${encodeURIComponent(e.id)}`),
    })),
    ...prBlocks.flatMap(({ p, list }) => list.filter(ready).map((pr) => ({
      key: `pr-${p.id}-${pr.numero}`, title: `Fusionar «${short(pr.titulo)}»`,
      why: `${p.nombre}, PR ${pr.numero}. ${pr.checks === '✅' ? 'Todas las comprobaciones están bien.' : 'No tiene comprobaciones automáticas.'}`,
      action: (
        <>
          <a className="button" href={pr.url} target="_blank" rel="noreferrer">Ver cambios</a>
          <button type="button" className="primary" disabled={busy} onClick={() => merge(p, pr)}>Fusionar</button>
        </>
      ),
    }))),
  ]
  const notReady = prBlocks.flatMap(({ p, list }) => list.filter((pr) => !ready(pr)).map((pr) => ({ p, pr })))
  const total = waiting.length + permissions
  const row = (w: Waiting) => (
    <div key={w.key} className="decision">
      <div className="grow"><b>{w.title}</b><div>{w.why}</div></div>
      <div className="row">{w.action}</div>
    </div>
  )

  const activeRooms = roomList.filter((r) => r.pendiente && !r.error && !r.parado && !CLOSED.includes(r.estado))
  const inRoom = new Set(roomList.flatMap((r) => [...r.ejecuciones.A, ...r.ejecuciones.B]))
  const alone = runList.filter((e) => e.estado === 'en curso' && !inRoom.has(e.id))
  const stopRoom = async (r: Room) => { if (await run(() => api.roomAction(r.id, 'parar'), stopQuestion(r.pedido.que, r.proyecto.nombre))) { rooms.reload(); runs.reload() } }
  const stopRun = async (e: RunSummary) => { if (await run(() => api.stopRun(e.id), stopQuestion(e.total_mision?.titulo ?? e.id, e.proyecto))) runs.reload() }

  return (
    <>
      <div className="row title">
        <h1 className="grow">{total ? `${total} ${total === 1 ? 'cosa espera' : 'cosas esperan'} tu decisión` : loading ? 'Comprobando…' : 'Nada espera tu decisión'}</h1>
        <a className="button primary" href="#encargar">Nuevo encargo</a>
      </div>
      {error && <ActionError message={error} />}
      {failures.map((f) => <p key={f} className="error" role="alert">No se ha podido leer todo. {f}</p>)}

      {(waiting.length > 0 || notReady.length > 0) && (
        <section className="decisions" aria-label="Por decidir">
          <h2>Por decidir</h2>
          {waiting.slice(0, 5).map(row)}
          {waiting.length > 5 && <details><summary>Ver {waiting.length - 5} más</summary>{waiting.slice(5).map(row)}</details>}
          {notReady.length > 0 && (
            <details>
              <summary>{notReady.length} PR aún sin terminar</summary>
              {notReady.map(({ p, pr }) => (
                <div key={`${p.id}-${pr.numero}`}><a href={pr.url} target="_blank" rel="noreferrer">{short(pr.titulo)}</a> · {p.nombre} · {pr.borrador ? 'borrador' : pr.checks === '❌' ? 'falla una comprobación' : 'comprobaciones en curso'}</div>
              ))}
            </details>
          )}
        </section>
      )}

      <section aria-label="En marcha">
        <h2>En marcha</h2>
        {!activeRooms.length && !alone.length && <p className="muted">{loading ? 'Cargando…' : 'Ningún agente está trabajando.'}</p>}
        {activeRooms.map((r) => (
          <div key={r.id} className="card">
            <div className="row">
              <div className="grow"><a href={`#sala:${encodeURIComponent(r.id)}`}><b>{short(r.pedido.que)}</b></a><div className="muted">{r.proyecto.nombre}</div></div>
              <button type="button" disabled={busy} onClick={() => stopRoom(r)}>Parar</button>
            </div>
            <Steps room={r} />
          </div>
        ))}
        {alone.map((e) => (
          <div key={e.id} className="card row">
            <div className="grow">
              <a href={`#ej:${encodeURIComponent(e.id)}`}><b>{short(e.total_mision?.titulo ?? e.id)}</b></a>
              <div className="muted">{e.proyecto}, {ago(e.inicio)}. {e.agente === 'coordinador' ? 'El coordinador prepara el pedido.' : `${agentName(e.agente)} trabaja solo, sin loop de revisión.`}</div>
            </div>
            <button type="button" disabled={busy} onClick={() => stopRun(e)}>Parar</button>
          </div>
        ))}
      </section>

      <section aria-label="Tus proyectos">
        <div className="row"><h2 className="grow">Tus proyectos</h2>{projects.length > 4 && <a href="#proyectos">Ver los {projects.length}</a>}</div>
        <div className="grid cards">{projects.slice(0, 4).map((p) => <ProjectCard key={p.id} project={p} />)}</div>
      </section>
    </>
  )
}
