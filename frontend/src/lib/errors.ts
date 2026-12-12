export class ConfigError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'ConfigError'
  }
}

export const STREAM_CUT_SHORT = 'The connection closed before the server finished'
