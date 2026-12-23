import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { vi } from 'vitest'
import { useBrowseSearch } from '../lib/use-browse-search'

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>
}

export function renderBrowse() {
  return renderHook(() => useBrowseSearch(), { wrapper })
}

export type BrowseHook = ReturnType<typeof renderBrowse>

export function pass(ms: number) {
  return act(() => vi.advanceTimersByTimeAsync(ms))
}

export async function submitSearch(hook: BrowseHook, text?: string) {
  if (text !== undefined) {
    act(() => {
      hook.result.current.setText(text)
    })
  }
  act(() => {
    hook.result.current.submit()
  })
  await pass(10)
}

export async function chooseCategory(hook: BrowseHook, wait = 500) {
  act(() => {
    hook.result.current.setFilter('category', 'lamp')
  })
  await pass(wait)
}
