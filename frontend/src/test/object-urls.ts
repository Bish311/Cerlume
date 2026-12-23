import { vi } from 'vitest'

export function stubObjectUrls() {
  let made = 0
  const create = vi.fn(() => {
    made += 1
    return `blob:bish-${String(made)}`
  })
  const revoke = vi.fn()
  vi.stubGlobal(
    'URL',
    class extends URL {
      static override createObjectURL = create
      static override revokeObjectURL = revoke
    },
  )
  return { create, revoke }
}
