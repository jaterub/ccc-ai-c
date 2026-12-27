import { api } from '../api'
import { Async, useData } from '../hooks'

export function CompanyView() {
  const departments = useData(api.departments, 'departments')
  const pieces = useData(api.pieces, 'pieces')
  return (
    <>
      <h1>Empresa</h1>
      <section className="card">
        <h2>Departamentos</h2>
        <Async load={departments.load}>
          {(deps) => <div className="grid cards">{deps.map((d) => <div key={d.id} className="node">{d.nombre}<div className="muted">{d.id} · {d.estado}</div></div>)}</div>}
        </Async>
      </section>
      <section className="card">
        <h2>Piezas</h2>
        <p className="muted">Agentes, skills y reglas del almacén, con los proyectos que las usan.</p>
        <Async load={pieces.load}>
          {(list) => list.map((x) => (
            <div key={x.id} className="row line"><b className="grow">{x.id}</b><span className="muted">{x.dueno}</span><span>{x.usada_por.join(' · ') || 'sin usar'}</span></div>
          ))}
        </Async>
      </section>
    </>
  )
}
