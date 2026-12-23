import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { ApiError } from '../api/client'
import { ViewState } from './view-state'

afterEach(cleanup)

const base = { isPending: false, isError: false, error: null, data: undefined }

type Props = Parameters<typeof ViewState<string[]>>[0]

function show(query: Props['query'], extra: Pick<Props, 'loading' | 'emptyHint' | 'onRetry'> = {}) {
  render(
    <ViewState query={query} empty="Nothing here" {...extra} isEmpty={(rows) => rows.length === 0}>
      {(rows) => <p>{rows.join(',')}</p>}
    </ViewState>,
  )
}

describe('ViewState', () => {
  it('shows loading while pending', () => {
    show({ ...base, isPending: true })
    expect(screen.getByRole('status').textContent).toBe('Loading...')
  })

  it('shows the given placeholder instead while pending', () => {
    show({ ...base, isPending: true }, { loading: <p>Bish1 placeholder</p> })
    expect(screen.getByText('Bish1 placeholder')).toBeTruthy()
    expect(screen.queryByText('Loading...')).toBeNull()
  })

  it.each([
    [false, false],
    [true, true],
  ])('disables Try again while a retry is fetching: %s', (isFetching, disabled) => {
    show({ ...base, isError: true, error: new Error('Down'), isFetching }, { onRetry: () => undefined })
    expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Try again' }).disabled).toBe(disabled)
  })

  it('offers no retry unless one is given', () => {
    show({ ...base, isError: true, error: new Error('Down') })
    expect(screen.queryByRole('button')).toBeNull()
  })

  it('keeps data on screen when a refresh fails and a retry is given', () => {
    show({ ...base, isError: true, error: new Error('Down'), data: ['a', 'b'] }, { onRetry: () => undefined })
    expect(screen.getByText('a,b')).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('shows the error over data when no retry is given', () => {
    show({ ...base, isError: true, error: new Error('Down'), data: ['a', 'b'] })
    expect(screen.getByRole('alert').textContent).toBe('Down')
    expect(screen.queryByText('a,b')).toBeNull()
  })

  it('shows the message and trace id on error', () => {
    show({ ...base, isError: true, error: new ApiError(500, 'internal_error', 'boom', 'trace-bish1') })
    expect(screen.getByRole('alert').textContent).toContain('boom')
    expect(screen.getByRole('alert').textContent).toContain('Trace id: trace-bish1')
  })

  it('shows the empty state for a 404', () => {
    show({ ...base, isError: true, error: new ApiError(404, 'not_found', 'missing', 't') })
    expect(screen.getByText('Nothing here')).toBeTruthy()
  })

  it('shows the empty state for empty data', () => {
    show({ ...base, data: [] })
    expect(screen.getByText('Nothing here')).toBeTruthy()
  })

  it('shows the hint below the empty text only when given', () => {
    show({ ...base, data: [] })
    expect(screen.getByText('Nothing here').nextElementSibling).toBeNull()
    cleanup()
    show({ ...base, data: [] }, { emptyHint: 'Try fewer words.' })
    expect(screen.getByText('Nothing here').nextElementSibling?.textContent).toBe('Try fewer words.')
  })

  it('renders the data', () => {
    show({ ...base, data: ['a', 'b'] })
    expect(screen.getByText('a,b')).toBeTruthy()
  })
})
