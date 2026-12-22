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
