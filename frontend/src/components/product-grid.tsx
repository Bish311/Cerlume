import type { Product } from '../api/types'
import { GRID_CLASS } from '../lib/ui-classes'
import { ProductCard } from './product-card'

export function ProductGrid({ products }: { products: Product[] }) {
  return (
    <ul className={GRID_CLASS}>
      {products.map((product) => (
        <li key={product.id}>
          <ProductCard product={product} />
        </li>
      ))}
    </ul>
  )
}
