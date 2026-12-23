import { useMemo, useSyncExternalStore } from 'react'

function objectUrlStore(file: File | undefined) {
  let url: string | undefined
  return {
    subscribe: (notify: () => void) => {
      if (!file) {
        return () => undefined
      }
      const made = URL.createObjectURL(file)
      url = made
      notify()
      return () => {
        URL.revokeObjectURL(made)
        url = undefined
      }
    },
    read: () => url,
  }
}

export function useObjectUrl(file: File | undefined): string | undefined {
  const store = useMemo(() => objectUrlStore(file), [file])
  return useSyncExternalStore(store.subscribe, store.read)
}
