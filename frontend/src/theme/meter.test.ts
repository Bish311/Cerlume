import { describe, expect, it } from 'vitest'
import css from '../index.css?raw'

function ownRule(selector: string, token: string): RegExp {
  return new RegExp(`[{}]\\s*${selector} \\{\\s*background: var\\(${token}\\);\\s*\\}`)
}

describe('meter colours', () => {
  it('gives each pseudo-element its own rule with a theme token', () => {
    expect(css).toMatch(ownRule('meter::-webkit-meter-bar', '--color-raised'))
    expect(css).toMatch(ownRule('meter::-webkit-meter-optimum-value', '--color-accent'))
    expect(css).toMatch(ownRule('meter::-moz-meter-bar', '--color-accent'))
    expect(css).not.toMatch(/#[0-9a-f]{3,8}\b/i)
  })

  it('colours the Firefox track without touching other browsers', () => {
    expect(css).toMatch(/@supports selector\(::-moz-meter-bar\) \{\s*meter \{\s*background: var\(--color-raised\);/)
  })

  it('outlines the track in forced colours so an empty bar still shows', () => {
    expect(css).toMatch(/@media \(forced-colors: active\) \{\s*meter::-webkit-meter-bar \{\s*border: 1px solid CanvasText;/)
  })
})
