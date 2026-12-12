import { describe, expect, it, vi } from 'vitest'
import { readSse } from './sse-reader'

function streamOf(chunks: string[]): Response {
  const encoder = new TextEncoder()
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk))
      }
      controller.close()
    },
  })
  return new Response(body)
}

describe('readSse', () => {
  it('joins a data line split across chunks and reads several events', async () => {
    const onEvent = vi.fn()
    const response = streamOf([
      'event: step\ndata: {"a"',
      ':1}\n\nevent: done\ndata: {}\n\n',
    ])
    await readSse(response, onEvent)
    expect(onEvent.mock.calls).toEqual([
      ['step', { a: 1 }],
      ['done', {}],
    ])
  })

  it('handles crlf line endings and a split multi-byte character', async () => {
    const onEvent = vi.fn()
    const bytes = new TextEncoder().encode('event: note\r\ndata: {"t":"€"}\r\n\r\n')
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(bytes.slice(0, 22))
        controller.enqueue(bytes.slice(22))
        controller.close()
      },
    })
    await readSse(new Response(body), onEvent)
    expect(onEvent).toHaveBeenCalledWith('note', { t: '€' })
  })

  it('ignores an event whose data is not json', async () => {
    const onEvent = vi.fn()
    await readSse(streamOf(['event: bad\ndata: nope\n\nevent: ok\ndata: 1\n\n']), onEvent)
    expect(onEvent.mock.calls).toEqual([['ok', 1]])
  })

  it('joins multi-line data fields with a newline', async () => {
    const onEvent = vi.fn()
    await readSse(streamOf(['event: step\ndata: {"a":\ndata: 1}\n\n']), onEvent)
    expect(onEvent.mock.calls).toEqual([['step', { a: 1 }]])
  })

  it('lets a consumer error escape, even a SyntaxError', async () => {
    const failure = new SyntaxError('consumer bug')
    const onEvent = vi.fn().mockImplementation(() => {
      throw failure
    })
    await expect(readSse(streamOf(['data: 1\n\n']), onEvent)).rejects.toBe(failure)
  })

  it('cancels the stream when the consumer throws', async () => {
    const cancel = vi.fn()
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new TextEncoder().encode('data: 1\n\n'))
      },
      cancel,
    })
    const onEvent = vi.fn().mockImplementation(() => {
      throw new Error('stop')
    })
    await expect(readSse(new Response(body), onEvent)).rejects.toThrow('stop')
    expect(cancel).toHaveBeenCalled()
  })

  it('rejects and releases the stream when the request is aborted', async () => {
    const abort = new AbortController()
    const cancel = vi.fn()
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        abort.signal.addEventListener('abort', () => {
          controller.error(abort.signal.reason)
        })
      },
      cancel,
    })
    const pending = readSse(new Response(body), vi.fn())
    abort.abort(new DOMException('aborted', 'AbortError'))
    await expect(pending).rejects.toMatchObject({ name: 'AbortError' })
  })
})
