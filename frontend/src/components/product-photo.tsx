export function ProductPhoto({ src, alt }: { src: string; alt: string }) {
  return (
    <div className="aspect-square w-full overflow-hidden rounded-card bg-tile p-[8%]">
      <img src={src} alt={alt} loading="lazy" className="size-full object-contain text-tile-ink mix-blend-multiply" />
    </div>
  )
}
