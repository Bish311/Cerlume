import { STEP_LABELS, STEP_ORDER, type IngestSteps } from '../lib/ingest-steps'

export function ProgressSteps({ steps }: { steps: IngestSteps }) {
  return (
    <ol aria-label="Progress" className="flex flex-col gap-1 rounded-card border border-line bg-surface p-4">
      {STEP_ORDER.map((name) => {
        const event = steps[name]
        const status = event?.status ?? 'waiting'
        const detail = event?.detail ? ` (${event.detail})` : ''
        const tone = status === 'done' ? 'text-accent' : 'text-muted'
        return (
          <li key={name} className={tone}>
            {`${STEP_LABELS[name]}: ${status}${detail}`}
          </li>
        )
      })}
    </ol>
  )
}
