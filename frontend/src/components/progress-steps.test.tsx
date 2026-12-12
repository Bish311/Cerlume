import { cleanup, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { ProgressSteps } from './progress-steps'

afterEach(cleanup)

describe('ProgressSteps', () => {
  it('lists the six steps in order with their status', () => {
    render(
      <ProgressSteps
        steps={{
          validate: { step: 'validate', status: 'done', detail: '' },
          compress: { step: 'compress', status: 'running', detail: '' },
          dedupe: { step: 'dedupe', status: 'skipped', detail: 'not needed' },
        }}
      />,
    )
    const items = within(screen.getByRole('list', { name: 'Progress' })).getAllByRole('listitem')
    expect(items.map((item) => item.textContent)).toEqual([
      'Validate: done',
      'Compress: running',
      'Dedupe: skipped (not needed)',
      'Enrich: waiting',
      'Embed: waiting',
      'Save: waiting',
    ])
  })
})
