import { TILE_CLASS } from '../lib/ui-classes'

interface ProductPhotoProps {
  src: string
  alt: string
  loading?: 'lazy' | 'eager'
}

export function ProductPhoto({ src, alt, loading = 'lazy' }: ProductPhotoProps) {
  return (
    <div className={`${TILE_CLASS} overflow-hidden p-[8%]`}>
      <img src={src} alt={alt} loading={loading} className="size-full object-contain text-tile-ink mix-blend-multiply forced-colors:mix-blend-normal" />
    </div>
  )
}
