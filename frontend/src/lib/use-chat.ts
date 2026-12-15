import { useMutation } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { streamChat } from '../api/chat'
import { ApiError, quotaCodeOf } from '../api/client'
import type { ChatTurn } from '../api/types'
import { answerText, chatFailure, isToolStatus, type ToolStatus } from './chat-events'
import { recent } from './chat-history'
import { chatErrorText } from './chat-text'
import { isSignInRequired } from './quota'
import { STREAM_CUT_SHORT } from './errors'

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

export function useChat() {
  const [turns, setTurns] = useState<ChatTurn[]>([])
  const [statuses, setStatuses] = useState<ToolStatus[]>([])
  const [streamError, setStreamError] = useState<string | null>(null)
  const [signInNeeded, setSignInNeeded] = useState(false)
  const controller = useRef<AbortController | null>(null)

  useEffect(
    () => () => {
      controller.current?.abort()
    },
    [],
  )

  const mutation = useMutation({
    mutationFn: async (message: string) => {
      const history = turns
      const abort = new AbortController()
      controller.current = abort
      const outcome = { ended: false }
      setTurns(recent([...history, { role: 'user', content: message }]))
      setStatuses([])
      setStreamError(null)
      setSignInNeeded(false)
      try {
        await streamChat(
          { message, history },
          (event, data) => {
            const text = answerText(data)
            if (event === 'status' && isToolStatus(data)) {
              setStatuses((previous) => [...previous, data])
            } else if (event === 'answer' && text !== null) {
              outcome.ended = true
              setTurns((previous) => recent([...previous, { role: 'assistant', content: text }]))
            } else if (event === 'error') {
              outcome.ended = true
              const failure = chatFailure(data)
              const quotaCode = quotaCodeOf(failure.code)
              const mustSignIn = quotaCode === 'sign_in_required'
              if (quotaCode) {
                setTurns(history)
              }
              setSignInNeeded(mustSignIn)
              setStreamError(mustSignIn ? null : chatErrorText(failure.code, failure.message))
            }
          },
          abort.signal,
        )
      } catch (error) {
        if (isAbort(error)) {
          return
        }
        if (error instanceof ApiError && error.quotaCode) {
          setTurns(history)
        }
        if (isSignInRequired(error)) {
          setSignInNeeded(true)
          return
        }
        throw error
      }
      if (!outcome.ended && !abort.signal.aborted) {
        setStreamError(STREAM_CUT_SHORT)
      }
    },
  })

  const failed = mutation.error
  const requestError =
    failed instanceof ApiError ? chatErrorText(failed.code, failed.message) : failed?.message
  return {
    turns,
    statuses,
    error: requestError ?? streamError,
    pending: mutation.isPending,
    send: mutation.mutate,
    signInNeeded,
    closeSignIn: () => {
      setSignInNeeded(false)
    },
  }
}
