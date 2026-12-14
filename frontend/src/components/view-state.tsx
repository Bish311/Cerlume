import type { ReactNode } from 'react'
import { ApiError } from '../api/client'
import { quotaText } from '../lib/quota'

const NOT_FOUND = 404
const DEFAULT_EMPTY_STATUSES = [NOT_FOUND]

interface QueryLike<T> {
  isPending: boolean
  isError: boolean
  error: Error | null
  data: T | undefined
}

interface ViewStateProps<T> {
  query: QueryLike<T>
  empty: string
  emptyStatuses?: number[]
  isEmpty: (data: T) => boolean
  children: (data: T) => ReactNode
}

export function ViewState<T>({ query, empty, emptyStatuses = DEFAULT_EMPTY_STATUSES, isEmpty, children }: ViewStateProps<T>) {
  const { error, data } = query
  if (query.isPending) {
    return <p role="status" className="py-12 text-center text-muted">Loading...</p>
  }
  if (error instanceof ApiError && emptyStatuses.includes(error.status)) {
    return <p className="py-12 text-center text-muted">{empty}</p>
  }
  if (query.isError) {
    const traceId = error instanceof ApiError ? error.traceId : ''
    const text = error instanceof ApiError ? quotaText(error.code) : undefined
    return (
      <div role="alert" className="py-12 text-center text-danger">
        <p>{text ?? error?.message ?? 'Something went wrong'}</p>
        {traceId && <p className="mt-1 text-sm text-muted">Trace id: {traceId}</p>}
      </div>
    )
  }
  if (data === undefined || isEmpty(data)) {
    return <p className="py-12 text-center text-muted">{empty}</p>
  }
  return <>{children(data)}</>
}
