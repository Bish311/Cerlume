import { useRef, useState } from 'react'
import { ICON_BUTTON_CLASS } from '../lib/ui-classes'
import { Icon } from './icon'
import { PhotoButton } from './photo-button'

interface SearchBarProps {
  text: string
  pending: boolean
  image: File | undefined
  onTextChange: (text: string) => void
  onSubmit: () => void
  onImage: (file: File | undefined) => void
}

export function SearchBar({ text, pending, image, onTextChange, onSubmit, onImage }: SearchBarProps) {
  const [dragging, setDragging] = useState(false)
  const field = useRef<HTMLInputElement>(null)
  const border = dragging ? 'border-accent' : 'border-line'
  return (
    <form
      role="search"
      className={`flex items-center gap-1 rounded-card border ${border} bg-surface has-[[type=search]:focus-visible]:outline-2 has-[[type=search]:focus-visible]:outline-offset-2 has-[[type=search]:focus-visible]:outline-accent`}
      onSubmit={(event) => {
        event.preventDefault()
        field.current?.focus({ preventScroll: true })
        onSubmit()
      }}
      onDragOver={(event) => {
        if (event.dataTransfer.types.includes('Files')) {
          event.preventDefault()
          setDragging(true)
        }
      }}
      onDragLeave={() => {
        setDragging(false)
      }}
      onDrop={(event) => {
        setDragging(false)
        const file = event.dataTransfer.files[0]
        if (file) {
          event.preventDefault()
          onImage(file)
        }
      }}
    >
      <button type="submit" aria-label="Search" disabled={pending} className={`${ICON_BUTTON_CLASS} text-muted`}>
        <Icon name="search" />
      </button>
      <label className="min-w-0 flex-1">
        <span className="sr-only">Search products</span>
        <input
          ref={field}
          type="search"
          value={text}
          maxLength={300}
          placeholder={'Try "wooden lamp under $80"'}
          onChange={(event) => {
            onTextChange(event.target.value)
          }}
          className="min-h-11 w-full bg-transparent text-fg placeholder:text-muted focus-visible:outline-none"
        />
      </label>
      <PhotoButton image={image} onImage={onImage} />
    </form>
  )
}
