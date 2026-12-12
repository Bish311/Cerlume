export function sentForm(init: RequestInit | undefined): FormData {
  const body = init?.body
  if (!(body instanceof FormData)) {
    throw new Error('expected a form body')
  }
  return body
}

export function sentJson(init: RequestInit | undefined): unknown {
  const body = init?.body
  if (typeof body !== 'string') {
    throw new Error('expected a json body')
  }
  return JSON.parse(body)
}
