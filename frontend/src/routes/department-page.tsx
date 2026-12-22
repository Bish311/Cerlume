import { Link, useParams, useSearchParams } from 'react-router'
import { useDepartments } from '../api/departments'
import { useProducts } from '../api/products'
import type { DepartmentList, DepartmentSlug } from '../api/types'
import { Pager } from '../components/pager'
import { ProductGrid } from '../components/product-grid'
import { ViewState } from '../components/view-state'
import { buttonClass } from '../lib/ui-classes'

const PAGE_SIZE = 24
const PAGE_NUMBER = /^[1-9]\d*$/
const HEADING_CLASS = 'font-bold tracking-tight text-3xl'

function departmentOf(list: DepartmentList, slug: string | undefined) {
  for (const department of list.departments) {
    if (department.slug === slug) {
      return department
    }
  }
  return undefined
}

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
    <div className="flex flex-col gap-gutter">
      <h1 className={HEADING_CLASS}>{heading}</h1>
      <ViewState
        query={products}
        empty={page === 1 ? 'No products yet' : 'No products on this page'}
        isEmpty={(data) => data.items.length === 0}
      >
        {(data) => (
          <>
            <ProductGrid products={data.items} />
            <Pager offset={offset} total={data.total} pageSize={PAGE_SIZE} onOffset={showOffset} />
          </>
        )}
      </ViewState>
    </div>
  )
}

export function AllProductsPage() {
  return <ProductListing heading="All products" />
}

export function DepartmentPage() {
  const { slug } = useParams()
  const departments = useDepartments()

  return (
    <ViewState query={departments} empty="" emptyStatuses={[]} isEmpty={() => false}>
      {(list) => {
        const department = departmentOf(list, slug)
        if (department) {
          return <ProductListing heading={department.name} department={department.slug} />
        }
        return (
          <div className="flex flex-col items-center gap-gutter py-12">
            <h1 className={HEADING_CLASS}>Department not found</h1>
            <Link to="/" className={buttonClass('quiet')}>
              Back to home
            </Link>
          </div>
        )
      }}
    </ViewState>
  )
}
