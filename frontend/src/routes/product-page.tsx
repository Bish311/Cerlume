import { Link, useParams } from 'react-router'
import { useProduct } from '../api/products'
import { AttributeList } from '../components/attribute-list'
import { PageTitle } from '../components/page-title'
import { ProductPhoto } from '../components/product-photo'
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
      <PageTitle name={query.data?.title ?? 'Product'} />
      <Link to="/" className="inline-flex min-h-11 items-center self-start text-accent">
        Back to browsing
      </Link>
      <ViewState
        query={query}
        onRetry={query.refetch}
        empty="Product not found"
        emptyStatuses={MISSING_STATUSES}
        isEmpty={() => false}
      >
        {(product) => (
          <article className="grid gap-section md:grid-cols-2">
            <ProductPhoto src={product.image_url} alt={product.title} loading="eager" />
            <div className="flex min-w-0 flex-col gap-gutter break-words">
              <h1 className="font-bold tracking-tight text-3xl">{product.title}</h1>
              <p className="text-2xl font-bold">{formatPrice(product.price_cents)}</p>
              {product.description && <p className="text-muted">{product.description}</p>}
              <AttributeList product={product} />
            </div>
          </article>
        )}
      </ViewState>
    </div>
  )
}
