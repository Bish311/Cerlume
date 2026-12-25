import { describe, expect, it } from 'vitest'
import favicon from '../public/favicon.svg?raw'
import html from '../index.html?raw'

const MAX_DESCRIPTION = 155
const page = new DOMParser().parseFromString(html, 'text/html')

function content(selector: string): string {
  return page.head.querySelector(selector)?.getAttribute('content') ?? ''
}

describe('index.html', () => {
  it('links an SVG icon drawn without a font', () => {
    expect(page.head.querySelector('link[rel="icon"]')?.getAttribute('href')).toBe('/favicon.svg')
    const icon = new DOMParser().parseFromString(favicon, 'image/svg+xml')
    expect(icon.querySelector('path')).toBeTruthy()
    expect(icon.querySelector('text')).toBeNull()
  })

  it('describes the site in at most 155 characters', () => {
    const description = content('meta[name="description"]')
    expect(description).toContain('search')
    expect(description.length).toBeLessThanOrEqual(MAX_DESCRIPTION)
  })

  it('names the site for shared links without pointing at a domain', () => {
    expect(content('meta[property="og:title"]')).toBe('Cerlume')
    expect(content('meta[property="og:description"]')).toBe(content('meta[name="description"]'))
    expect(content('meta[property="og:type"]')).toBe('website')
    expect(page.head.querySelector('meta[property="og:image"], meta[property="og:url"]')).toBeNull()
  })
})
