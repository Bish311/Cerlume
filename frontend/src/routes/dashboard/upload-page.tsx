import { useState, type SyntheticEvent } from 'react'
import { useSession } from '../../api/auth'
import { uploadProduct } from '../../api/dashboard'
import { PageTitle } from '../../components/page-title'
import { ProductFields } from '../../components/product-fields'
import { RunStatus } from '../../components/run-status'
import { IMAGE_ACCEPT, imageProblem } from '../../lib/image-limit'
import { isAdmin } from '../../lib/ownership'
import { PRIVATE_UPLOAD_NOTICE } from '../../lib/private-notice'
import { EMPTY_VALUES, uploadFormData, validateValues, type FormValues } from '../../lib/product-form'
import { buttonClass } from '../../lib/ui-classes'
import { useIngestRun } from '../../lib/use-ingest-run'

export function UploadPage() {
  const [values, setValues] = useState<FormValues>(EMPTY_VALUES)
  const [image, setImage] = useState<File | undefined>()
  const [formError, setFormError] = useState<string | null>(null)
  const run = useIngestRun()
  const { session } = useSession()

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    const problem = validateValues(values) ?? (image ? imageProblem(image) : 'Choose a photo')
    setFormError(problem)
    if (problem || !image) {
      return
    }
    const form = uploadFormData(values, image)
    run.start((token, onEvent) => uploadProduct(form, token, onEvent))
  }

  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-6">
      <PageTitle name="Upload" />
      <h1 className="font-bold tracking-tight text-3xl">Upload a product</h1>
      {session && !isAdmin(session.user) && <p className="text-muted">{PRIVATE_UPLOAD_NOTICE}</p>}
      <form onSubmit={submit} className="flex flex-col gap-4">
        <label className="flex flex-col gap-1">
          <span>Photo</span>
          <input
            type="file"
            accept={IMAGE_ACCEPT}
            onChange={(event) => {
              setImage(event.target.files?.[0])
            }}
            className="text-muted file:mr-3 file:min-h-11 file:rounded-control file:border file:border-line file:px-3 file:text-fg"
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
          className={buttonClass('primary')}
        >
          Upload
        </button>
      </form>
      {run.started && <RunStatus steps={run.steps} productId={run.productId} error={run.error} />}
    </div>
  )
}
