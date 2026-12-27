import { useState } from 'react'
import { api, type RunSummary } from '../api'
import { duration, missionExtras, missionStatus } from '../format'
import { Async, useData } from '../hooks'

const seconds = (e: RunSummary) => (e.fin ? Math.round((Date.parse(e.fin) - Date.parse(e.inicio)) / 1000) : null)
const num = (n: number) => n.toLocaleString('es-ES')
const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`

export function RunsView() {
  const { load } = useData(api.runs, 'runs', 5000)
  const [open, setOpen] = useState<Set<string> | null>(null)
  return (
    <div className="card">
      <Async load={load}>
        {(runs) => {
          if (!runs.length) return <p className="muted">Ninguna todavía</p>
          const today = new Date().toISOString().slice(0, 10)
          const missions = new Map<string, RunSummary[]>()
          runs.forEach((e) => { const m = e.mision || e.id; missions.set(m, [...(missions.get(m) ?? []), e]) })
          const todays = runs.filter((e) => e.inicio.startsWith(today))
          const projects = new Map<string, { tokens: number; intentos: number }>()
          todays.forEach((e) => {
            const p = projects.get(e.proyecto) ?? { tokens: 0, intentos: 0 }
            projects.set(e.proyecto, { tokens: p.tokens + (e.tokens ?? 0), intentos: p.intentos + 1 })
          })
          const expanded = open ?? new Set([missions.keys().next().value as string])
          const toggle = (m: string) => { const next = new Set(expanded); if (next.has(m)) next.delete(m); else next.add(m); setOpen(next) }
          const kpis: [string, string][] = [
            ['Trabajos hoy', num(new Set(todays.map((e) => e.mision || e.id)).size)],
            ['Intentos hoy', num(todays.length)],
            ['Tokens hoy', num(todays.reduce((s, e) => s + (e.tokens ?? 0), 0))],
            ['Tiempo de agente hoy', duration(todays.reduce((s, e) => s + (seconds(e) ?? 0), 0))],
          ]
          return (
            <>
              <div className="grid kpis">
                {kpis.map(([label, value]) => <div key={label} className="kpi"><div className="muted">{label}</div><div className="figure">{value}</div></div>)}
              </div>
              <h2>Trabajos</h2>
              {[...missions].map(([m, list]) => {
                const t = list[0].total_mision
                const running = list.some((e) => e.estado === 'en curso')
                const isOpen = expanded.has(m)
                return (
                  <div key={m} className="mission">
                    <div className="row">
                      <button type="button" className="quiet" aria-expanded={isOpen} aria-label={isOpen ? 'Ocultar intentos' : 'Ver intentos'} onClick={() => toggle(m)}>{isOpen ? '▾' : '▸'}</button>
                      <a href={`#ej:${encodeURIComponent(m)}`} title={m}><b>{t?.titulo ?? m}</b></a>
                      <span className="muted">{list[list.length - 1].proyecto}</span>
                      <span>{t ? plural(t.agentes, 'agente', 'agentes') : 'Sin dato'}</span>
                      <span>{t ? plural(t.intentos, 'intento', 'intentos') : 'Sin dato'}</span>
                      <span>{t ? `${num(t.tokens)} tokens${t.sin_dato ? ` (+${t.sin_dato} sin dato)` : ''}` : 'Sin dato'}</span>
                      <span>{duration(t?.segundos_agente)} de agente</span>
                      {t && missionExtras(t) && <span className="muted">{missionExtras(t)}</span>}
                      <span className={running ? 'pill live' : 'pill'}>{missionStatus(t, running)}</span>
                    </div>
                    {isOpen && list.map((e, i) => (
                      <a key={e.id} href={`#ej:${encodeURIComponent(e.id)}`} className="row attempt">
                        <span className="muted">{list.length - i}</span>
                        <span>{e.agente} · {e.modelo ?? 'modelo sin dato'}</span>
                        <span className="muted">{e.inicio.slice(0, 16).replace('T', ' ')} UTC</span>
                        <span>{e.estado === 'en curso' ? 'en curso' : duration(seconds(e))}</span>
                        <span>{e.tokens == null ? 'Sin dato' : `${num(e.tokens)} tokens`}</span>
                      </a>
                    ))}
                  </div>
                )
              })}
              <h2>Tokens por proyecto, hoy (UTC)</h2>
              {projects.size ? (
                <div className="grid kpis">
                  {[...projects].map(([name, v]) => (
                    <div key={name} className="kpi"><div className="muted">{name}</div><div className="figure">{num(v.tokens)}</div><div className="muted">tokens · {plural(v.intentos, 'intento', 'intentos')}</div></div>
                  ))}
                </div>
              ) : <p className="muted">Sin actividad hoy</p>}
            </>
          )
        }}
      </Async>
    </div>
  )
}
