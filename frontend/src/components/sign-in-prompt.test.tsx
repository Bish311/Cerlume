import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SignInPrompt } from './sign-in-prompt'

const MESSAGE = "You've used today's free searches. Sign in for more."

afterEach(cleanup)

function Harness({ onClose = () => undefined }: { onClose?: () => void }) {
  const [open, setOpen] = useState(false)
  return (
    <MemoryRouter initialEntries={['/chat']}>
      <button type="button" onClick={() => { setOpen(true) }}>
        Open
      </button>
      {open && (
        <SignInPrompt
          message={MESSAGE}
          onClose={() => {
            onClose()
            setOpen(false)
          }}
        />
      )}
    </MemoryRouter>
  )
}

function openFromTrigger() {
  render(<Harness />)
  const trigger = screen.getByRole('button', { name: 'Open' })
  trigger.focus()
  fireEvent.click(trigger)
  return trigger
}

describe('SignInPrompt', () => {
  it('is a labelled modal dialog whose button links to the login page', () => {
    openFromTrigger()
    const dialog = screen.getByRole('dialog', { name: MESSAGE })
    expect(dialog.getAttribute('aria-modal')).toBe('true')
    const link = screen.getByRole('link', { name: 'Sign in' })
    expect(link.getAttribute('href')).toBe('/login?next=%2Fchat')
  })

  it('moves focus to the Sign in link when it opens', () => {
    openFromTrigger()
    expect(document.activeElement).toBe(screen.getByRole('link', { name: 'Sign in' }))
  })

  it('closes on Escape pressed anywhere and returns focus to the trigger', () => {
    const trigger = openFromTrigger()
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(document.activeElement).toBe(trigger)
  })

  it('closes from the Not now button and returns focus to the trigger', () => {
    const onClose = vi.fn()
    render(<Harness onClose={onClose} />)
    const trigger = screen.getByRole('button', { name: 'Open' })
    trigger.focus()
    fireEvent.click(trigger)
    fireEvent.click(screen.getByRole('button', { name: 'Not now' }))
    expect(onClose).toHaveBeenCalledOnce()
    expect(document.activeElement).toBe(trigger)
  })

  it.each([
    ['dismissed', true],
    ['closed by the page', false],
  ])('with no opener to return to, focuses the content only when %s', (_, byUser) => {
    const view = (open: boolean) => (
      <MemoryRouter>
        <main id="content" tabIndex={-1}>
          {open && <SignInPrompt message={MESSAGE} onClose={() => undefined} />}
        </main>
      </MemoryRouter>
    )
    const { rerender } = render(view(true))
    if (byUser) {
      fireEvent.keyDown(document, { key: 'Escape' })
    }
    rerender(view(false))
    expect(document.activeElement === screen.getByRole('main')).toBe(byUser)
  })

  it('keeps Tab and Shift+Tab inside the dialog', () => {
    openFromTrigger()
    const link = screen.getByRole('link', { name: 'Sign in' })
    const close = screen.getByRole('button', { name: 'Not now' })
    fireEvent.keyDown(document, { key: 'Tab', shiftKey: true })
    expect(document.activeElement).toBe(close)
    fireEvent.keyDown(document, { key: 'Tab' })
    expect(document.activeElement).toBe(link)
  })
})
