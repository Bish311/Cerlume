import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { requireToken } from '../api/auth'
import type { OnEvent } from '../api/sse-reader'
import { doneProductId, errorMessage, isStepEvent, type IngestSteps } from './ingest-steps'

const CUT_SHORT = 'The connection closed before the server finished'

type Run = (token: string, onEvent: OnEvent) => Promise<void>

export function useIngestRun() {
  const queryClient = useQueryClient()
  const [steps, setSteps] = useState<IngestSteps>({})
  const [productId, setProductId] = useState<string | null>(null)
  const [streamError, setStreamError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: async (run: Run) => {
      setSteps({})
      setProductId(null)
      setStreamError(null)
      const outcome = { ended: false }
      await run(await requireToken(), (event, data) => {
        if (event === 'step' && isStepEvent(data)) {
          setSteps((previous) => ({ ...previous, [data.step]: data }))
        } else if (event === 'done') {
          outcome.ended = true
          setProductId(doneProductId(data))
        } else if (event === 'error') {
          outcome.ended = true
          setStreamError(errorMessage(data))
        }
      })
      if (!outcome.ended) {
        setStreamError(CUT_SHORT)
      }
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['products'] })
      await queryClient.invalidateQueries({ queryKey: ['product'] })
    },
  })

  return {
    steps,
    productId,
    error: mutation.error?.message ?? streamError,
    pending: mutation.isPending,
    started: !mutation.isIdle,
    start: mutation.mutate,
  }
}
