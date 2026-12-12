import type { Product } from '../api/types'
import { formatDate } from '../lib/format'

interface Row {
  label: string
  value: string
}

function rowsFor(product: Product): Row[] {
  const rows: Row[] = []
  const optional: [string, string | null][] = [
    ['Brand', product.brand],
    ['Category', product.category],
    ['Colour', product.colour],
    ['Material', product.material],
    ['Style', product.style],
    ['Shape', product.shape],
  ]
  for (const [label, value] of optional) {
    if (value) {
      rows.push({ label, value })
    }
  }
  rows.push({
    label: 'Availability',
    value: product.inventory_count > 0 ? `${String(product.inventory_count)} in stock` : 'Sold out',
  })
  rows.push({ label: 'Added', value: formatDate(product.created_at) })
  return rows
}

export function AttributeList({ product }: { product: Product }) {
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
      {rowsFor(product).map((row) => (
        <div key={row.label} className="contents">
          <dt className="text-muted">{row.label}</dt>
          <dd>{row.value}</dd>
        </div>
      ))}
    </dl>
  )
}
