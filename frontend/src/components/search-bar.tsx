import { buttonClass, FIELD_CLASS } from '../lib/ui-classes'

interface SearchBarProps {
  text: string
  pending: boolean
  onTextChange: (text: string) => void
  onSubmit: () => void
}

export function SearchBar({ text, pending, onTextChange, onSubmit }: SearchBarProps) {
  return (
    <form
      role="search"
      className="flex gap-2"
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit()
      }}
    >
      <label className="flex-1">
        <span className="sr-only">Search products</span>
        <input
          type="search"
          value={text}
          maxLength={300}
          placeholder="Describe what you are looking for"
          onChange={(event) => {
            onTextChange(event.target.value)
          }}
          className={FIELD_CLASS}
        />
      </label>
      <button
        type="submit"
        disabled={pending}
        className={buttonClass('primary')}
      >
        Search
      </button>
    </form>
  )
}
