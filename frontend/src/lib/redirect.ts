const DEFAULT_NEXT = '/dashboard'
const LOGIN_PATH = '/login'

export function safeNext(value: string | null): string {
  if (value?.startsWith('/') && !value.startsWith('//') && !value.includes('\\')) {
    return value
  }
  return DEFAULT_NEXT
}

export function loginPath(pathname: string, search: string): string {
  return `${LOGIN_PATH}?next=${encodeURIComponent(pathname + search)}`
}
