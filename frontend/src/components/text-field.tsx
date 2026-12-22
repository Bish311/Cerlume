import type { InputHTMLAttributes } from 'react'
import { FIELD_CLASS } from '../lib/ui-classes'

interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
}

export function TextField({ label, className = '', ...input }: TextFieldProps) {
  return (
    <label className="flex flex-col gap-1">
      <span>{label}</span>
      <input {...input} className={`${FIELD_CLASS} ${className}`} />
    </label>
  )
}
