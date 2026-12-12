import type { FormValues } from '../lib/product-form'

interface ProductFieldsProps {
  values: FormValues
  onChange: (field: keyof FormValues, value: string) => void
  withText: boolean
}

const INPUT_CLASS = 'w-full rounded-card border border-line bg-surface px-3 py-2 text-fg'

function Field({
  label,
  field,
  props,
  multiline = false,
}: {
  label: string
  field: keyof FormValues
  props: ProductFieldsProps
  multiline?: boolean
}) {
  const shared = {
    value: props.values[field],
    className: INPUT_CLASS,
    onChange: (event: { target: { value: string } }) => {
      props.onChange(field, event.target.value)
    },
  }
  return (
    <label className="flex flex-col gap-1">
      <span>{label}</span>
      {multiline ? <textarea rows={3} {...shared} /> : <input type="text" {...shared} />}
    </label>
  )
}

export function ProductFields(props: ProductFieldsProps) {
  return (
    <>
      <Field label="Title" field="title" props={props} />
      <Field label="Brand" field="brand" props={props} />
      <div className="grid grid-cols-2 gap-4">
        <Field label="Price (USD)" field="price" props={props} />
        <Field label="Stock" field="inventory" props={props} />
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
