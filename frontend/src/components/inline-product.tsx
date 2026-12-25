import { Link } from 'react-router'
import { useProduct } from '../api/products'
import { formatPrice, shortTitle } from '../lib/format'
import { ProductPhoto } from './product-photo'

export function InlineProduct({ id }: { id: string }) {
  const { data, isPending, isError } = useProduct(id)
  if (isPending) {
    return <span className="text-muted">Loading product...</span>
  }
  if (isError) {
    return <span className="text-muted">Product unavailable</span>
  }
  return (
    <Link
      to={`/p/${data.id}`}
      target="_blank"
      rel="noopener noreferrer"
      className="group relative my-2 flex max-w-sm items-center gap-3 rounded-card bg-surface p-2"
    >
      <div className="w-16 shrink-0">
        <ProductPhoto src={data.card_image_url} alt={data.title} />
      </div>
      <span className="flex min-w-0 flex-col">
        <span aria-hidden="true" className="line-clamp-2 break-words text-sm font-medium group-hover:underline">
          {shortTitle(data.title, data.brand)}
        </span>
        <span className="font-bold">{formatPrice(data.price_cents)}</span>
      </span>
      <span className="sr-only">(opens in new tab)</span>
    </Link>
  )
}
