import { buttonClass } from '../lib/ui-classes'

interface PagerProps {
  offset: number
  total: number
  pageSize: number
  onOffset: (offset: number) => void
}

export function Pager({ offset, total, pageSize, onOffset }: PagerProps) {
  return (
    <nav aria-label="Pages" className="mt-6 flex items-center justify-center gap-4 text-sm">
      <button
        type="button"
        disabled={offset === 0}
        onClick={() => {
          onOffset(Math.max(0, offset - pageSize))
        }}
        className={`max-sm:min-h-11 ${buttonClass('secondary', 'sm')}`}
      >
        Previous
      </button>
      <span className="text-muted">
        {offset + 1} to {Math.min(offset + pageSize, total)} of {total}
      </span>
      <button
        type="button"
        disabled={offset + pageSize >= total}
        onClick={() => {
          onOffset(offset + pageSize)
        }}
        className={`max-sm:min-h-11 ${buttonClass('secondary', 'sm')}`}
      >
        Next
      </button>
    </nav>
  )
}
