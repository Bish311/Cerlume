interface ProductPhotoProps {
  src: string
  alt: string
  loading?: 'lazy' | 'eager'
}

export function ProductPhoto({ src, alt, loading = 'lazy' }: ProductPhotoProps) {
  return (
    <div className="aspect-square w-full overflow-hidden rounded-card bg-tile p-[8%]">
      <img src={src} alt={alt} loading={loading} className="size-full object-contain text-tile-ink mix-blend-multiply" />
    </div>
  )
}
