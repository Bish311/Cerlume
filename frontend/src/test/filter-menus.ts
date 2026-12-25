import { fireEvent, screen, waitFor } from '@testing-library/react'
import { expect } from 'vitest'
import { FOUND, TITLE, inTurn, reply, searchCount, sentForm, start, submit } from './search-app'

export function filtersButton(): HTMLElement {
  return screen.getByRole('button', { name: /^Filters/ })
}

export function select(name: string): HTMLSelectElement {
  return screen.getByRole<HTMLSelectElement>('combobox', { name })
}

export function choose(name: string, value: string) {
  fireEvent.change(select(name), { target: { value } })
}

export function item(name: string) {
  return screen.queryByRole('button', { name: `Remove filter ${name}` })
}

export function found(parsed: object, relaxed: string[] = []) {
  return reply({ ...FOUND, parsed, relaxed })
}

export async function opened(...answers: (() => Promise<Response>)[]) {
  start(null, inTurn(...answers))
  submit('grey sofa')
  await screen.findByText(TITLE)
  fireEvent.click(filtersButton())
}

export async function sent(count: number): Promise<[unknown, unknown]> {
  await waitFor(() => {
    expect(searchCount()).toBe(count)
  })
  await screen.findByText(TITLE)
  const form = sentForm()
  return [JSON.parse(form.get('filters') as string), JSON.parse(form.get('cleared') as string)]
}
