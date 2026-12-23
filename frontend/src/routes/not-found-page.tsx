import { NotFound } from '../components/not-found'
import { PageTitle } from '../components/page-title'

export function NotFoundPage() {
  return (
    <>
      <PageTitle name="Page not found" />
      <NotFound heading="Page not found" />
    </>
  )
}
