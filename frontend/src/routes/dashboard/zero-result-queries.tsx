import type { AnalyticsSummary } from '../../api/types'

export function ZeroResultQueries({ rows }: { rows: AnalyticsSummary['top_zero_result_queries'] }) {
  if (rows.length === 0) {
    return <p className="text-muted">Every logged search returned results</p>
  }
  return (
    <table className="w-full text-left">
      <thead className="text-sm text-muted">
        <tr>
          <th className="py-1 font-normal">Query</th>
          <th className="py-1 text-right font-normal">Searches</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.query_text} className="border-t border-line">
            <td className="py-1">{row.query_text}</td>
            <td className="py-1 text-right">{row.count}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
