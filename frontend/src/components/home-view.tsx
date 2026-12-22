import { useDepartments } from '../api/departments'
import { DepartmentTiles } from './department-tiles'
import { ProductShelf } from './product-shelf'
import { ViewState } from './view-state'

export function HomeView() {
  const departments = useDepartments()

  return (
    <>
      <h1 className="sr-only">Browse Cerlume</h1>
      <ViewState
        query={departments}
        empty="No products yet"
        emptyStatuses={[]}
        isEmpty={(list) => list.departments.length === 0}
      >
        {(list) => (
          <div className="flex flex-col gap-section">
            <DepartmentTiles departments={list.departments} />
            {list.departments.map((department) => (
              <ProductShelf key={department.slug} department={department} />
            ))}
          </div>
        )}
      </ViewState>
    </>
  )
}
