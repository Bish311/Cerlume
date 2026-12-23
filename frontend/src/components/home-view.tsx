import { memo } from 'react'
import { useDepartments } from '../api/departments'
import { SECTIONS_CLASS } from '../lib/ui-classes'
import { DepartmentTiles } from './department-tiles'
import { ProductShelf } from './product-shelf'
import { HomeSkeleton } from './skeletons'
import { ViewState } from './view-state'

export const HomeView = memo(function HomeView() {
  const departments = useDepartments()

  return (
    <>
      <h1 className="sr-only">Browse Cerlume</h1>
      <ViewState
        query={departments}
        onRetry={departments.refetch}
        empty="No products yet"
        emptyStatuses={[]}
        isEmpty={(list) => list.departments.length === 0}
        loading={<HomeSkeleton />}
      >
        {(list) => (
          <div className={SECTIONS_CLASS}>
            <DepartmentTiles departments={list.departments} />
            {list.departments.map((department) => (
              <ProductShelf key={department.slug} department={department} />
            ))}
          </div>
        )}
      </ViewState>
    </>
  )
})
