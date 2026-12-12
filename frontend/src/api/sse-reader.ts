const EVENT_BREAK = /\r?\n\r?\n/
const LINE_BREAK = /\r?\n/
const DEFAULT_EVENT = 'message'

export type OnEvent = (event: string, data: unknown) => void

interface ParsedEvent {
  event: string
  data: unknown
}

function parseBlock(block: string): ParsedEvent | undefined {
  let event = DEFAULT_EVENT
  const dataLines: string[] = []
  for (const line of block.split(LINE_BREAK)) {
    if (line.startsWith('event:')) {
      event = line.slice('event:'.length).trim()
    } else if (line.startsWith('data:')) {
      dataLines.push(line.slice('data:'.length).trimStart())
    }
  }
  if (dataLines.length === 0) {
    return undefined
  }
  try {
    const data: unknown = JSON.parse(dataLines.join('\n'))
    return { event, data }
  } catch (error) {
    if (error instanceof SyntaxError) {
      return undefined
    }
    throw error
  }
}

function dispatchBlock(block: string, onEvent: OnEvent): void {
  const parsed = parseBlock(block)
  if (parsed) {
    onEvent(parsed.event, parsed.data)
  }
}

export async function readSse(response: Response, onEvent: OnEvent): Promise<void> {
  if (!response.body) {
    return
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  try {
    let buffer = ''
    for (;;) {
      const { done, value } = await reader.read()
      if (done) {
        break
      }
      buffer += value
      const blocks = buffer.split(EVENT_BREAK)
      buffer = blocks.pop() ?? ''
      for (const block of blocks) {
        dispatchBlock(block, onEvent)
      }
    }
    if (buffer.trim()) {
      dispatchBlock(buffer, onEvent)
    }
  } finally {
    await reader.cancel().catch(() => undefined)
  }
}
