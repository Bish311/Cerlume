import { useEffect } from 'react'
import { pingHealth } from './api/health'

export function App() {
  useEffect(() => {
    void pingHealth()
  }, [])

  return (
    <main className="mx-auto max-w-3xl p-6">
      <h1 className="text-2xl font-semibold">Cerlume</h1>
    </main>
  )
}
