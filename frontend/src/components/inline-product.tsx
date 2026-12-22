import { Link } from 'react-router'
import { useProduct } from '../api/products'
import { formatPrice } from '../lib/format'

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
      className="my-2 flex max-w-sm items-center gap-3 rounded-card border border-line bg-surface p-2"
    >
      <img src={data.image_url} alt={data.title} className="size-16 rounded-card object-cover" />
      <span className="flex flex-col">
        <span className="font-bold tracking-tight">{data.title}</span>
        <span className="font-semibold text-accent">{formatPrice(data.price_cents)}</span>
      </span>
    </Link>
  )
}
