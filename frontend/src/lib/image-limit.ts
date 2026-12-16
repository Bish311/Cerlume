export const MAX_IMAGE_BYTES = 10 * 1024 * 1024
export const IMAGE_TOO_LARGE = 'Images must be 10 MB or smaller.'

export function imageSizeProblem(file: File): string | null {
  return file.size > MAX_IMAGE_BYTES ? IMAGE_TOO_LARGE : null
}
