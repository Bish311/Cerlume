import type { ReactNode } from 'react'
import { useAnalyticsSummary } from '../../api/analytics'
import type { AnalyticsSummary } from '../../api/types'
import { ViewState } from '../../components/view-state'
import { peakOf } from '../../lib/analytics'
import { formatDate, formatMillis, formatPercent } from '../../lib/format'
import { CostPerDay } from './cost-per-day'
import { ZeroResultQueries } from './zero-result-queries'

const NO_VALUE = '–'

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

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="font-display text-xl">{title}</h2>
      {children}
    </section>
  )
}

function SearchesPerDay({ rows }: { rows: AnalyticsSummary['searches_per_day'] }) {
  if (rows.length === 0) {
    return <p className="text-muted">No searches in this window</p>
  }
  const peak = peakOf(rows, 'count')
  return (
    <ul className="flex flex-col gap-2">
      {rows.map((row) => (
        <li key={row.day} className="grid grid-cols-[8rem_1fr_3rem] items-center gap-3">
          <span className="text-sm text-muted">{formatDate(row.day)}</span>
          <meter
            aria-label={`Searches on ${formatDate(row.day)}`}
            min={0}
            max={peak}
            value={row.count}
            className="h-2 w-full accent-accent"
          />
          <span className="text-right">{row.count}</span>
        </li>
      ))}
    </ul>
  )
}

function Headline({ data }: { data: AnalyticsSummary }) {
  const seen = data.searches_per_day.length > 0
  return (
    <dl className="grid gap-4 sm:grid-cols-3">
      <Stat label="Zero-result rate" value={seen ? formatPercent(data.zero_result_rate) : NO_VALUE} />
      <Stat label="Latency p50" value={seen ? formatMillis(data.latency_p50_ms) : NO_VALUE} />
      <Stat label="Latency p95" value={seen ? formatMillis(data.latency_p95_ms) : NO_VALUE} />
    </dl>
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
            <Headline data={data} />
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
