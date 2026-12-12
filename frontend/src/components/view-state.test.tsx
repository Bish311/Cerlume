import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { ApiError } from '../api/client'
import { ViewState } from './view-state'

afterEach(cleanup)

const base = { isPending: false, isError: false, error: null, data: undefined }

function show(query: Parameters<typeof ViewState<string[]>>[0]['query']) {
  render(
    <ViewState query={query} empty="Nothing here" isEmpty={(rows) => rows.length === 0}>
      {(rows) => <p>{rows.join(',')}</p>}
    </ViewState>,
  )
}

describe('ViewState', () => {
  it('shows loading while pending', () => {
    show({ ...base, isPending: true })
    expect(screen.getByRole('status').textContent).toBe('Loading...')
  })

  it('shows the message and trace id on error', () => {
    show({ ...base, isError: true, error: new ApiError(500, 'internal_error', 'boom', 'trace-bish1') })
    expect(screen.getByRole('alert').textContent).toContain('boom')
    expect(screen.getByRole('alert').textContent).toContain('trace-bish1')
  })

  it('shows the empty state for a 404', () => {
    show({ ...base, isError: true, error: new ApiError(404, 'not_found', 'missing', 't') })
    expect(screen.getByText('Nothing here')).toBeTruthy()
  })

  it('shows the empty state for empty data', () => {
    show({ ...base, data: [] })
    expect(screen.getByText('Nothing here')).toBeTruthy()
  })

  it('renders the data', () => {
    show({ ...base, data: ['a', 'b'] })
    expect(screen.getByText('a,b')).toBeTruthy()
  })
})
