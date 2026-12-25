import { useRef } from 'react'
import { IMAGE_ACCEPT } from '../lib/image-limit'
import { ICON_BUTTON_CLASS } from '../lib/ui-classes'
import { useObjectUrl } from '../lib/use-object-url'
import { Icon } from './icon'

interface PhotoButtonProps {
  image: File | undefined
  onImage: (file: File | undefined) => void
}

export function PhotoButton({ image, onImage }: PhotoButtonProps) {
  const url = useObjectUrl(image)
  const input = useRef<HTMLInputElement>(null)
  return (
    <div className="flex shrink-0 items-center gap-1">
      {image && (
        <>
          {url && <img src={url} alt="Your photo" className="size-9 rounded-control object-cover" />}
          <button
            type="button"
            aria-label="Remove photo"
            onClick={() => {
              input.current?.focus()
              onImage(undefined)
            }}
            className={`${ICON_BUTTON_CLASS} text-muted`}
          >
            <Icon name="close" />
          </button>
        </>
      )}
      <label
        className={`${ICON_BUTTON_CLASS} cursor-pointer text-muted has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent`}
      >
        <span className="sr-only">Search with a photo</span>
        <input
          ref={input}
          type="file"
          accept={IMAGE_ACCEPT}
          className="sr-only"
          onChange={(event) => {
            onImage(event.target.files?.[0])
            event.target.value = ''
          }}
        />
        <Icon name="camera" />
      </label>
    </div>
  )
}
