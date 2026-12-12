import type { Product, SearchHit } from '../api/types'

export function productsOf(hits: SearchHit[]): Product[] {
  const products: Product[] = []
  for (const hit of hits) {
    products.push(hit.product)
  }
  return products
}
