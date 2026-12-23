import { buttonClass } from '../lib/ui-classes'

const EXAMPLES = ['A wooden desk lamp under $50', 'Compare two office chairs', 'Running shoes for daily training']

export function ChatExamples({ onPick }: { onPick: (text: string) => void }) {
  return (
    <div className="flex flex-wrap gap-2">
      {EXAMPLES.map((example) => (
        <button
          key={example}
          type="button"
          onClick={() => {
            onPick(example)
          }}
          className={`max-sm:min-h-11 ${buttonClass('secondary', 'sm')}`}
        >
          {example}
        </button>
      ))}
    </div>
  )
}
