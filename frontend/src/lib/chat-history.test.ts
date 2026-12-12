import { describe, expect, it } from 'vitest'
import type { ChatTurn } from '../api/types'
import { MAX_HISTORY_CHARS, MAX_HISTORY_TURNS, recent } from './chat-history'

const BIG_TURN_CHARS = 4000

function turn(index: number, size: number): ChatTurn {
  return { role: index % 2 === 0 ? 'user' : 'assistant', content: String(index).padEnd(size, 'x') }
}

function total(turns: ChatTurn[]): number {
  let sum = 0
  for (const item of turns) {
    sum += item.content.length
  }
  return sum
}

describe('recent', () => {
  it('keeps short histories whole', () => {
    const turns = [turn(0, 10), turn(1, 10)]
    expect(recent(turns)).toEqual(turns)
  })

  it('caps the number of turns', () => {
    const turns: ChatTurn[] = []
    for (let index = 0; index < MAX_HISTORY_TURNS + 5; index += 1) {
      turns.push(turn(index, 5))
    }
    expect(recent(turns)).toEqual(turns.slice(-MAX_HISTORY_TURNS))
  })

  it('drops the oldest turns until the characters fit', () => {
    const turns: ChatTurn[] = []
    for (let index = 0; index < 10; index += 1) {
      turns.push(turn(index, BIG_TURN_CHARS))
    }
    const kept = recent(turns)
    expect(total(kept)).toBeLessThanOrEqual(MAX_HISTORY_CHARS)
    expect(kept).toEqual(turns.slice(-kept.length))
    expect(kept).toHaveLength(MAX_HISTORY_CHARS / BIG_TURN_CHARS)
  })
})
