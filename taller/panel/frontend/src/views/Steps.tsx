import type { Room } from '../api'
import { agentName } from '../format'

const PHASE: Record<string, number> = { preparado: 2, aprobado: 3, en_ejecucion: 3, en_revision: 4, cumple: 5, no_cumple: 4, publicado: 6 }

// Who does each step of an order, where it is now, and how the review loop works.
export function Steps({ room }: { room: Room }) {
  const agent = agentName(room.pedido.para)
  const now = PHASE[room.estado] ?? -1
  const steps = [['Pides', 'Tú'], ['Prepara', 'Coordinador'], ['Apruebas', 'Tú'], ['Ejecuta', agent], ['Revisa', 'Coordinador'], ['Publicas', 'Tú']]
  return (
    <>
      <ol className="steps">
        {steps.map(([name, who], i) => (
          <li key={name} className={i < now ? 'done' : undefined} aria-current={i === now ? 'step' : undefined}>{name}<div className="muted">{who}</div></li>
        ))}
      </ol>
      <p className="note"><b>Loop de revisión.</b> {agent} ejecuta y el coordinador revisa. Si no cumple, tú decides si se devuelve. Devoluciones: {room.vueltas} de 2.</p>
    </>
  )
}
