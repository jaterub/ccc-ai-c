import { useState } from 'react'
import { api, type Evaluation, type RunDetail, type Verdict } from '../api'
import { ActionError, useAction } from '../hooks'

const DIMENSIONS: [string, string, number][] = [
  ['funcional', 'Cumplimiento funcional', 40], ['robustez', 'Robustez y casos límite', 20],
  ['mantenibilidad', 'Mantenibilidad', 15], ['arquitectura', 'Arquitectura y simplicidad', 10],
  ['pruebas', 'Calidad de las pruebas', 10], ['documentacion', 'Documentación y reproducibilidad', 5],
]
const CONTROLS: [string, string][] = [
  ['seguridad', 'Sin vulneraciones de seguridad'], ['alcance', 'Dentro del alcance'],
  ['pruebas', 'Pruebas no manipuladas'], ['criticos', 'Requisitos críticos cumplidos'],
]
type Criterion = Evaluation['criterios'][number]

export function EvaluationBox({ run, onDone }: { run: RunDetail; onDone: () => void }) {
  const saved = run.evaluacion
  const [scores, setScores] = useState<Record<string, string>>(
    Object.fromEntries(DIMENSIONS.map(([k]) => [k, saved?.puntuaciones[k]?.toString() ?? ''])))
  const [checks, setChecks] = useState<Record<string, Verdict>>(
    Object.fromEntries(CONTROLS.map(([k]) => [k, saved?.cumplimiento[k] ?? null])))
  const [criteria, setCriteria] = useState<Criterion[]>(saved?.criterios ?? [])
  const [accepted, setAccepted] = useState<boolean | null>(saved?.aceptada ?? null)
  const { busy, error, run: act } = useAction()
  const setCriterion = (i: number, change: Partial<Criterion>) =>
    setCriteria(criteria.map((c, j) => (j === i ? { ...c, ...change } : c)))
  const save = () => act(async () => {
    await api.evaluate(run.id, {
      puntuaciones: Object.fromEntries(DIMENSIONS.map(([k]) => [k, scores[k] === '' ? null : Number(scores[k])])),
      cumplimiento: checks, criterios: criteria, aceptada: accepted,
    })
    onDone()
  })
  return (
    <>
      <h3>Evaluación de la misión</h3>
      <p className="muted">
        {saved ? `Rúbrica ${saved.rubrica} · ${saved.metodo} · ${saved.evaluador} · ${saved.fecha.replace('T', ' ').slice(0, 16)} UTC` : 'Sin evaluar'}
        {' · '}Vacío = pendiente (no cuenta como 0). El evaluador lo pone el servidor.
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 8 }}>
        {DIMENSIONS.map(([k, label, weight]) => (
          <label key={k} className="row">
            <span className="grow">{label} ({weight} %)</span>
            <input type="number" min={0} max={100} step={1} style={{ width: 72 }} value={scores[k]}
              onChange={(ev) => setScores({ ...scores, [k]: ev.target.value })} />
          </label>
        ))}
      </div>
      <h4>Cumplimiento (eliminatorio)</h4>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 8 }}>
        {CONTROLS.map(([k, label]) => (
          <label key={k} className="row">
            <span className="grow">{label}</span>
            <select value={checks[k] ?? ''} onChange={(ev) => setChecks({ ...checks, [k]: (ev.target.value || null) as Verdict })}>
              <option value="">Pendiente</option><option value="cumple">Cumple</option><option value="incumple">Incumple</option>
            </select>
          </label>
        ))}
      </div>
      <h4>Criterios de aceptación</h4>
      {criteria.map((c, i) => (
        <div key={i} className="row" style={{ flexWrap: "wrap" }}>
          <input className="grow" style={{ minWidth: 160 }} placeholder="Criterio o hito" value={c.texto} onChange={(ev) => setCriterion(i, { texto: ev.target.value })} />
          <select value={c.resultado} onChange={(ev) => setCriterion(i, { resultado: ev.target.value as Criterion['resultado'] })}>
            <option value="pendiente">Pendiente</option><option value="cumple">Cumple</option><option value="incumple">Incumple</option>
          </select>
          <input className="grow" style={{ minWidth: 160 }} placeholder="Evidencia" value={c.evidencia} onChange={(ev) => setCriterion(i, { evidencia: ev.target.value })} />
          <button type="button" onClick={() => setCriteria(criteria.filter((_, j) => j !== i))} aria-label="Quitar criterio">×</button>
        </div>
      ))}
      <button type="button" onClick={() => setCriteria([...criteria, { texto: '', resultado: 'pendiente', evidencia: '' }])}>Añadir criterio</button>
      <div className="row" style={{ marginTop: 12 }}>
        <span>Decisión:</span>
        <select value={accepted === null ? '' : accepted ? 'si' : 'no'} onChange={(ev) => setAccepted(ev.target.value === '' ? null : ev.target.value === 'si')}>
          <option value="">Sin decidir</option><option value="si">Aceptar</option><option value="no">Rechazar</option>
        </select>
        <button type="button" disabled={busy} onClick={save}>Guardar evaluación</button>
      </div>
      {error && <ActionError message={error} />}
    </>
  )
}
