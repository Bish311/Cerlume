import { STEP_LABELS, STEP_ORDER, type IngestSteps } from '../lib/ingest-steps'

export interface StepLine {
  id: string
  text: string
  done: boolean
}

export function StepList({ lines, label }: { lines: StepLine[]; label: string }) {
  return (
    <ol aria-label={label} className="flex flex-col gap-1 rounded-card border border-line bg-surface p-4">
      {lines.map((line) => (
        <li key={line.id} className={line.done ? 'text-accent' : 'text-muted'}>
          {line.text}
        </li>
      ))}
    </ol>
  )
}

export function ProgressSteps({ steps }: { steps: IngestSteps }) {
  const lines: StepLine[] = STEP_ORDER.map((name) => {
    const event = steps[name]
    const detail = event?.detail ? ` (${event.detail})` : ''
    return {
      id: name,
      text: `${STEP_LABELS[name]}: ${event?.status ?? 'waiting'}${detail}`,
      done: event?.status === 'done',
    }
  })
  return <StepList lines={lines} label="Progress" />
}
