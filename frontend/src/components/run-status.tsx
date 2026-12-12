import { Link } from 'react-router'
import type { IngestSteps } from '../lib/ingest-steps'
import { ProgressSteps } from './progress-steps'

interface RunStatusProps {
  steps: IngestSteps
  productId: string | null
  error: string | null
}

export function RunStatus({ steps, productId, error }: RunStatusProps) {
  return (
    <div className="flex flex-col gap-3">
      <ProgressSteps steps={steps} />
      {error && (
        <p role="alert" className="text-danger">
          {error}
        </p>
      )}
      {productId && (
        <Link to={`/p/${productId}`} className="self-start font-semibold text-accent">
          View product
        </Link>
      )}
    </div>
  )
}
