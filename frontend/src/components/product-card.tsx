import { Link } from 'react-router'
import type { Product } from '../api/types'
import { formatPrice } from '../lib/format'

export function ProductCard({ product }: { product: Product }) {
  return (
    <Link
      to={`/p/${product.id}`}
      target="_blank"
      rel="noopener noreferrer"
      className="flex w-full flex-col overflow-hidden rounded-card border border-line bg-surface transition-colors hover:bg-raised"
    >
      <img
        src={product.image_url}
        alt={product.title}
        loading="lazy"
        className="aspect-square w-full object-cover"
      />
      <div className="flex flex-1 flex-col gap-1 p-3">
        <h3 className="line-clamp-2 font-bold tracking-tight text-base">{product.title}</h3>
        {product.brand && <p className="text-sm text-muted">{product.brand}</p>}
        <p className="mt-auto pt-2 font-semibold text-accent">
          {formatPrice(product.price_cents)}
          {product.inventory_count === 0 && (
            <span className="ml-2 text-sm font-normal text-muted">Sold out</span>
          )}
        </p>
      </div>
    </Link>
  )
}
