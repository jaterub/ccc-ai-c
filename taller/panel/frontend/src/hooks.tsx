import { useCallback, useEffect, useState, type ReactNode } from 'react'

export type Load<T> = { status: 'loading' } | { status: 'error'; message: string } | { status: 'ready'; data: T }

const REFRESH = 'ccc:refresh'
// Asks every piece of data on screen to load again.
export const refreshAll = () => { window.dispatchEvent(new Event(REFRESH)) }

// Loads data, optionally polling; keeps the last good data visible while it refreshes.
export function useData<T>(fetcher: () => Promise<T>, key: string, pollMs?: number) {
  const [load, setLoad] = useState<Load<T>>({ status: 'loading' })
  const [tick, setTick] = useState(0)
  const reload = useCallback(() => setTick((n) => n + 1), [])

  useEffect(() => {
    setLoad({ status: 'loading' })
  }, [key])

  useEffect(() => {
    window.addEventListener(REFRESH, reload)
    return () => window.removeEventListener(REFRESH, reload)
  }, [reload])

  useEffect(() => {
    let alive = true
    let timer: number | undefined
    const run = () => fetcher()
      .then((data) => { if (alive) setLoad({ status: 'ready', data }) })
      .catch((error: unknown) => { if (alive) setLoad({ status: 'error', message: error instanceof Error ? error.message : String(error) }) })
      .finally(() => { if (alive && pollMs) timer = window.setTimeout(run, pollMs) })
    run()
    return () => { alive = false; window.clearTimeout(timer) }
  }, [key, tick, pollMs])

  return { load, reload }
}

export function Async<T>({ load, children }: { load: Load<T>; children: (data: T) => ReactNode }) {
  if (load.status === 'loading') return <p className="muted">Cargando…</p>
  if (load.status === 'error') return <p className="error" role="alert">Error: {load.message}</p>
  return <>{children(load.data)}</>
}

// Runs a write action with confirmation, busy state and visible error.
export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const run = useCallback(async (action: () => Promise<unknown>, question?: string) => {
    if (question && !window.confirm(question)) return false
    setBusy(true)
    setError('')
    try {
      await action()
      return true
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
      return false
    } finally {
      setBusy(false)
    }
  }, [])
  return { busy, error, run, setError }
}

// Floats over the page: it is always in view and never moves a button under the finger.
export function ActionError({ message }: { message: string }) {
  const [open, setOpen] = useState(true)
  return open && <div className="toast" role="alert"><span className="error">{message}</span><button type="button" onClick={() => setOpen(false)}>Cerrar</button></div>
}

export const go = (hash: string) => { window.location.hash = hash }
