import { useEffect, useEffectEvent, useState } from 'react'

export function useLater<T>(run: (value: T) => void, delayMs: number) {
  const [waiting, setWaiting] = useState<T>()
  const fire = useEffectEvent(run)

  useEffect(() => {
    if (waiting === undefined) {
      return
    }
    const timer = setTimeout(() => {
      setWaiting(undefined)
      fire(waiting)
    }, delayMs)
    return () => {
      clearTimeout(timer)
    }
  }, [waiting, delayMs])

  return setWaiting
}
