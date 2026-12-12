import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { requireToken } from '../api/auth'
import type { OnEvent } from '../api/sse-reader'
import { STREAM_CUT_SHORT } from './errors'
import { useUnauthorizedRedirect } from './use-unauthorized-redirect'
import { doneProductId, errorMessage, isStepEvent, type IngestSteps } from './ingest-steps'

type Run = (token: string, onEvent: OnEvent) => Promise<void>

export function useIngestRun() {
  const queryClient = useQueryClient()
  const redirectIfUnauthorized = useUnauthorizedRedirect()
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
        setStreamError(STREAM_CUT_SHORT)
      }
    },
    onError: redirectIfUnauthorized,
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
