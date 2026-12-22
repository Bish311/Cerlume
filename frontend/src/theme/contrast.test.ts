import { describe, expect, it } from 'vitest'
import { contrastRatio } from './contrast'
import css from './tokens.css?raw'

const TOKENS = [
  'accent',
  'accent-ink',
  'bg',
  'butter',
  'danger',
  'fg',
  'line',
  'muted',
  'surface',
  'surface-raised',
  'tile',
]
const PAIR = /--([\w-]+):\s*light-dark\((#[0-9a-f]{6}),\s*(#[0-9a-f]{6})\)/g
const RULES = [
  { minimum: 4.5, fronts: ['fg', 'muted'], backs: ['bg', 'surface', 'surface-raised', 'butter'] },
  { minimum: 4.5, fronts: ['accent', 'danger'], backs: ['bg', 'surface'] },
  { minimum: 4.5, fronts: ['accent-ink'], backs: ['accent'] },
  { minimum: 3, fronts: ['line'], backs: ['bg', 'surface'] },
]

const light = new Map<string, string>()
const dark = new Map<string, string>()
for (const [, name = '', lightValue = '', darkValue = ''] of css.matchAll(PAIR)) {
  light.set(name, lightValue)
  dark.set(name, darkValue)
}

const TILE_INK = /--color-tile-ink:\s*(#[0-9a-f]{6});/.exec(css)?.[1] ?? ''

describe('contrastRatio', () => {
  it('gives 21 for black on white', () => {
    expect(contrastRatio('#000000', '#ffffff')).toBe(21)
  })
})

describe.each([
  { theme: 'light', colors: light },
  { theme: 'dark', colors: dark },
])('$theme palette', ({ colors }) => {
  it('defines every colour token', () => {
    expect([...colors.keys()].sort()).toEqual(TOKENS)
  })

  it('keeps text on a photo tile readable', () => {
    expect(contrastRatio(TILE_INK, colors.get('tile') ?? '')).toBeGreaterThanOrEqual(4.5)
  })

  it.each(RULES)('keeps $fronts readable at $minimum to 1 on $backs', ({ minimum, fronts, backs }) => {
    for (const front of fronts) {
      for (const back of backs) {
        const ratio = contrastRatio(colors.get(front) ?? '', colors.get(back) ?? '')
        expect(ratio, `${front} on ${back}`).toBeGreaterThanOrEqual(minimum)
      }
    }
  })
})
