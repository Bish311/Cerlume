import type { AnalyticsSummary } from '../../api/types'
import { peakOf } from '../../lib/analytics'
import { formatDate, formatMicroUsd } from '../../lib/format'

export function CostPerDay({ rows }: { rows: AnalyticsSummary['cost_per_day'] }) {
  if (rows.length === 0) {
    return <p className="text-muted">No model spend in this window</p>
  }
  const peak = peakOf(rows, 'cost_microusd')
  return (
    <table className="w-full text-left">
      <thead className="text-sm text-muted">
        <tr>
          <th className="py-1 font-normal">Day</th>
          <th className="py-1 font-normal">Task</th>
          <th className="w-1/2 py-1 font-normal">Spend</th>
          <th className="py-1 text-right font-normal">Cost</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={`${row.day}-${row.task}`} className="border-t border-line">
            <td className="py-1">{formatDate(row.day)}</td>
            <td className="py-1">{row.task}</td>
            <td className="py-1 pr-3">
              <meter
                aria-label={`${row.task} spend on ${formatDate(row.day)}`}
                min={0}
                max={peak}
                value={row.cost_microusd}
                className="h-2 w-full accent-accent"
              />
            </td>
            <td className="py-1 text-right">{formatMicroUsd(row.cost_microusd)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
