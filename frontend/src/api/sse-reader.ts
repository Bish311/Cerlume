const EVENT_BREAK = /\r?\n\r?\n/
const LINE_BREAK = /\r?\n/
const DEFAULT_EVENT = 'message'

export type OnEvent = (event: string, data: unknown) => void

function dispatchBlock(block: string, onEvent: OnEvent): void {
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
    return
  }
  try {
    const data: unknown = JSON.parse(dataLines.join('\n'))
    onEvent(event, data)
  } catch (error) {
    if (!(error instanceof SyntaxError)) {
      throw error
    }
  }
}

export async function readSse(response: Response, onEvent: OnEvent): Promise<void> {
  if (!response.body) {
    return
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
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
}
