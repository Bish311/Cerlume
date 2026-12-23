import type { AnalyticsSummary } from '../../api/types'
import { TableScroll } from '../../components/table-scroll'

export function ZeroResultQueries({ rows }: { rows: AnalyticsSummary['top_zero_result_queries'] }) {
  if (rows.length === 0) {
    return <p className="text-muted">Every logged search returned results</p>
  }
  return (
    <TableScroll label="Searches with no results">
      <table className="w-full text-left">
        <thead className="bg-raised text-sm text-muted">
          <tr>
            <th scope="col" className="px-3 py-2 font-normal">Query</th>
            <th scope="col" className="px-3 py-2 text-right font-normal">Searches</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.query_text} className="border-t border-line">
              <td className="px-3 py-2 wrap-anywhere">{row.query_text}</td>
              <td className="px-3 py-2 text-right tabular-nums">{row.count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableScroll>
  )
}
