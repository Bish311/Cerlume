import type { SyntheticEvent } from 'react'
import { TILE_CLASS } from '../lib/ui-classes'

interface ProductPhotoProps {
  src: string
  alt: string
  loading?: 'lazy' | 'eager'
}

function fitToShape(event: SyntheticEvent<HTMLImageElement>) {
  const image = event.currentTarget
  image.dataset.shape = image.naturalWidth < image.naturalHeight ? 'tall' : 'wide'
}

export function ProductPhoto({ src, alt, loading = 'lazy' }: ProductPhotoProps) {
  return (
    <div className={`${TILE_CLASS} flex items-center justify-center overflow-hidden p-[8%]`}>
      <img src={src} alt={alt} loading={loading} onLoad={fitToShape} className="size-full object-contain text-tile-ink mix-blend-multiply forced-colors:mix-blend-normal data-[shape=tall]:w-auto data-[shape=wide]:h-auto data-[shape]:rounded-control" />
    </div>
  )
}
