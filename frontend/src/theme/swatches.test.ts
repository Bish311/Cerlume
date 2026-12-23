import { describe, expect, it } from 'vitest'
import { VOCAB } from '../lib/vocab'
import css from './swatches.css?raw'

function rule(colour: string): RegExp {
  return new RegExp(`\\[data-colour='${colour}'\\] \\{\\s*background: [^;]+;`)
}

describe('swatches', () => {
  it('has a rule for every colour except other', () => {
    for (const colour of VOCAB.colour) {
      if (colour !== 'other') {
        expect(css, colour).toMatch(rule(colour))
      }
    }
    expect(css).not.toMatch(rule('other'))
  })
})
