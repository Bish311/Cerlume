import { Link } from 'react-router'
import type { Product } from '../../api/types'
import { scrollNearest } from '../../lib/reveal'
import { buttonClass } from '../../lib/ui-classes'

interface ProductActionsProps {
  product: Product
  confirming: boolean
  pending: boolean
  onAsk: () => void
  onConfirm: () => void
}

export function ProductActions({ product, confirming, pending, onAsk, onConfirm }: ProductActionsProps) {
  return (
    <div className="flex gap-2 whitespace-nowrap">
      <Link
        to={`/dashboard/edit/${product.id}`}
        aria-label={`Edit ${product.title}`}
        className={buttonClass('secondary', 'sm')}
      >
        Edit
      </Link>
      {confirming ? (
        <button
          ref={scrollNearest}
          type="button"
          disabled={pending}
          onClick={(event) => {
            if (event.detail <= 1) {
              onConfirm()
            }
          }}
          onKeyDown={(event) => {
            if (event.repeat && event.key === 'Enter') {
              event.preventDefault()
            }
          }}
          className={buttonClass('danger', 'sm')}
        >
          Confirm delete
        </button>
      ) : (
        <button
          type="button"
          disabled={pending}
          aria-label={`Delete ${product.title}`}
          onClick={onAsk}
          className={buttonClass('danger', 'sm')}
        >
          Delete
        </button>
      )}
    </div>
  )
}
