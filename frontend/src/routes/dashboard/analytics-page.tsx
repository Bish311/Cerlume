import type { ReactNode } from 'react'
import { useAnalyticsSummary } from '../../api/analytics'
import type { AnalyticsSummary } from '../../api/types'
import { PageTitle } from '../../components/page-title'
import { ViewState } from '../../components/view-state'
import { peakOf } from '../../lib/analytics'
import { formatDate, formatMillis, formatPercent } from '../../lib/format'
import { CostPerDay } from './cost-per-day'
import { ZeroResultQueries } from './zero-result-queries'

const NO_VALUE = '–'

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="text-2xl font-bold tabular-nums">{value}</dd>
    </div>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="font-bold tracking-tight text-xl">{title}</h2>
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
    <ul className="grid grid-cols-[minmax(0,8rem)_minmax(0,1fr)_auto] gap-x-3 gap-y-2">
      {rows.map((row) => (
        <li key={row.day} className="col-span-3 grid grid-cols-subgrid items-center">
          <span className="text-sm text-muted">{formatDate(row.day)}</span>
          <meter
            aria-label={`Searches on ${formatDate(row.day)}`}
            min={0}
            max={peak}
            value={row.count}
            className="h-2 w-full accent-accent"
          />
          <span className="min-w-12 text-right tabular-nums">{row.count}</span>
        </li>
      ))}
    </ul>
  )
}

function Headline({ data }: { data: AnalyticsSummary }) {
  const seen = data.searches_per_day.length > 0
  return (
    <dl className="flex flex-wrap gap-x-12 gap-y-4">
      <Stat label="Zero-result rate" value={seen ? formatPercent(data.zero_result_rate) : NO_VALUE} />
      <Stat label="Latency p50" value={seen ? formatMillis(data.latency_p50_ms) : NO_VALUE} />
      <Stat label="Latency p95" value={seen ? formatMillis(data.latency_p95_ms) : NO_VALUE} />
    </dl>
  )
}

export function AnalyticsPage() {
  const query = useAnalyticsSummary()
  return (
    <div className="flex flex-col gap-8">
      <PageTitle name="Analytics" />
      <h1 className="font-bold tracking-tight text-3xl">Analytics</h1>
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
