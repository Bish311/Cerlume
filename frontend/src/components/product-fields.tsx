import type { FormValues } from '../lib/product-form'

interface ProductFieldsProps {
  values: FormValues
  onChange: (field: keyof FormValues, value: string) => void
  withText: boolean
}

interface FieldProps {
  label: string
  field: keyof FormValues
  props: ProductFieldsProps
  multiline?: boolean
  inputMode?: 'decimal' | 'numeric'
  hint?: string
}

const INPUT_CLASS = 'w-full rounded-card border border-line bg-surface px-3 py-2 text-fg'
const BRAND_HINT_ID = 'brand-hint'

function Field({ label, field, props, multiline = false, inputMode, hint }: FieldProps) {
  const shared = {
    value: props.values[field],
    className: INPUT_CLASS,
    onChange: (event: { target: { value: string } }) => {
      props.onChange(field, event.target.value)
    },
  }
  return (
    <div className="flex flex-col gap-1">
      <label className="flex flex-col gap-1">
        <span>{label}</span>
        {multiline ? (
          <textarea rows={3} {...shared} />
        ) : (
          <input
            type="text"
            inputMode={inputMode}
            aria-describedby={hint ? BRAND_HINT_ID : undefined}
            {...shared}
          />
        )}
      </label>
      {hint && (
        <p id={BRAND_HINT_ID} className="text-sm text-muted">
          {hint}
        </p>
      )}
    </div>
  )
}

export function ProductFields(props: ProductFieldsProps) {
  return (
    <>
      <Field label="Title" field="title" props={props} />
      <Field
        label="Brand"
        field="brand"
        props={props}
        hint={props.withText ? 'A brand cannot be cleared once it is set.' : undefined}
      />
      <div className="grid grid-cols-2 gap-4">
        <Field label="Price (USD)" field="price" props={props} inputMode="decimal" />
        <Field label="Stock" field="inventory" props={props} inputMode="numeric" />
      </div>
      {props.withText && (
        <>
          <Field label="Details" field="details" props={props} multiline />
          <Field label="Description" field="description" props={props} multiline />
        </>
      )}
    </>
  )
}
