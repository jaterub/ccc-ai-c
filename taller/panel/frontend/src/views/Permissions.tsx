import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { api, type Permission } from '../api'
import { useData } from '../hooks'

// "done" is empty while the request waits for an answer.
type Card = { permission: Permission; done: string; error: string }

const PAUSE_MS = 1500

// Shows every field in full: whoever approves must see exactly what will run.
// The server already made hidden characters visible. No inner scroll: the buttons come after the whole text.
const Detail = ({ detalle }: { detalle: Permission['detalle'] }) => detalle.map((d, i) => (
  <div key={i}>
    <span className="muted literal">{d.campo}{d.lineas > 15 && ` · ${d.lineas} líneas, ${d.caracteres} caracteres`}</span>
    {d.raro && <p className="error">⚠️ Contiene caracteres invisibles o huecos largos. Se muestran entre ⟦ ⟧.</p>}
    <div className="out full literal">{d.texto}</div>
  </div>
))

// Polls pending permissions every 3 s. Cards never move on their own: an answered or expired one stays until closed,
// and every change disables all buttons for a moment, so a double tap cannot approve the next request.
export function Permissions({ onPending }: { onPending: (count: number) => void }) {
  const { load, reload } = useData(api.permissions, 'permissions', 3000)
  const [seen, setSeen] = useState<Date | null>(null)
  const [cards, setCards] = useState<Card[]>([])
  const [busy, setBusy] = useState(false)
  const [paused, setPaused] = useState(false)
  const current = useRef<Card[]>([])
  const timer = useRef<number | undefined>(undefined)
  const offline = load.status === 'error'

  const pause = useCallback(() => {
    setPaused(true)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setPaused(false), PAUSE_MS)
  }, [])

  const update = useCallback((next: Card[]) => {
    current.current = next
    setCards(next)
    pause()
    const pending = next.filter((c) => !c.done).length
    document.title = pending ? `(${pending}) CCC` : 'CCC'
    onPending(pending)
  }, [pause, onPending])

  // Layout effects run before the browser paints, so moved buttons are never clickable.
  useLayoutEffect(() => {
    if (load.status !== 'ready') return
    setSeen(new Date())
    const waiting = new Set(load.data.map((p) => p.id))
    const known = new Set(current.current.map((c) => c.permission.id))
    const added = load.data.filter((p) => !known.has(p.id))
    const gone = current.current.some((c) => !c.done && !waiting.has(c.permission.id))
    if (!added.length && !gone) return
    update([
      ...current.current.map((c) => (c.done || waiting.has(c.permission.id) ? c : { ...c, done: 'Ya no espera respuesta: caducó o se decidió en otro sitio' })),
      ...added.map((permission) => ({ permission, done: '', error: '' })),
    ])
  }, [load, update])

  useLayoutEffect(pause, [offline, pause])

  const change = (id: string, part: Partial<Card>) =>
    update(current.current.map((c) => (c.permission.id === id ? { ...c, ...part } : c)))

  const decide = async (id: string, verdict: 'permitir' | 'denegar') => {
    setBusy(true)
    try {
      const { estado } = await api.decide(id, verdict)
      change(id, { done: estado === 'permitido' ? 'Permitida' : 'Denegada', error: '' })
    } catch (e) {
      change(id, { error: e instanceof Error ? e.message : String(e) })
    } finally {
      setBusy(false)
      reload()
    }
  }

  const blocked = busy || paused || offline
  return (
    <>
      {offline && <div className="card warn" role="alert">Sin conexión con el panel: los permisos no se están actualizando{seen ? ` (último dato ${seen.toLocaleTimeString('es-ES')})` : ''}.</div>}
      {cards.map(({ permission: p, done, error }) => (
        <div key={p.id} className="card warn">
          <b>{p.agente} pide permiso</b> en {p.proyecto}
          <div><code className="literal">{p.herramienta}</code></div>
          <Detail detalle={p.detalle} />
          {error && <p className="error" role="alert">{error}</p>}
          <div className="row">
            {done ? (
              <>
                <button type="button" disabled={paused} onClick={() => update(current.current.filter((c) => c.permission.id !== p.id))}>Cerrar</button>
                <b role="status">{done}</b>
              </>
            ) : (
              <>
                <button type="button" disabled={blocked} className="primary" onClick={() => decide(p.id, 'permitir')}>Permitir</button>
                <button type="button" disabled={blocked} onClick={() => decide(p.id, 'denegar')}>Denegar</button>
              </>
            )}
          </div>
        </div>
      ))}
    </>
  )
}
