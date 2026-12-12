import type { ChatTurn } from '../api/types'

export const MAX_HISTORY_TURNS = 20
export const MAX_HISTORY_CHARS = 24000

export function recent(turns: ChatTurn[]): ChatTurn[] {
  const kept = turns.slice(-MAX_HISTORY_TURNS)
  let total = 0
  for (const item of kept) {
    total += item.content.length
  }
  let start = 0
  for (const item of kept) {
    if (total <= MAX_HISTORY_CHARS) {
      break
    }
    total -= item.content.length
    start += 1
  }
  return kept.slice(start)
}
