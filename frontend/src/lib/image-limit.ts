export const MAX_IMAGE_BYTES = 10 * 1024 * 1024
export const IMAGE_TOO_LARGE = 'Images must be 10 MB or smaller.'
export const IMAGE_WRONG_TYPE = 'Choose an image file.'

export function imageProblem(file: File): string | null {
  if (!file.type.startsWith('image/')) {
    return IMAGE_WRONG_TYPE
  }
  return file.size > MAX_IMAGE_BYTES ? IMAGE_TOO_LARGE : null
}
