export function peakOf<K extends string>(rows: Record<K, number>[], key: K): number {
  let largest = 0
  for (const row of rows) {
    if (row[key] > largest) {
      largest = row[key]
    }
  }
  return largest
}
