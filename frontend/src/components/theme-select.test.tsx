import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { THEME_KEY } from '../lib/theme'
import { ThemeSelect } from './theme-select'

afterEach(cleanup)

beforeEach(() => {
  localStorage.clear()
  document.documentElement.removeAttribute('data-theme')
})

function themeSelect() {
  return screen.getByRole<HTMLSelectElement>('combobox', { name: 'Theme' })
}

describe('ThemeSelect', () => {
  it('offers System, Light and Dark with System chosen by default', () => {
    render(<ThemeSelect />)
    const labels = screen.getAllByRole('option').map((option) => option.textContent)
    expect(labels).toEqual(['System', 'Light', 'Dark'])
    expect(themeSelect().value).toBe('system')
  })

  it('starts from the stored choice', () => {
    localStorage.setItem(THEME_KEY, 'dark')
    render(<ThemeSelect />)
    expect(themeSelect().value).toBe('dark')
  })

  it('applies and stores the picked theme', () => {
    render(<ThemeSelect />)
    fireEvent.change(themeSelect(), { target: { value: 'dark' } })
    expect(themeSelect().value).toBe('dark')
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(localStorage.getItem(THEME_KEY)).toBe('dark')

    fireEvent.change(themeSelect(), { target: { value: 'system' } })
    expect(document.documentElement.hasAttribute('data-theme')).toBe(false)
    expect(localStorage.getItem(THEME_KEY)).toBe('system')
  })

  it('follows a choice made in another tab', () => {
    render(<ThemeSelect />)
    localStorage.setItem(THEME_KEY, 'dark')
    fireEvent(window, new StorageEvent('storage', { key: THEME_KEY }))
    expect(themeSelect().value).toBe('dark')
    expect(document.documentElement.dataset.theme).toBe('dark')

    localStorage.clear()
    fireEvent(window, new StorageEvent('storage', { key: null }))
    expect(themeSelect().value).toBe('system')
    expect(document.documentElement.hasAttribute('data-theme')).toBe(false)
  })
})
