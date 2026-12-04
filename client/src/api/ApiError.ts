import type { Message } from './types'

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly savedMessage?: Message,
  ) {
    super(message)
  }

  get submissionRejected() {
    return [401, 403, 404, 422].includes(this.status)
  }
}
