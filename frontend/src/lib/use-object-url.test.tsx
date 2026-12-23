import { cleanup, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { stubObjectUrls } from '../test/object-urls'
import { useObjectUrl } from './use-object-url'

let urls: ReturnType<typeof stubObjectUrls>

beforeEach(() => {
  urls = stubObjectUrls()
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const FIRST = new File(['a'], 'sofa.png', { type: 'image/png' })
const SECOND = new File(['b'], 'lamp.png', { type: 'image/png' })

function show(file: File | undefined, reactStrictMode = false) {
  const seen: (string | undefined)[] = []
  const hook = renderHook(
    (props: { file: File | undefined }) => {
      const url = useObjectUrl(props.file)
      seen.push(url)
      return url
    },
    { initialProps: { file }, reactStrictMode },
  )
  return { ...hook, seen }
}

describe('useObjectUrl', () => {
  it('makes no URL without a file', () => {
    expect(show(undefined).result.current).toBeUndefined()
    expect(urls.create).not.toHaveBeenCalled()
  })

  it('revokes the old URL when the file changes and on unmount', () => {
    const hook = show(FIRST)
    expect(hook.result.current).toBe('blob:bish-1')
    hook.seen.length = 0
    hook.rerender({ file: SECOND })
    expect(urls.revoke.mock.calls).toEqual([['blob:bish-1']])
    expect(hook.result.current).toBe('blob:bish-2')
    expect(hook.seen).not.toContain('blob:bish-1')
    hook.unmount()
    expect(urls.revoke.mock.calls).toEqual([['blob:bish-1'], ['blob:bish-2']])
  })

  it('never hands back a revoked URL when a removed file comes back', () => {
    const hook = show(FIRST)
    hook.rerender({ file: undefined })
    hook.seen.length = 0
    hook.rerender({ file: FIRST })
    expect(hook.seen).not.toContain('blob:bish-1')
    expect(hook.result.current).toBe('blob:bish-2')
  })

  it('leaves a live URL on screen under StrictMode', () => {
    const hook = show(FIRST, true)
    expect(urls.revoke).not.toHaveBeenCalledWith(hook.result.current)
    hook.unmount()
    expect(urls.revoke.mock.calls.length).toBe(urls.create.mock.calls.length)
  })
})
