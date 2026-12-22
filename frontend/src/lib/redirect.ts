const DEFAULT_NEXT = '/dashboard'
export const LOGIN_PATH = '/login'
const WHITESPACE = /\s/
const LAST_CONTROL_CODE = 0x1f
const DELETE_CODE = 0x7f

function hasUnsafeChar(value: string): boolean {
  for (const char of value) {
    const code = char.charCodeAt(0)
    if (code <= LAST_CONTROL_CODE || code === DELETE_CODE || WHITESPACE.test(char)) {
      return true
    }
  }
  return false
}

export function safeNext(value: string | null): string {
  const local = value?.startsWith('/') && !value.startsWith('//') && !value.includes('\\')
  if (value && local && !hasUnsafeChar(value)) {
    return value
  }
  return DEFAULT_NEXT
}

export function loginPath(pathname: string, search: string): string {
  return `${LOGIN_PATH}?next=${encodeURIComponent(pathname + search)}`
}
