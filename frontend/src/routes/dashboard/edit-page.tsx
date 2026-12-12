import { useState, type SyntheticEvent } from 'react'
import { useParams } from 'react-router'
import { patchProduct } from '../../api/dashboard'
import { useProduct } from '../../api/products'
import type { Product } from '../../api/types'
import { ProductFields } from '../../components/product-fields'
import { RunStatus } from '../../components/run-status'
import { ViewState } from '../../components/view-state'
import { buildPatch, validateValues, valuesFromProduct, type FormValues } from '../../lib/product-form'
import { useIngestRun } from '../../lib/use-ingest-run'

const NOTHING_CHANGED = 'Nothing changed'

function EditForm({ product }: { product: Product }) {
  const [values, setValues] = useState<FormValues>(() => valuesFromProduct(product))
  const [formError, setFormError] = useState<string | null>(null)
  const run = useIngestRun()

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    const patch = buildPatch(product, values)
    const problem = validateValues(values) ?? (Object.keys(patch).length === 0 ? NOTHING_CHANGED : null)
    setFormError(problem)
    if (!problem) {
      run.start((token, onEvent) => patchProduct(product.id, patch, token, onEvent))
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-6">
      <h1 className="font-display text-3xl">Edit {product.title}</h1>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <ProductFields
          values={values}
          withText
          onChange={(field, value) => {
            setValues((previous) => ({ ...previous, [field]: value }))
          }}
        />
        {formError && (
          <p role="alert" className="text-danger">
            {formError}
          </p>
        )}
        <button
          type="submit"
          disabled={run.pending}
          className="rounded-card bg-accent px-5 py-2 font-semibold text-accent-ink disabled:opacity-60"
        >
          Save changes
        </button>
      </form>
      {run.started && <RunStatus steps={run.steps} productId={run.productId} error={run.error} />}
    </div>
  )
}

export function EditPage() {
  const { id = '' } = useParams()
  const query = useProduct(id)
  return (
    <ViewState query={query} empty="Product not found" isEmpty={() => false}>
      {(product) => <EditForm product={product} />}
    </ViewState>
  )
}
