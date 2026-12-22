import { cleanup, render } from '@testing-library/react'
import { createElement } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { Icon } from '../components/icon'
import { buttonClass, FIELD_CLASS, ICON_BUTTON_CLASS, type ButtonVariant } from './ui-classes'

afterEach(cleanup)

const VARIANTS: ButtonVariant[] = ['primary', 'secondary', 'quiet', 'danger']
const ICONS = ['search', 'camera', 'close', 'filter'] as const

function classes(value: string) {
  return value.split(' ')
}

describe('buttonClass', () => {
  it.each(VARIANTS)('rounds %s and dims it when disabled', (variant) => {
    expect(classes(buttonClass(variant))).toEqual(expect.arrayContaining(['rounded-control', 'disabled:opacity-60']))
  })

  it('colours each variant', () => {
    expect(classes(buttonClass('primary'))).toEqual(expect.arrayContaining(['bg-accent', 'text-accent-ink']))
    expect(classes(buttonClass('secondary'))).toContain('border-line')
    expect(classes(buttonClass('quiet'))).toContain('text-accent')
    expect(buttonClass('quiet')).not.toMatch(/\bborder\b/)
    expect(classes(buttonClass('danger'))).toContain('text-danger')
  })

  it('sizes the button, medium unless asked', () => {
    expect(classes(buttonClass('primary'))).toContain('min-h-11')
    expect(classes(buttonClass('primary', 'sm'))).toContain('min-h-9')
  })
})

describe('shared classes', () => {
  it('makes icon buttons 44 px', () => {
    expect(classes(ICON_BUTTON_CLASS)).toContain('size-11')
  })

  it('styles fields', () => {
    expect(classes(FIELD_CLASS)).toEqual(
      expect.arrayContaining(['rounded-control', 'border-line', 'bg-surface', 'min-h-11']),
    )
  })
})

describe('Icon', () => {
  it.each(ICONS)('draws %s as a decorative outline', (name) => {
    const svg = render(createElement(Icon, { name })).container.querySelector('svg')
    expect(svg?.getAttribute('aria-hidden')).toBe('true')
    expect(svg?.getAttribute('stroke')).toBe('currentColor')
  })
})
