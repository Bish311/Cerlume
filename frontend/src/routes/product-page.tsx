import { Link, useParams } from 'react-router'
import { useProduct } from '../api/products'
import { AttributeList } from '../components/attribute-list'
import { ViewState } from '../components/view-state'
import { formatPrice } from '../lib/format'

export function ProductPage() {
  const { id = '' } = useParams()
  const query = useProduct(id)

  return (
    <div className="flex flex-col gap-4">
      <Link to="/" className="self-start text-sm text-accent">
        Back to all products
      </Link>
      <ViewState query={query} empty="Product not found" isEmpty={() => false}>
        {(product) => (
          <article className="grid gap-8 md:grid-cols-2">
            <img
              src={product.image_url}
              alt={product.title}
              className="w-full rounded-card border border-line object-cover"
            />
            <div className="flex flex-col gap-4">
              <h1 className="font-display text-3xl">{product.title}</h1>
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
