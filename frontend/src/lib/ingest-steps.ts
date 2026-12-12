export type StepName = 'validate' | 'compress' | 'dedupe' | 'enrich' | 'embed' | 'upsert'
export type StepStatus = 'running' | 'done' | 'skipped'

export interface StepEvent {
  step: StepName
  status: StepStatus
  detail: string
}

export type IngestSteps = Partial<Record<StepName, StepEvent>>

export const STEP_LABELS: Record<StepName, string> = {
  validate: 'Validate',
  compress: 'Compress',
  dedupe: 'Dedupe',
  enrich: 'Enrich',
  embed: 'Embed',
  upsert: 'Save',
}

export const STEP_ORDER: StepName[] = ['validate', 'compress', 'dedupe', 'enrich', 'embed', 'upsert']
const STATUSES: StepStatus[] = ['running', 'done', 'skipped']

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

export function isStepEvent(value: unknown): value is StepEvent {
  return (
    isRecord(value) &&
    typeof value.step === 'string' &&
    STEP_ORDER.some((name) => name === value.step) &&
    typeof value.status === 'string' &&
    STATUSES.some((status) => status === value.status) &&
    typeof value.detail === 'string'
  )
}

export function doneProductId(value: unknown): string | null {
  return isRecord(value) && typeof value.product_id === 'string' ? value.product_id : null
}

export function errorMessage(value: unknown): string {
  return isRecord(value) && typeof value.message === 'string' ? value.message : 'Upload failed'
}
