import { useState } from 'react'
import type { Project } from '../api'
import { AssignTab } from './ProjectView'

export function NewOrderView({ projects }: { projects: Project[] }) {
  const [id, setId] = useState('')
  const project = projects.find((p) => p.id === id) ?? projects[0]
  if (!project) return <p>No hay proyectos en la carpeta.</p>
  return (
    <>
      <h1>Nuevo encargo</h1>
      <div className="card">
        <label className="field">
          <span>Proyecto</span>
          <select value={project.id} onChange={(e) => setId(e.target.value)}>
            {projects.map((p) => <option key={p.id} value={p.id}>{p.nombre}</option>)}
          </select>
        </label>
        <AssignTab project={project} />
      </div>
    </>
  )
}
