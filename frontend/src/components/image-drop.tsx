import { useState } from 'react'

interface ImageDropProps {
  image: File | undefined
  onImage: (file: File | undefined) => void
}

export function ImageDrop({ image, onImage }: ImageDropProps) {
  const [dragging, setDragging] = useState(false)
  const border = dragging ? 'border-accent' : 'border-line'
  return (
    <div
      onDragOver={(event) => {
        event.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => {
        setDragging(false)
      }}
      onDrop={(event) => {
        event.preventDefault()
        setDragging(false)
        const file = event.dataTransfer.files[0]
        if (file) {
          onImage(file)
        }
      }}
      className={`flex flex-wrap items-center gap-3 rounded-card border border-dashed ${border} bg-surface p-3 text-sm`}
    >
      <label className="cursor-pointer text-fg">
        <span className="font-semibold text-accent">Search by image</span>
        <span className="text-muted"> - drop a photo here or choose a file </span>
        <input
          type="file"
          accept="image/*"
          className="ml-1 text-muted"
          onChange={(event) => {
            onImage(event.target.files?.[0])
            event.target.value = ''
          }}
        />
      </label>
      {image && (
        <span className="flex items-center gap-2 text-fg">
          {image.name}
          <button
            type="button"
            onClick={() => {
              onImage(undefined)
            }}
            className="rounded-chip border border-line px-2 text-muted"
          >
            Remove image
          </button>
        </span>
      )}
    </div>
  )
}
