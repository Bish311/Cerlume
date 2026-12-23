import { Link, useParams, useSearchParams } from 'react-router'
import { useDepartments } from '../api/departments'
import { useProducts } from '../api/products'
import type { DepartmentSlug } from '../api/types'
import { NotFound } from '../components/not-found'
import { PageTitle } from '../components/page-title'
import { Pager } from '../components/pager'
import { ProductGrid } from '../components/product-grid'
import { GridSkeleton, ListingSkeleton } from '../components/skeletons'
import { ViewState } from '../components/view-state'
import { findDepartment } from '../lib/find-department'
import { LISTING_CLASS } from '../lib/ui-classes'

const PAGE_SIZE = 24
const PAGE_NUMBER = /^[1-9]\d*$/
const HEADING_CLASS = 'font-bold tracking-tight text-3xl'
const EMPTY_STATUSES = [404, 422]
const NOT_FOUND = 'Department not found'

function ProductListing({ heading, department }: { heading: string; department?: DepartmentSlug }) {
  const [params, setParams] = useSearchParams()
  const requested = params.get('page') ?? ''
  const page = PAGE_NUMBER.test(requested) ? Number(requested) : 1
  const offset = (page - 1) * PAGE_SIZE
  const products = useProducts(PAGE_SIZE, offset, department)

  function showOffset(next: number) {
    const nextPage = next / PAGE_SIZE + 1
    setParams(nextPage === 1 ? {} : { page: String(nextPage) })
  }

  return (
    <div className={LISTING_CLASS}>
      <h1 className={HEADING_CLASS}>{heading}</h1>
      <ViewState
        query={products}
        onRetry={products.refetch}
        empty={page === 1 ? 'No products yet' : 'No products on this page'}
        emptyStatuses={EMPTY_STATUSES}
        emptyHint={
          page > 1 && (
            <Link to="." className="inline-flex min-h-11 items-center font-semibold text-accent">
              Go to the first page
            </Link>
          )
        }
        isEmpty={(data) => data.items.length === 0}
        loading={<GridSkeleton count={PAGE_SIZE} />}
      >
        {(data) => (
          <>
            <ProductGrid products={data.items} />
            <Pager key={offset} offset={offset} total={data.total} pageSize={PAGE_SIZE} onOffset={showOffset} />
          </>
        )}
      </ViewState>
    </div>
  )
}

export function AllProductsPage() {
  return (
    <>
      <PageTitle name="All products" />
      <ProductListing heading="All products" />
    </>
  )
}

export function DepartmentPage() {
  const { slug } = useParams()
  const departments = useDepartments()
  const known = departments.data && findDepartment(departments.data, slug)

  return (
    <>
      <PageTitle name={known?.name ?? (departments.data && NOT_FOUND)} />
      <ViewState
        query={departments}
        onRetry={departments.refetch}
        empty=""
        emptyStatuses={[]}
        isEmpty={() => false}
        loading={<ListingSkeleton count={PAGE_SIZE} />}
      >
        {(list) => {
          const department = findDepartment(list, slug)
          if (department) {
            return <ProductListing heading={department.name} department={department.slug} />
          }
          return <NotFound heading={NOT_FOUND} />
        }}
      </ViewState>
    </>
  )
}
