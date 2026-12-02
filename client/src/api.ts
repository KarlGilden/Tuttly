export type Session = {
  id: string
  created_at: string
  last_activity_at: string
}

export type Correction = {
  original: string
  corrected: string
  explanation: string
  category: string
}

export type Message = {
  id: string
  role: 'user' | 'assistant'
  text: string
  review?: {
    status: 'succeeded' | 'failed'
    corrections: Correction[]
  }
}

export type SessionDetail = Session & { transcript: Message[] }
export type Turn = { user_message: Message; assistant_message: Message }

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
    if (response.status === 401) throw new Error('Your sign-in expired. Sign in again to continue.')
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'The API could not complete the request.')
  }
  return response.json()
}
