import { Link } from 'react-router'
import type { Product } from '../api/types'
import { formatPrice, shortTitle } from '../lib/format'
import { ProductPhoto } from './product-photo'

export function ProductCard({ product }: { product: Product }) {
  return (
    <Link
      to={`/p/${product.id}`}
      target="_blank"
      rel="noopener noreferrer"
      className="group relative flex flex-col gap-1"
    >
      <ProductPhoto src={product.image_url} alt={product.title} />
      <p aria-hidden="true" className="mt-2 line-clamp-2 min-h-10 break-words text-sm font-medium group-hover:underline">
        {shortTitle(product.title, product.brand)}
      </p>
      <p className="font-bold">
        {formatPrice(product.price_cents)}
        {product.inventory_count === 0 && <span className="text-sm font-normal text-muted"> Sold out</span>}
      </p>
      <span className="sr-only">(opens in new tab)</span>
    </Link>
  )
}
