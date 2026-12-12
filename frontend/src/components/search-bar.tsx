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
        <span className="sr-only">Search furniture</span>
        <input
          type="search"
          value={text}
          maxLength={300}
          placeholder="Describe what you are looking for"
          onChange={(event) => {
            onTextChange(event.target.value)
          }}
          className="w-full rounded-card border border-line bg-surface px-4 py-2 text-fg placeholder:text-muted"
        />
      </label>
      <button
        type="submit"
        disabled={pending}
        className="rounded-card bg-accent px-5 py-2 font-semibold text-accent-ink disabled:opacity-50"
      >
        Search
      </button>
    </form>
  )
}
