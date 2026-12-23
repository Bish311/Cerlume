import type { ReactNode } from 'react'
import { ApiError } from '../api/client'
import { quotaText } from '../lib/quota'
import { buttonClass } from '../lib/ui-classes'

const NOT_FOUND = 404
const DEFAULT_EMPTY_STATUSES = [NOT_FOUND]

interface QueryLike<T> {
  isPending: boolean
  isError: boolean
  error: Error | null
  data: T | undefined
  isFetching?: boolean
}

interface ViewStateProps<T> {
  query: QueryLike<T>
  empty: string
  emptyStatuses?: number[]
  isEmpty: (data: T) => boolean
  children: (data: T) => ReactNode
  loading?: ReactNode
  emptyHint?: ReactNode
  onRetry?: () => unknown
}

export function ViewState<T>(props: ViewStateProps<T>) {
  const { query, empty, emptyStatuses = DEFAULT_EMPTY_STATUSES, isEmpty, children, loading, emptyHint, onRetry } = props
  const { error, data } = query
  const emptyView = (
    <div className="py-12">
      <p className="text-xl font-bold">{empty}</p>
      {emptyHint && <p className="mt-1 text-muted">{emptyHint}</p>}
    </div>
  )
  if (query.isPending) {
    return loading ?? <p role="status" className="py-12 text-center text-muted">Loading...</p>
  }
  if (error instanceof ApiError && emptyStatuses.includes(error.status)) {
    return emptyView
  }
  if (query.isError && !(onRetry && data !== undefined)) {
    const traceId = error instanceof ApiError ? error.traceId : ''
    const text = error instanceof ApiError ? quotaText(error.code) : undefined
    return (
      <div role="alert" className="py-12">
        <p className="text-xl font-bold text-danger">{text ?? error?.message ?? 'Something went wrong'}</p>
        {traceId && <p className="mt-1 text-sm text-muted">Trace id: {traceId}</p>}
        {onRetry && (
          <button
            type="button"
            disabled={query.isFetching}
            onClick={() => {
              document.getElementById('content')?.focus({ preventScroll: true })
              onRetry()
            }}
            className={`mt-3 max-sm:min-h-11 ${buttonClass('secondary', 'sm')}`}
          >
            Try again
          </button>
        )}
      </div>
    )
  }
  if (data === undefined || isEmpty(data)) {
    return emptyView
  }
  return <>{children(data)}</>
}
