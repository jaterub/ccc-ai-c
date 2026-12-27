import type { Project } from '../api'
import { ago, plain } from '../format'

export const ProjectCard = ({ project: p }: { project: Project }) => (
  <a href={`#p:${encodeURIComponent(p.id)}`} className="project">
    <b>{p.nombre}</b>
    {p.total ? (
      <>
        <span className="bar" aria-hidden="true"><span style={{ width: `${(100 * (p.hechas ?? 0)) / p.total}%` }} /></span>
        <span className="muted">{p.hechas} de {p.total} hechas{p.prs ? ` · ${p.prs} PR` : ''}</span>
      </>
    ) : <span className="muted">Sin check</span>}
    {p.sigue && <span className="next">Sigue: {plain(p.sigue)}</span>}
    {p.aviso && p.aviso !== 'sin check' && <span className="error">{p.aviso}</span>}
    {p.tocado && <span className="muted">Último cambio {ago(p.tocado)}</span>}
  </a>
)

export function ProjectsView({ projects }: { projects: Project[] }) {
  return (
    <>
      <h1>Proyectos</h1>
      <p className="muted">Son las carpetas de tu equipo, del cambio más reciente al más antiguo.</p>
      <div className="grid cards">{projects.map((p) => <ProjectCard key={p.id} project={p} />)}</div>
    </>
  )
}
