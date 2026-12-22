import { useState, type SyntheticEvent } from 'react'
import { useSession } from '../../api/auth'
import { uploadProduct } from '../../api/dashboard'
import { ProductFields } from '../../components/product-fields'
import { RunStatus } from '../../components/run-status'
import { imageSizeProblem } from '../../lib/image-limit'
import { isAdmin } from '../../lib/ownership'
import { PRIVATE_UPLOAD_NOTICE } from '../../lib/private-notice'
import { EMPTY_VALUES, uploadFormData, validateValues, type FormValues } from '../../lib/product-form'
import { useIngestRun } from '../../lib/use-ingest-run'

export function UploadPage() {
  const [values, setValues] = useState<FormValues>(EMPTY_VALUES)
  const [image, setImage] = useState<File | undefined>()
  const [formError, setFormError] = useState<string | null>(null)
  const run = useIngestRun()
  const { session } = useSession()

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    const problem = validateValues(values) ?? (image ? imageSizeProblem(image) : 'Choose a photo')
    setFormError(problem)
    if (problem || !image) {
      return
    }
    const form = uploadFormData(values, image)
    run.start((token, onEvent) => uploadProduct(form, token, onEvent))
  }

  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-6">
      <h1 className="font-bold tracking-tight text-3xl">Upload a product</h1>
      {session && !isAdmin(session.user) && <p className="text-muted">{PRIVATE_UPLOAD_NOTICE}</p>}
      <form onSubmit={submit} className="flex flex-col gap-4">
        <label className="flex flex-col gap-1">
          <span>Photo</span>
          <input
            type="file"
            accept="image/*"
            onChange={(event) => {
              setImage(event.target.files?.[0])
            }}
            className="text-muted"
          />
        </label>
        <ProductFields
          values={values}
          withText={false}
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
          Upload
        </button>
      </form>
      {run.started && <RunStatus steps={run.steps} productId={run.productId} error={run.error} />}
    </div>
  )
}
