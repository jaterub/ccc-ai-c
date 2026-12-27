import { api } from '../api'
import { ActionError, Async, useAction, useData } from '../hooks'

export function SettingsView({ onChange }: { onChange: () => void }) {
  const { load, reload } = useData(api.hidden, 'hidden')
  const { busy, error, run } = useAction()
  return (
    <>
      <h1>Ajustes</h1>
      <section className="card">
        <h2>Proyectos ocultos</h2>
        <p className="muted">Solo se ocultan en este panel. La carpeta y el repo de GitHub no se tocan.</p>
        <Async load={load}>
          {(items) => items.length ? items.map((o) => (
            <div key={o.id} className="row line">
              <span className="grow">{o.nombre}</span>
              <button type="button" disabled={busy} onClick={async () => { if (await run(() => api.show(o.id))) { reload(); onChange() } }}>Mostrar</button>
            </div>
          )) : <p>Ninguno</p>}
        </Async>
        {error && <ActionError message={error} />}
      </section>
    </>
  )
}
