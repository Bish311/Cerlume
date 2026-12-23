export const MAX_IMAGE_BYTES = 10 * 1024 * 1024
export const IMAGE_TOO_LARGE = 'Images must be 10 MB or smaller.'
export const IMAGE_WRONG_TYPE = 'Choose a JPEG, PNG or WebP photo.'
export const IMAGE_LOST_HINT = 'Add the image again to apply filters'
const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp']
export const IMAGE_ACCEPT = IMAGE_TYPES.join(',')

export function imageProblem(file: File): string | null {
  if (!IMAGE_TYPES.includes(file.type)) {
    return IMAGE_WRONG_TYPE
  }
  return file.size > MAX_IMAGE_BYTES ? IMAGE_TOO_LARGE : null
}
