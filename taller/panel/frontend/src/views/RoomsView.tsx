import { useEffect, useState } from 'react'
import { api, type Room, type RunDetail } from '../api'
import { agentName, ORDER_LABELS, readCoordinator, ROOM_STATES, short, spendingText, splitCodex, stopQuestion } from '../format'
import { ActionError, Async, useAction, useData } from '../hooks'
import { Steps } from './Steps'

export function RoomsList() {
  const { load } = useData(api.rooms, 'rooms')
  return (
    <div className="card">
      <h2>Pedidos</h2>
      <p className="muted">Con loop de revisión: un agente ejecuta y el coordinador comprueba.</p>
      <Async load={load}>
        {(rooms) => rooms.length ? rooms.map((r) => (
          <div key={r.id} className="row line"><a href={`#sala:${encodeURIComponent(r.id)}`}>{short(r.pedido.que)}</a> <span className="muted">{ROOM_STATES[r.estado] ?? r.estado}</span></div>
        )) : <p className="muted">Ninguno. Haz un encargo al coordinador para empezar uno.</p>}
      </Async>
    </div>
  )
}

type Verdict = { cumple: boolean; motivo?: string; faltas?: string[] }

function CoordinatorAnswer({ room, run }: { room: Room; run: RunDetail | null }) {
  const parsed = readCoordinator(run?.salida ?? '')
  let verdict = room.mensajes.findLast((m) => m.agente === 'A' && m.ejecucion === room.ejecuciones.A.at(-1))?.json as Verdict | undefined
  if (!verdict) {
    try {
      verdict = (parsed?.encargo ?? JSON.parse((parsed?.resultado ?? run?.salida ?? '').replace(/^\s*```json\s*|```\s*$/g, ''))) as Verdict
    } catch { verdict = undefined }
  }
  if (typeof verdict?.cumple === 'boolean') {
    return (
      <div className="out">
        <div><b>Cumple:</b> {verdict.cumple ? 'Sí' : 'No'}</div>
        <div><b>Motivo:</b> {verdict.motivo}</div>
        <div><b>Faltas:</b> {verdict.faltas?.length ? <ul>{verdict.faltas.map((f) => <li key={f}>{f}</li>)}</ul> : 'Ninguna'}</div>
      </div>
    )
  }
  const text = parsed ? parsed.texto : run?.salida ?? ''
  return <div className="out">{text && !/^\s*[[{`]/.test(text) ? text : run?.estado === 'en curso' ? 'Revisando…' : room.error ? 'No hay una respuesta válida del coordinador.' : 'Pedido preparado para aprobar.'}</div>
}

export function RoomView({ roomId }: { roomId: string }) {
  const [poll, setPoll] = useState<number | undefined>(undefined)
  const { load, reload } = useData(async () => {
    const room = await api.room(roomId)
    const turns = await Promise.all((['A', 'B'] as const).map((role) => {
      const last = room.ejecuciones[role].at(-1)
      return last ? api.run(last) : null
    }))
    return { room, a: turns[0], b: turns[1] }
  }, `room-${roomId}`, poll)
  const { busy, error, run } = useAction()
  const [messages, setMessages] = useState<Record<string, string>>({ A: '', B: '' })

  useEffect(() => {
    if (load.status === 'ready') {
      const r = load.data.room
      setPoll(r.pendiente && !r.error && !r.parado ? 3000 : undefined)
    }
  }, [load])

  const act = async (name: string, body: Record<string, unknown> = {}, question?: string) => {
    if (await run(() => api.roomAction(roomId, name, body), question)) reload()
  }

  return (
    <Async load={load}>
      {({ room: r, a, b }) => {
        const canStop = (role: string) => Boolean(r.pendiente) && r.pendiente === role && (role === 'A' ? a : b)?.estado === 'en curso' && !r.parado
        const publish = async () => {
          const last = r.ejecuciones.B.at(-1)
          if (!last) return
          const done = await run(async () => {
            const changes = await api.changes(last)
            if (!window.confirm(`¿Publicar como PR?\n${changes.status}\n${changes.files.join('\n')}`)) return
            await api.roomAction(roomId, 'publicar', { branch: changes.branch, snapshot: changes.snapshot, title: `Pedido ${r.pedido.id}: ${r.pedido.que.split(/[.\n]/)[0]}`.slice(0, 80) })
          })
          if (done) reload()
        }
        const column = (role: 'A' | 'B', e: RunDetail | null) => {
          const canContinue = r.pendiente === role && e?.estado !== 'en curso'
          const bSummary = r.mensajes.findLast((m) => m.agente === 'B')?.json.resumen
          return (
            <section className="card">
              <h2>{role === 'A' ? 'Coordinador' : agentName(r.pedido.para)}</h2>
              <div className="muted">{role === 'A' ? 'Prepara y revisa. No cambia archivos.' : 'Ejecuta en una copia aparte del proyecto.'}</div>
              <div>{e?.estado ?? 'Sin iniciar'}</div>
              {role === 'A' ? <CoordinatorAnswer room={r} run={e} /> : (
                <>
                  <div className="out">{typeof bSummary === 'string' ? bSummary : splitCodex(e?.salida ?? '')?.final || (e ? (e.estado === 'en curso' ? 'Trabajando…' : 'Sin respuesta final') : 'Esperando aprobación')}</div>
                  <details><summary>Registro completo</summary><div className="muted">{e?.workspace?.folder}</div><pre className="out">{e?.salida ?? ''}</pre></details>
                </>
              )}
              {canContinue && (
                <>
                  <textarea aria-label={`Mensaje para ${role === 'A' ? 'el coordinador' : agentName(r.pedido.para)}`} placeholder="Continuar la sesión" value={messages[role]}
                    onChange={(ev) => setMessages({ ...messages, [role]: ev.target.value })} />
                  <button type="button" disabled={busy} onClick={() => act('continuar', { agente: role, prompt: messages[role] })}>Continuar</button>
                </>
              )}
              {canStop(role) && <button type="button" disabled={busy} onClick={() => act('parar', {}, stopQuestion(r.pedido.que, r.proyecto.nombre))}>Parar</button>}
            </section>
          )
        }
        return (
          <div className="card">
            <h1>{short(r.pedido.que)}</h1>
            <p>{r.proyecto.nombre} · {ROOM_STATES[r.estado] ?? r.estado}</p>
            <Steps room={r} />
            <div>Gasto: {spendingText(r.gasto)} de un límite de {r.pedido.presupuesto_tokens?.toLocaleString('es-ES') ?? 'Sin dato'} (avisa, no corta){r.gasto.sin_dato ? ` · ${r.gasto.sin_dato} ejecuciones sin dato` : ''}</div>
            <div className="room">
              {column('A', a)}
              <section className="card">
                <h2>Pedido</h2>
                <div className="card inset">
                  {ORDER_LABELS.map(([k, label]) => {
                    const v = r.pedido[k]
                    const text = Array.isArray(v) ? v.join('\n') || 'Ninguno' : String(v ?? '')
                    return <div key={k}><div className="muted">{label}</div><div className="wrap">{text}</div></div>
                  })}
                </div>
                <div className="row">
                  {r.estado === 'preparado' && !r.parado && <button type="button" className="primary" disabled={busy} onClick={() => act('aprobar')}>Aprobar y lanzar</button>}
                  {r.pendiente && canStop(r.pendiente) && <button type="button" disabled={busy} onClick={() => act('parar', {}, stopQuestion(r.pedido.que, r.proyecto.nombre))}>Parar</button>}
                  {r.estado === 'no_cumple' && !r.parado && <button type="button" className="primary" disabled={busy} onClick={() => act('devolver')}>Devolver al agente</button>}
                  {r.estado === 'cumple' && !r.parado && <button type="button" className="primary" disabled={busy} onClick={publish}>Publicar como PR</button>}
                  {(!r.pendiente || r.parado) && <button type="button" className="quiet" disabled={busy} onClick={() => act('descartar', {}, '¿Descartar este pedido y su carpeta de trabajo?')}>Descartar</button>}
                  {r.error && r.pendiente && <button type="button" disabled={busy} onClick={() => act('reintentar')}>Reintentar</button>}
                </div>
                {r.pr_url && <a href={r.pr_url} target="_blank" rel="noreferrer">Abrir PR</a>}
                {error && <ActionError message={error} />}
                {r.error && <p className="error">{r.error}</p>}
                <details>
                  <summary>Detalles técnicos</summary>
                  <div className="muted">Mensajes entre los agentes</div><pre className="out">{JSON.stringify(r.mensajes, null, 2)}</pre>
                  <div className="muted">Resultado de la comprobación</div><pre className="out">{JSON.stringify(r.comprobacion ?? {}, null, 2)}</pre>
                </details>
              </section>
              {column('B', b)}
            </div>
          </div>
        )
      }}
    </Async>
  )
}
