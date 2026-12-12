import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { streamChat } from '../api/chat'
import { ApiError } from '../api/client'
import { answerText, chatFailure, isToolStatus, type ChatTurn, type ToolStatus } from './chat-events'
import { chatErrorText } from './chat-text'

const MAX_HISTORY = 20

function recent(turns: ChatTurn[]): ChatTurn[] {
  return turns.slice(-MAX_HISTORY)
}

export function useChat() {
  const [turns, setTurns] = useState<ChatTurn[]>([])
  const [statuses, setStatuses] = useState<ToolStatus[]>([])
  const [streamError, setStreamError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: async (message: string) => {
      const history = turns
      setTurns(recent([...history, { role: 'user', content: message }]))
      setStatuses([])
      setStreamError(null)
      await streamChat({ message, history }, (event, data) => {
        const text = answerText(data)
        if (event === 'status' && isToolStatus(data)) {
          setStatuses((previous) => [...previous, data])
        } else if (event === 'answer' && text !== null) {
          setTurns((previous) => recent([...previous, { role: 'assistant', content: text }]))
        } else if (event === 'error') {
          const failure = chatFailure(data)
          setStreamError(chatErrorText(failure.code, failure.message))
        }
      })
    },
  })

  const failed = mutation.error
  const error =
    failed instanceof ApiError ? chatErrorText(failed.code, failed.message) : (failed?.message ?? streamError)

  return { turns, statuses, error: error ?? streamError, pending: mutation.isPending, send: mutation.mutate }
}
