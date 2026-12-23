import {
  CARD_CLASS,
  GRID_CLASS,
  LISTING_CLASS,
  SECTIONS_CLASS,
  SHELF_CLASS,
  SHELF_HEADER_CLASS,
  SHELF_ITEM_CLASS,
  TILE_CLASS,
  TILE_COLUMN_CLASS,
  TILE_ROW_CLASS,
} from '../lib/ui-classes'

const DEPARTMENT_COUNT = 9
const SHELF_COUNT = 2
const SHELF_CARDS = 8
const BAR = 'rounded-chip bg-raised'
export const LOADING_TEXT = 'Loading products'

function LoadingText() {
  return <p role="status" className="sr-only">{LOADING_TEXT}</p>
}

function CardSkeleton() {
  return (
    <div className={CARD_CLASS}>
      <div className={TILE_CLASS} />
      <div className="mt-2 flex h-10 flex-col justify-around">
        <div className={`h-3 ${BAR}`} />
        <div className={`h-3 w-2/3 ${BAR}`} />
      </div>
      <div className="flex h-6 items-center">
        <div className={`h-3 w-1/4 ${BAR}`} />
      </div>
    </div>
  )
}

export function GridSkeleton({ count, silent = false }: { count: number; silent?: boolean }) {
  return (
    <>
      {!silent && <LoadingText />}
      <ul aria-hidden="true" className={`${GRID_CLASS} motion-safe:animate-pulse`}>
        {Array.from({ length: count }, (_, index) => (
          <li key={index}>
            <CardSkeleton />
          </li>
        ))}
      </ul>
    </>
  )
}

export function ListingSkeleton({ count }: { count: number }) {
  return (
    <div className={LISTING_CLASS}>
      <div aria-hidden="true" className="h-9 w-40 rounded-control bg-raised motion-safe:animate-pulse" />
      <GridSkeleton count={count} />
    </div>
  )
}

export function HomeSkeleton() {
  return (
    <>
      <LoadingText />
      <div aria-hidden="true" inert className={`${SECTIONS_CLASS} motion-safe:animate-pulse`}>
        <ul className={TILE_ROW_CLASS}>
          {Array.from({ length: DEPARTMENT_COUNT }, (_, index) => (
            <li key={index} className={TILE_COLUMN_CLASS}>
              <div className={TILE_CLASS} />
              <div className="flex h-5 items-center justify-center">
                <div className={`h-3 w-2/3 ${BAR}`} />
              </div>
            </li>
          ))}
        </ul>
        {Array.from({ length: SHELF_COUNT }, (_, shelf) => (
          <div key={shelf}>
            <div className={SHELF_HEADER_CLASS}>
              <div className="flex h-11 items-center">
                <div className={`h-6 w-32 ${BAR}`} />
              </div>
            </div>
            <ul className={SHELF_CLASS}>
              {Array.from({ length: SHELF_CARDS }, (_, index) => (
                <li key={index} className={SHELF_ITEM_CLASS}>
                  <CardSkeleton />
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </>
  )
}
