import { useEffect, useState } from 'react'
import { api, type Changes, type Order, type RunDetail } from '../api'
import { agentName, describeCommand, duration, missionExtras, missionStatus, ORDER_LABELS, readCoordinator, spendingText, splitCodex, stopQuestion, type Step } from '../format'
import { EvaluationBox } from './Evaluation'
import { ActionError, Async, go, useAction, useData } from '../hooks'

const PR_URL = /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/pull\/\d+$/

function Copy({ label, text }: { label: string; text: string | (() => Promise<string> | string) }) {
  const [shown, setShown] = useState(label)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(typeof text === 'string' ? text : await text())
      setShown('Copiado ✓')
    } catch (e) {
      setShown(`No se pudo copiar: ${e instanceof Error ? e.message : String(e)}`)
    }
    window.setTimeout(() => setShown(label), 1500)
  }
  return <button type="button" onClick={copy}>{shown}</button>
}

function StepView({ step, running }: { step: Step; running: boolean }) {
  const body = step.lineas.join('\n').trim()
  if (step.tipo === 'exec') {
    const cmd = (step.lineas[0] ?? '').replace(/^".*?powershell\.exe" -Command /i, '').replace(/ in \S+$/, '')
    const end = step.lineas.find((l) => /^ (succeeded|exited \d+) in /.test(l)) ?? ''
    const ok = end.startsWith(' succeeded')
    const time = (end.match(/in (\S+?):?$/) ?? [])[1] ?? ''
    const useful = step.lineas.length > 8
    const icon = !end ? (running ? '⏳' : '⚪') : ok ? '✅' : useful ? '⚠️' : '❌'
    const note = !end ? (running ? '' : ' · sin resultado') : !ok && useful ? ' · terminó con aviso; lo leído sirve' : ''
    return (
      <details>
        <summary>{icon} {describeCommand(cmd)} <span className="muted">{time}{note}</span></summary>
        <div className="muted"><code>{cmd.slice(0, 300)}</code></div>
        <pre className="out">{body}</pre>
      </details>
    )
  }
  if (step.tipo === 'apply patch') {
    const files = step.lineas.filter((l) => l.startsWith('diff --git')).map((l) => l.split(' b/').pop())
    return <details><summary>Cambios finales · {files.join(', ') || 'archivo'}</summary><pre className="out">{body}</pre></details>
  }
  return <details><summary>💬 {body.split('\n')[0].slice(0, 160)}</summary><pre className="out">{body}</pre></details>
}

function OrderForm({ run, onDone }: { run: RunDetail; onDone: () => void }) {
  const order = run.pedido as Order
  const [fields, setFields] = useState<Record<string, string>>(() => Object.fromEntries(
    ORDER_LABELS.map(([k]) => [k, Array.isArray(order[k]) ? (order[k] as string[]).join('\n') : String(order[k] ?? '')])))
  const { busy, error, run: act } = useAction()
  const open = async () => {
    const pedido = Object.fromEntries(ORDER_LABELS.map(([k]) => {
      const v = fields[k]
      if (k === 'puede_tocar' || k === 'leer') return [k, v.split(/\r?\n/).map((s) => s.trim()).filter(Boolean)]
      if (k === 'presupuesto_tokens') return [k, /^\d+$/.test(v.trim()) ? Number(v) : null]
      return [k, v]
    })) as unknown as Order
    let roomId = ''
    if (await act(async () => { roomId = (await api.openRoom(run.id, pedido)).id }, `¿Guardar este pedido en ${run.proyecto}? Después podrás aprobarlo.`)) go(`sala:${roomId}`)
  }
  return (
    <div className="card inset">
      {ORDER_LABELS.map(([k, label]) => (
        <label key={k} className="field">
          <span>{label}</span>
          {k === 'para' ? (
            <select value={fields.para} onChange={(e) => setFields({ ...fields, para: e.target.value })}>
              <option value="codex">Codex</option>
              <option value="claude">Claude Code</option>
            </select>
          ) : <textarea rows={2} value={fields[k]} onChange={(e) => setFields({ ...fields, [k]: e.target.value })} />}
        </label>
      ))}
      <p className="muted">Rutas: una por línea.</p>
      <div className="row">
        <button type="button" className="primary" disabled={busy} onClick={open}>Guardar y pasar a aprobar</button>
        <button type="button" disabled={busy} onClick={async () => { if (await act(() => api.rejectRun(run.id))) onDone() }}>Rechazar</button>
      </div>
      {error && <ActionError message={error} />}
    </div>
  )
}

function Publish({ run, firstLine, onDone }: { run: RunDetail; firstLine: string; onDone: () => void }) {
  const [changes, setChanges] = useState<Changes | null>(null)
  const [title, setTitle] = useState(firstLine)
  const [url, setUrl] = useState('')
  const { busy, error, run: act, setError } = useAction()
  useEffect(() => {
    api.changes(run.id).then(setChanges).catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)))
  }, [run.id, setError])
  const publish = async () => {
    if (!changes) return
    let result = ''
    const ok = await act(async () => { result = (await api.publishRun(run.id, changes.branch, title, changes.snapshot)).url },
      `¿Publicar estos archivos como PR?\n\n${changes.status || 'No hay cambios'}\n\n${changes.files.join('\n')}`)
    if (ok) setUrl(result)
    else setError((e) => `${e}\nRecarga para revisar el estado antes de reintentar.`)
  }
  const discard = async () => {
    if (await act(() => api.discardRun(run.id), '¿Descartar la carpeta del encargo y su rama local, incluidos los cambios sin publicar? La rama remota se conserva.')) onDone()
  }
  return (
    <div className="card">
      <h3>Cambios sin publicar</h3>
      <pre className="out">{url ? 'Publicado' : changes ? changes.status || 'No hay cambios sin publicar' : 'Leyendo cambios…'}</pre>
      <p className="muted">Carpeta: {run.workspace?.folder}</p>
      <label className="field"><span>Rama</span><input readOnly value={changes?.branch ?? ''} /></label>
      <label className="field"><span>Título</span><input value={title} onChange={(e) => setTitle(e.target.value)} /></label>
      <div className="row">
        <button type="button" className="primary" disabled={busy || !changes || Boolean(url)} onClick={publish}>Publicar como PR</button>
        <button type="button" className="quiet" disabled={busy} onClick={discard}>Descartar</button>
      </div>
      {error && <ActionError message={error} />}
      {url && <a href={url} target="_blank" rel="noreferrer">{url}</a>}
    </div>
  )
}

function ContinueBox({ run }: { run: RunDetail }) {
  const [text, setText] = useState('')
  const { busy, error, run: act } = useAction()
  const send = async () => {
    if (!text.trim()) return
    let next = ''
    if (await act(async () => { next = (await api.continueRun(run.id, text.trim())).id })) go(`ej:${next}`)
  }
  return (
    <>
      <h3>Continuar esta conversación</h3>
      <div className="row muted">Sesión <code>{run.sesion}</code> {run.abrir && <Copy label="Copiar comando para abrirla en terminal" text={run.abrir} />}</div>
      {run.estado === 'en curso' ? <p className="muted">Espera a que termine para continuar.</p> : (
        <div className="row">
          <textarea className="grow" rows={2} value={text} aria-label="Mensaje para continuar"
            placeholder="Escribe y pulsa Enter (Shift+Enter: otra línea)" onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void send() } }} />
          <button type="button" disabled={busy} onClick={send}>Enviar</button>
        </div>
      )}
      {error && <ActionError message={error} />}
    </>
  )
}

export function RunView({ runId }: { runId: string }) {
  const [poll, setPoll] = useState<number | undefined>(undefined)
  const { load, reload } = useData(() => api.run(runId), `run-${runId}`, poll)
  const [fullOutput, setFullOutput] = useState<string | null>(null)
  const { busy, error, run: act } = useAction()

  useEffect(() => {
    if (load.status !== 'ready') return
    if (load.data.sala) go(`sala:${load.data.sala}`)
    setPoll(load.data.estado === 'en curso' ? 3000 : undefined)
  }, [load])
  useEffect(() => { setFullOutput(null) }, [runId])
  useEffect(() => {
    if (load.status === 'ready' && load.data.salida_recortada && load.data.agente !== 'codex' && fullOutput === null) {
      api.fullOutput(load.data.id).then((r) => setFullOutput(r.salida)).catch(() => undefined)
    }
  }, [load, fullOutput])

  const readFull = async (e: RunDetail) => {
    if (!e.salida_recortada) return e.salida
    if (fullOutput !== null) return fullOutput
    const text = (await api.fullOutput(e.id)).salida
    setFullOutput(text)
    return text
  }

  return (
    <Async load={load}>
      {(e) => {
        const output = fullOutput ?? e.salida
        const codex = e.agente === 'codex' ? splitCodex(output) : null
        const coordinator = e.agente === 'coordinador' ? readCoordinator(output) : null
        const answer = e.agente === 'coordinador' ? coordinator?.texto ?? '' : e.agente === 'codex' ? codex?.final ?? '' : readCoordinator(output)?.resultado ?? output
        return (
          <div className="card">
            <div className="row">
              <h1>{e.proyecto} · {agentName(e.agente)}</h1>
              <span className="muted">{e.estado}</span>
              {e.pr_url && PR_URL.test(e.pr_url) && <a href={e.pr_url} target="_blank" rel="noreferrer">Abrir PR #{e.pr_url.split('/').pop()}</a>}
              {e.estado === 'en curso' && <button type="button" className="push" disabled={busy} onClick={() => act(() => api.stopRun(e.id), stopQuestion(e.total_mision?.titulo ?? e.id, e.proyecto)).then(reload)}>Parar</button>}
            </div>
            <div className="row muted">
              <b>Esta ejecución</b>
              <span>{e.modelo ?? 'modelo sin dato'} · {e.fin ? duration(Math.round((Date.parse(e.fin) - Date.parse(e.inicio)) / 1000)) : 'duración sin dato'} · {spendingText(e)}{e.presupuesto_tokens == null ? '' : ` · presupuesto: ${e.presupuesto_tokens}`}</span>
              {e.padre && <a href={`#ej:${encodeURIComponent(e.padre)}`} title={e.padre}>← Anterior</a>}
            </div>
            {e.total_mision && (
              <div className="row muted">
                <b>Misión ({e.total_mision.intentos} {e.total_mision.intentos === 1 ? 'intento' : 'intentos'})</b>
                <span>{e.total_mision.agentes} {e.total_mision.agentes === 1 ? 'agente' : 'agentes'} · {e.total_mision.tokens.toLocaleString('es-ES')} tokens{e.total_mision.sin_dato ? ` (+${e.total_mision.sin_dato} sin dato)` : ''} · {e.total_mision.segundos_agente == null ? 'tiempo de agente sin dato' : `${duration(e.total_mision.segundos_agente)} de agente`} · {e.total_mision.segundos == null ? 'duración total sin dato' : `${duration(e.total_mision.segundos)} en total`}{e.total_mision.coste_usd == null ? '' : ` · coste nominal $${e.total_mision.coste_usd.toFixed(2)}`}</span>
                <span>{missionStatus(e.total_mision, e.estado === 'en curso')}{missionExtras(e.total_mision) ? ` · ${missionExtras(e.total_mision)}` : ''}</span>
                {e.mision && e.mision !== e.id && <a href={`#ej:${encodeURIComponent(e.mision)}`} title={e.mision}>Inicio de la misión</a>}
              </div>
            )}
            {error && <ActionError message={error} />}
            {e.timbre && <pre className="out">{e.timbre}</pre>}

            <h3>Respuesta</h3>
            <div className="card inset">
              <div className="row">
                <Copy label="Copiar respuesta" text={answer} />
                <Copy label="Copiar registro completo" text={() => readFull(e)} />
              </div>
              <pre className="out tall">{answer || (e.estado === 'en curso' ? 'Trabajando…' : 'Sin respuesta final')}</pre>
            </div>

            {e.agente === 'coordinador' && (
              <>
                <h3>Pedido</h3>
                {e.pedido_rechazado ? <p>Pedido rechazado</p> : e.pedido ? <OrderForm key={e.id} run={e} onDone={reload} /> : (
                  <p className="error">{e.pedido_error || (e.estado === 'en curso' ? 'Preparando pedido…' : 'El coordinador no devolvió un pedido válido.')}</p>
                )}
              </>
            )}

            {e.workspace && !e.descartada && e.estado !== 'en curso' && <Publish key={e.id} run={e} firstLine={answer.trim().split(/\r?\n/)[0]} onDone={reload} />}
            {e.descartada && <p className="muted">Carpeta descartada</p>}
            {e.sesion && !e.descartada && <ContinueBox run={e} />}
            {e.total_mision && e.estado !== 'en curso' && <EvaluationBox key={`evaluacion-${e.id}`} run={e} onDone={reload} />}

            <h3>Detalle</h3>
            <details><summary>Lo que se pidió</summary><pre className="out">{e.prompt}</pre></details>
            <details>
              <summary>Pasos ({codex?.steps.length ?? 0})</summary>
              {codex ? codex.steps.map((s, i) => <StepView key={i} step={s} running={e.estado === 'en curso'} />) : <p className="muted">Este agente no devuelve pasos separados.</p>}
            </details>
            <details onToggle={(ev) => { if ((ev.target as HTMLDetailsElement).open) void readFull(e) }}>
              <summary>Registro completo</summary>
              <pre className="out tall">{output}</pre>
            </details>
          </div>
        )
      }}
    </Async>
  )
}
