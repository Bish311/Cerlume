import { Link } from 'react-router'
import { buttonClass } from '../lib/ui-classes'

export function NotFound({ heading }: { heading: string }) {
  return (
    <div className="flex flex-col items-start gap-gutter py-12">
      <h1 className="font-bold tracking-tight text-3xl">{heading}</h1>
      <Link to="/" className={buttonClass('quiet')}>
        Back to home
      </Link>
    </div>
  )
}
