export type ButtonVariant = 'primary' | 'secondary' | 'quiet' | 'danger'

const BUTTON_BASE = 'inline-flex items-center justify-center rounded-control disabled:opacity-60'

const BUTTON_VARIANTS: Record<ButtonVariant, string> = {
  primary: 'bg-accent font-semibold text-accent-ink',
  secondary: 'border border-line text-fg',
  quiet: 'text-accent',
  danger: 'border border-line text-danger',
}

const BUTTON_SIZES = {
  md: 'min-h-11 px-5 py-2',
  sm: 'min-h-9 px-3 py-1 text-sm',
}

export function buttonClass(variant: ButtonVariant, size: 'md' | 'sm' = 'md'): string {
  return `${BUTTON_BASE} ${BUTTON_VARIANTS[variant]} ${BUTTON_SIZES[size]}`
}

export const FIELD_CLASS =
  'min-h-11 w-full rounded-control border border-line bg-surface px-3 py-2 text-fg placeholder:text-muted'

export const ICON_BUTTON_CLASS =
  'inline-flex size-11 shrink-0 items-center justify-center rounded-control disabled:opacity-60'

export const TILE_CLASS = 'aspect-square w-full rounded-card bg-tile'

export const CARD_CLASS = 'flex flex-col gap-1'

export const GRID_CLASS = 'grid grid-cols-2 gap-x-5 gap-y-8 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5'

export const LISTING_CLASS = 'flex flex-col gap-gutter'

export const SECTIONS_CLASS = 'flex flex-col gap-section'

export const TILE_ROW_CLASS =
  'grid grid-cols-[repeat(auto-fill,minmax(max(4.5rem,30%),1fr))] gap-x-3 gap-y-4 sm:grid-cols-5 sm:gap-x-4 lg:grid-cols-9'

export const TILE_COLUMN_CLASS = 'flex flex-col gap-2'

export const SHELF_HEADER_CLASS = 'mb-1 flex items-center justify-between gap-gutter'

export const SHELF_CLASS =
  '-mx-1 flex snap-x scroll-px-1 gap-3 overflow-x-auto p-1 scrollbar-thin scrollbar-thumb-transparent scrollbar-track-transparent hover:scrollbar-thumb-line focus-within:scrollbar-thumb-line sm:gap-4'

export const SHELF_ITEM_CLASS = 'w-2/5 shrink-0 snap-start sm:w-[21%] lg:w-[14.6%]'
