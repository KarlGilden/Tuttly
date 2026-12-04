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

export type Submission = { id: string; text: string }
