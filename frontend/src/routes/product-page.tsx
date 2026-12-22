import { Link, useParams } from 'react-router'
import { useProduct } from '../api/products'
import { AttributeList } from '../components/attribute-list'
import { ViewState } from '../components/view-state'
import { formatPrice } from '../lib/format'

const NOT_FOUND = 404
const INVALID_ID = 422
const MISSING_STATUSES = [NOT_FOUND, INVALID_ID]

export function ProductPage() {
  const { id = '' } = useParams()
  const query = useProduct(id)

  return (
    <div className="flex flex-col gap-gutter">
      <Link to="/" className="self-start text-sm text-accent">
        Back to all products
      </Link>
      <ViewState query={query} empty="Product not found" emptyStatuses={MISSING_STATUSES} isEmpty={() => false}>
        {(product) => (
          <article className="grid gap-section md:grid-cols-2">
            <img
              src={product.image_url}
              alt={product.title}
              className="w-full rounded-card border border-line object-cover"
            />
            <div className="flex flex-col gap-gutter">
              <h1 className="font-bold tracking-tight text-3xl">{product.title}</h1>
              <p className="text-2xl font-semibold text-accent">
                {formatPrice(product.price_cents)}
              </p>
              <AttributeList product={product} />
              {product.description && <p className="text-muted">{product.description}</p>}
            </div>
          </article>
        )}
      </ViewState>
    </div>
  )
}
