export type Session = {
  id: string
  created_at: string
  last_activity_at: string
}

export type Correction = {
  id: string
  original: string
  corrected: string
  explanation: string
  category: string
}

export type Message = {
  id: string
  role: 'user' | 'assistant'
  text: string
  created_at: string
}

export type Component = 'reply' | 'review'
export type Turn = {
  user_message: Message
  reply?: { status: 'succeeded'; message: Message } | { status: 'failed'; error: 'reply_generation_failed' }
  review?: { status: 'succeeded' } | { status: 'failed'; error: 'review_generation_failed' }
  corrections?: Correction[]
}

export type SessionDetail = Session & { turns: Turn[] }

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly savedMessage?: Message,
  ) {
    super(message)
  }
}

export async function apiRequest<Result>(
  getToken: () => Promise<string | null>,
  path: string,
  options: { method?: 'POST'; body?: object; signal?: AbortSignal } = {},
): Promise<Result> {
  const token = await getToken()
  if (!token) throw new Error('Sign in again to continue.')

  const headers = new Headers({ Authorization: `Bearer ${token}` })
  if (options.body) headers.set('Content-Type', 'application/json')
  const response = await fetch(`/api${path}`, {
    method: options.method,
    headers,
    signal: options.signal,
    body: options.body ? JSON.stringify(options.body) : undefined,
  })

  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = body?.detail
    const message = response.status === 401
      ? 'Your sign-in expired. Sign in again to continue.'
      : typeof detail === 'string' ? detail
        : detail?.code === 'chat_generation_unavailable' ? 'Chat generation is unavailable.'
          : 'The API could not complete the request.'
    throw new ApiError(message, response.status, detail?.user_message)
  }
  return response.json()
}
