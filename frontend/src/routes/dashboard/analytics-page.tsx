import { useAnalyticsSummary } from '../../api/analytics'
import type { AnalyticsSummary } from '../../api/types'
import { ViewState } from '../../components/view-state'
import { peakOf } from '../../lib/analytics'
import {
  formatDate,
  formatMicroUsd,
  formatMillis,
  formatPercent,
} from '../../lib/format'

interface AnalyticsPageProps {
  token?: string
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-card border border-line bg-surface p-4">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="font-display text-3xl">{value}</dd>
    </div>
  )
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="font-display text-xl">{title}</h2>
      {children}
    </section>
  )
}

function SearchesPerDay({ rows }: { rows: AnalyticsSummary['searches_per_day'] }) {
  const peak = peakOf(rows, 'count')
  return (
    <ul className="flex flex-col gap-2">
      {rows.map((row) => (
        <li key={row.day} className="grid grid-cols-[8rem_1fr_3rem] items-center gap-3">
          <span className="text-sm text-muted">{formatDate(row.day)}</span>
          <progress
            aria-label={`Searches on ${formatDate(row.day)}`}
            value={row.count}
            max={peak}
            className="h-2 w-full accent-accent"
          />
          <span className="text-right">{row.count}</span>
        </li>
      ))}
    </ul>
  )
}

function CostPerDay({ rows }: { rows: AnalyticsSummary['cost_per_day'] }) {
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
              <progress
                aria-label={`${row.task} spend on ${formatDate(row.day)}`}
                value={row.cost_microusd}
                max={peak}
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

function ZeroResultQueries({ rows }: { rows: AnalyticsSummary['top_zero_result_queries'] }) {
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

export function AnalyticsPage({ token }: AnalyticsPageProps) {
  const query = useAnalyticsSummary(token)
  return (
    <div className="flex flex-col gap-8">
      <h1 className="font-display text-3xl">Analytics</h1>
      <ViewState
        query={query}
        empty="No searches logged yet"
        isEmpty={(data) => data.searches_per_day.length === 0 && data.cost_per_day.length === 0}
      >
        {(data) => (
          <>
            <dl className="grid gap-4 sm:grid-cols-3">
              <Stat label="Zero-result rate" value={formatPercent(data.zero_result_rate)} />
              <Stat label="Latency p50" value={formatMillis(data.latency_p50_ms)} />
              <Stat label="Latency p95" value={formatMillis(data.latency_p95_ms)} />
            </dl>
            <Section title="Searches per day">
              <SearchesPerDay rows={data.searches_per_day} />
            </Section>
            <Section title="LLM spend per day">
              <CostPerDay rows={data.cost_per_day} />
            </Section>
            <Section title="Top zero-result queries">
              <ZeroResultQueries rows={data.top_zero_result_queries} />
            </Section>
          </>
        )}
      </ViewState>
    </div>
  )
}
