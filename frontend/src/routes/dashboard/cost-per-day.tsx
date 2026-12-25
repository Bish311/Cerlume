import type { AnalyticsSummary } from '../../api/types'
import { TableScroll } from '../../components/table-scroll'
import { peakOf } from '../../lib/analytics'
import { formatDate, formatMicroUsd } from '../../lib/format'

export function CostPerDay({ rows }: { rows: AnalyticsSummary['cost_per_day'] }) {
  if (rows.length === 0) {
    return <p className="text-muted">No model spend in this window</p>
  }
  const peak = peakOf(rows, 'cost_microusd')
  return (
    <TableScroll label="LLM spend per day">
      <table className="w-full text-left">
        <thead className="bg-raised text-sm text-muted">
          <tr>
            <th scope="col" className="px-3 py-2 font-normal">Day</th>
            <th scope="col" className="px-3 py-2 font-normal">Task</th>
            <th scope="col" className="w-1/2 px-3 py-2 font-normal">Spend</th>
            <th scope="col" className="px-3 py-2 text-right font-normal">Cost</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={`${row.day}-${row.task}`} className="border-t border-line">
              <td className="px-3 py-2 whitespace-nowrap">{formatDate(row.day)}</td>
              <td className="px-3 py-2">{row.task}</td>
              <td className="px-3 py-2">
                <meter
                  aria-label={`${row.task} spend on ${formatDate(row.day)}`}
                  min={0}
                  max={peak}
                  value={row.cost_microusd}
                  aria-valuetext={formatMicroUsd(row.cost_microusd)}
                  className="h-2 w-full accent-accent"
                />
              </td>
              <td className="px-3 py-2 text-right tabular-nums">{formatMicroUsd(row.cost_microusd)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableScroll>
  )
}
