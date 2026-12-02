import { SignInButton, UserButton, useAuth } from '@clerk/react'
import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { NavLink, Navigate, Route, Routes, useNavigate, useParams } from 'react-router'
import { apiRequest } from './api'
import type { Message, Session, SessionDetail, Turn } from './api'

const sessionsKey = ['sessions']
const sessionKey = (id: string) => ['sessions', id]
const dateFormat = new Intl.DateTimeFormat(undefined, {
  month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
})

export function App() {
  const { isLoaded, isSignedIn, sessionId } = useAuth()

  return (
    <>
      <header className="bg-ink text-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-7">
          <span className="text-2xl font-semibold tracking-tight">Tuttly</span>
          {isSignedIn && <UserButton />}
        </div>
      </header>
      {!isLoaded ? (
        <p className="mx-auto max-w-6xl px-5 py-10" role="status">Loading sign-in…</p>
      ) : isSignedIn ? (
        <Workspace key={sessionId} />
      ) : (
        <main className="mx-auto max-w-6xl px-5 py-16 sm:px-7">
          <h1 className="text-4xl font-semibold tracking-tight">Practise German</h1>
          <p className="mt-3 mb-6 max-w-md text-muted">
            Have a conversation in German and see corrections alongside your messages.
          </p>
          <SignInButton mode="modal">
            <button type="button" className="action">Sign in</button>
          </SignInButton>
        </main>
      )}
    </>
  )
}

function Workspace() {
  const [queryClient] = useState(() => new QueryClient({
    defaultOptions: { queries: { retry: false } },
  }))

  return (
    <QueryClientProvider client={queryClient}>
      <main className="mx-auto grid min-h-[calc(100dvh-4rem)] max-w-6xl md:grid-cols-[17rem_1fr]">
        <SessionList />
        <Routes>
          <Route index element={
            <section className="px-5 py-10 sm:px-8">
              <h1 className="text-3xl font-semibold tracking-tight">German practice</h1>
              <p className="mt-2 text-muted">Start a new session or open a previous conversation.</p>
            </section>
          } />
          <Route path="/sessions/:sessionId" element={<SessionRoute />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </QueryClientProvider>
  )
}

function SessionList() {
  const { getToken } = useAuth()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const sessions = useQuery({
    queryKey: sessionsKey,
    queryFn: ({ signal }) => apiRequest<Session[]>(getToken, '/sessions', { signal }),
  })
  const createSession = useMutation({
    mutationFn: () => apiRequest<Session>(getToken, '/sessions', { method: 'POST' }),
    onSuccess: (session) => {
      void queryClient.invalidateQueries({ queryKey: sessionsKey, exact: true })
      navigate(`/sessions/${session.id}`)
    },
  })

  return (
    <aside className="min-w-0 border-b border-line px-5 py-6 md:border-r md:border-b-0 md:px-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 md:block">
        <h2 className="text-lg font-semibold">Sessions</h2>
        <button
          type="button"
          className="action md:mt-3 md:w-full"
          disabled={createSession.isPending}
          onClick={() => createSession.mutate()}
        >
          {createSession.isPending ? 'Creating…' : 'New session'}
        </button>
      </div>
      {createSession.error && <p className="mb-4 text-sm text-red-800" role="alert">{createSession.error.message}</p>}
      {sessions.isPending && <p className="text-sm text-muted" role="status">Loading sessions…</p>}
      {sessions.error && (
        <p className="text-sm text-red-800" role="alert">
          {sessions.error.message}{' '}
          <button type="button" className="cursor-pointer underline" onClick={() => void sessions.refetch()}>Retry</button>
        </p>
      )}
      {sessions.data?.length === 0 && <p className="text-sm text-muted">No sessions yet.</p>}
      <nav aria-label="Sessions" className="max-h-40 overflow-auto md:max-h-[65dvh]">
        <ul className="space-y-1">
          {sessions.data?.map((session) => (
            <li key={session.id}>
              <NavLink
                to={`/sessions/${session.id}`}
                className="block rounded-md px-3 py-2 text-sm hover:bg-white aria-[current=page]:bg-tint aria-[current=page]:font-semibold"
              >
                {dateFormat.format(new Date(session.created_at))}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </aside>
  )
}

function SessionRoute() {
  const { sessionId } = useParams()
  return sessionId ? <Chat key={sessionId} sessionId={sessionId} /> : <Navigate to="/" replace />
}

function Chat({ sessionId }: { sessionId: string }) {
  const { getToken } = useAuth()
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState('')
  const transcript = useRef<HTMLOListElement>(null)
  const key = sessionKey(sessionId)
  const session = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => apiRequest<SessionDetail>(getToken, `/sessions/${encodeURIComponent(sessionId)}`, { signal }),
  })
  const send = useMutation({
    mutationFn: (text: string) => apiRequest<Turn>(getToken, '/chat', {
      method: 'POST',
      body: { session_id: sessionId, text },
    }),
    onSuccess: async (turn) => {
      await queryClient.cancelQueries({ queryKey: key, exact: true })
      queryClient.setQueryData<SessionDetail>(key, (previous) => {
        if (!previous) return previous
        const messages = [turn.user_message, turn.assistant_message]
        const newMessages = messages.filter((message) => !previous.transcript.some((saved) => saved.id === message.id))
        return { ...previous, transcript: [...previous.transcript, ...newMessages] }
      })
      setDraft('')
      void queryClient.invalidateQueries({ queryKey: sessionsKey })
    },
  })
  const messageCount = session.data?.transcript.length

  useEffect(() => {
    if (transcript.current) transcript.current.scrollTop = transcript.current.scrollHeight
  }, [messageCount])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (draft.trim() && !send.isPending) send.mutate(draft)
  }

  return (
    <section className="min-w-0 px-5 py-7 sm:px-8">
      <h1 className="text-3xl font-semibold tracking-tight">German practice</h1>
      {session.isPending && <p className="mt-4 text-muted" role="status">Loading conversation…</p>}
      {session.error && (
        <p className="mt-4 text-sm text-red-800" role="alert">
          {session.error.message}{' '}
          <button type="button" className="cursor-pointer underline" onClick={() => void session.refetch()}>Retry</button>
        </p>
      )}
      {session.data && (
        <div className="mt-5 overflow-hidden rounded-lg border border-line bg-white">
          <ol ref={transcript} aria-label="Conversation" className="flex h-[min(52dvh,34rem)] min-h-52 flex-col gap-5 overflow-y-auto p-4 sm:p-6">
            {session.data.transcript.length === 0 && <li className="text-muted">Say hello in German to begin.</li>}
            {session.data.transcript.map((message) => <ChatMessage key={message.id} message={message} />)}
          </ol>
          <form onSubmit={submit} className="border-t border-line p-4">
            {send.error && <p className="mb-3 text-sm text-red-800" role="alert">{send.error.message}</p>}
            <div className="flex flex-wrap items-end gap-3">
              <div className="min-w-36 flex-1">
                <label htmlFor="message" className="mb-1 block text-sm font-medium">Message</label>
                <textarea
                  id="message"
                  rows={2}
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  readOnly={send.isPending}
                  className="block w-full resize-y rounded-md border border-line px-3 py-2"
                />
              </div>
              <button type="submit" className="action" disabled={send.isPending || !draft.trim()}>
                {send.isPending ? 'Sending…' : 'Send'}
              </button>
            </div>
            {send.isPending && <p role="status" className="mt-2 text-sm text-muted">Waiting for the reply…</p>}
          </form>
        </div>
      )}
    </section>
  )
}

function ChatMessage({ message }: { message: Message }) {
  const isUser = message.role === 'user'
  const review = message.review

  return (
    <li className={`max-w-[92%] sm:max-w-[80%] ${isUser ? 'self-end' : 'self-start'}`}>
      <div className={`rounded-lg px-4 py-3 ${isUser ? 'bg-tint' : 'bg-paper'}`}>
        <div className="mb-1 text-xs font-semibold text-muted">{isUser ? 'You' : 'Tuttly'}</div>
        <p lang="de" className="whitespace-pre-wrap wrap-anywhere">{message.text}</p>
      </div>
      {review?.status === 'failed' && <p className="mt-2 text-sm text-muted">Review was unavailable.</p>}
      {review && review.corrections.length > 0 && (
        <ul aria-label="Corrections" className="mt-2 space-y-3 border-l-2 border-brand pl-3 text-sm">
          {review.corrections.map((correction, index) => (
            <li key={index}>
              <p lang="de" className="wrap-anywhere">
                <del className="text-muted">{correction.original}</del>{' → '}
                <strong>{correction.corrected}</strong>
              </p>
              <p className="mt-0.5 text-muted">{correction.explanation}</p>
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}
