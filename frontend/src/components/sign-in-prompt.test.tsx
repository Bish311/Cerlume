import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SignInPrompt } from './sign-in-prompt'

afterEach(cleanup)

function show(onClose: () => void) {
  render(
    <MemoryRouter initialEntries={['/chat']}>
      <SignInPrompt message="You've used today's free searches. Sign in for more." onClose={onClose} />
    </MemoryRouter>,
  )
}

describe('SignInPrompt', () => {
  it('is a labelled modal dialog whose button links to the login page', () => {
    show(() => undefined)
    const dialog = screen.getByRole('dialog')
    expect(dialog.getAttribute('aria-modal')).toBe('true')
    expect(dialog.textContent).toContain("You've used today's free searches. Sign in for more.")
    const link = screen.getByRole('link', { name: 'Sign in' })
    expect(link.getAttribute('href')).toBe('/login?next=%2Fchat')
  })

  it('closes from the button and from Escape', () => {
    const onClose = vi.fn()
    show(onClose)
    fireEvent.click(screen.getByRole('button', { name: 'Not now' }))
    fireEvent.keyDown(screen.getByRole('dialog'), { key: 'Escape' })
    expect(onClose).toHaveBeenCalledTimes(2)
  })
})
