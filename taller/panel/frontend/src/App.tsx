import { useEffect, useState } from 'react'
import { api } from './api'
import { Async, refreshAll, useData } from './hooks'
import { AgentsView } from './views/AgentsView'
import { CompanyView } from './views/CompanyView'
import { NewOrderView } from './views/NewOrderView'
import { Permissions } from './views/Permissions'
import { ProjectsView } from './views/ProjectsView'
import { ProjectView } from './views/ProjectView'
import { RoomView } from './views/RoomsView'
import { RunView } from './views/RunView'
import { SettingsView } from './views/SettingsView'
import { TodayView } from './views/TodayView'

const MENU = [['hoy', 'Hoy'], ['proyectos', 'Proyectos'], ['agentes', 'Agentes'], ['empresa', 'Empresa'], ['ajustes', 'Ajustes']] as const
// Links saved from the previous menu keep working.
const MOVED: Record<string, string> = { mapa: 'empresa', piezas: 'empresa', salas: 'agentes', ejecuciones: 'agentes', prs: 'hoy', ocultos: 'ajustes' }

// The view lives in the address: #hoy, #p:<project>/<tab> (older links have no p:), #ej:<run>, #sala:<room>.
const readHash = () => {
  const [view = 'hoy', tab = 'check'] = decodeURIComponent(window.location.hash.slice(1)).split('/').map((x) => x || undefined)
  return { view: MOVED[view] ?? view, tab }
}

function useRoute() {
  const [route, setRoute] = useState(readHash)
  useEffect(() => {
    const update = () => { setRoute(readHash()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  return route
}

const section = (view: string) => {
  if (MENU.some(([id]) => id === view)) return view
  if (view === 'encargar') return 'hoy'
  return view.startsWith('ej:') || view.startsWith('sala:') ? 'agentes' : 'proyectos'
}

function App() {
  const { view, tab } = useRoute()
  const { load: projects, reload } = useData(api.projects, 'projects')
  const [permissions, setPermissions] = useState(0)

  return (
    <div className="app">
      <div className="side">
        <div className="row brand">
          <b>CCC</b>
          <button type="button" className="push" onClick={refreshAll}>Actualizar</button>
        </div>
        <nav aria-label="Secciones">
          {MENU.map(([id, label]) => (
            <a key={id} href={`#${id}`} aria-current={section(view) === id ? 'page' : undefined}>{label}</a>
          ))}
        </nav>
      </div>
      <main>
        <Permissions onPending={setPermissions} />
        <Async load={projects}>
          {(list) => {
            if (view === 'hoy') return <TodayView projects={list} permissions={permissions} />
            if (view === 'proyectos') return <ProjectsView projects={list} />
            if (view === 'agentes') return <AgentsView />
            if (view === 'empresa') return <CompanyView />
            if (view === 'ajustes') return <SettingsView onChange={reload} />
            if (view === 'encargar') return <NewOrderView projects={list} />
            if (view.startsWith('ej:')) return <RunView key={view} runId={view.slice(3)} />
            if (view.startsWith('sala:')) return <RoomView key={view} roomId={view.slice(5)} />
            const project = list.find((p) => p.id === view.replace(/^p:/, ''))
            return project
              ? <ProjectView key={project.id} project={project} tab={tab} onChange={reload} />
              : <p className="muted">No existe «{view}». <a href="#hoy">Volver a Hoy</a></p>
          }}
        </Async>
      </main>
    </div>
  )
}

export default App
