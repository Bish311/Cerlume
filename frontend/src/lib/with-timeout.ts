export function withTimeout<T>(work: Promise<T>, ms: number): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const timer = setTimeout(() => {
      reject(new Error('Timed out'))
    }, ms)
    void work.then(resolve, reject).finally(() => {
      clearTimeout(timer)
    })
  })
}
