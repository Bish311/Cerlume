import { useEffect, useRef } from 'react'
import { Link } from 'react-router'
import type { IngestSteps } from '../lib/ingest-steps'
import { ProgressSteps } from './progress-steps'

interface RunStatusProps {
  steps: IngestSteps
  productId: string | null
  error: string | null
}

export function RunStatus({ steps, productId, error }: RunStatusProps) {
  const result = useRef<HTMLDivElement>(null)
  const finished = productId !== null || error !== null

  useEffect(() => {
    if (finished) {
      result.current?.focus()
    }
  }, [finished])

  return (
    <div className="flex flex-col gap-3">
      {Object.keys(steps).length > 0 && <ProgressSteps steps={steps} />}
      {finished && (
        <div ref={result} tabIndex={-1} className="flex flex-col gap-2">
          {error && (
            <p role="alert" className="wrap-anywhere text-danger">
              {error}
            </p>
          )}
          {productId && (
            <Link to={`/p/${productId}`} className="self-start font-semibold text-accent">
              View product
            </Link>
          )}
        </div>
      )}
    </div>
  )
}
