import { PageTitle } from '../components/page-title'
import { buttonClass } from '../lib/ui-classes'

export function CrashPage() {
  return (
    <main className="mx-auto flex w-full max-w-page flex-col items-start gap-gutter p-gutter py-12">
      <PageTitle name="Something went wrong" />
      <h1 className="font-bold tracking-tight text-3xl">Something went wrong.</h1>
      <a href="/" className={buttonClass('quiet')}>
        Back to home
      </a>
    </main>
  )
}
