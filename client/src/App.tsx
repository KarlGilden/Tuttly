import { SignInButton, UserButton, useAuth } from '@clerk/react'
import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Fragment, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { NavLink, Navigate, Route, Routes, useNavigate, useParams } from 'react-router'
import { ApiError, apiRequest } from './api'
import type { Component, Correction, Message, Session, SessionDetail, Turn } from './api'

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

type Submission = { id: string; text: string }
type SaveNotice = Submission & {
  savedMessage?: Message
  status: 'checking' | 'refreshed' | 'unavailable'
}

function updateTurn(
  queryClient: QueryClient, sessionId: string, turn: Turn, component?: Component,
) {
  queryClient.setQueryData<SessionDetail>(sessionKey(sessionId), (previous) => {
    if (!previous) return previous
    const turns = [...previous.turns]
    const index = turns.findIndex((saved) => saved.user_message.id === turn.user_message.id)
    if (index === -1) turns.push(turn)
    else if (component === 'reply') turns[index] = { ...turns[index], reply: turn.reply }
    else if (component === 'review') {
      turns[index] = { ...turns[index], review: turn.review, corrections: turn.corrections }
    } else {
      turns[index] = { ...turn, ...turns[index] }
    }
    return { ...previous, turns }
  })
}

function Chat({ sessionId }: { sessionId: string }) {
  const { getToken } = useAuth()
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState('')
  const [sendError, setSendError] = useState('')
  const [notices, setNotices] = useState<SaveNotice[]>([])
  const transcript = useRef<HTMLOListElement>(null)
  const key = sessionKey(sessionId)
  const session = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => apiRequest<SessionDetail>(getToken, `/sessions/${encodeURIComponent(sessionId)}`, { signal }),
  })
  async function reloadHistory() {
    return (await session.refetch({ throwOnError: true })).data
  }

  async function reconcileSubmission(notice: SaveNotice) {
    setNotices((current) => current.map((item) => item.id === notice.id ? { ...item, status: 'checking' } : item))
    try {
      const history = await reloadHistory()
      const saved = notice.savedMessage
      const turn = saved && history?.turns.find((item) => item.user_message.id === saved.id)
      if (turn && turn.reply && turn.review) {
        setNotices((current) => current.filter((item) => item.id !== notice.id))
        return
      }
      setNotices((current) => current.map((item) => item.id === notice.id ? { ...item, status: 'refreshed' } : item))
    } catch {
      setNotices((current) => current.map((item) => item.id === notice.id ? { ...item, status: 'unavailable' } : item))
    }
  }

  const send = useMutation({
    mutationFn: ({ text }: Submission) => apiRequest<Turn>(getToken, '/chat', {
      method: 'POST',
      body: { session_id: sessionId, text },
      signal: AbortSignal.timeout(75_000),
    }),
    onSuccess: async (turn) => {
      await queryClient.cancelQueries({ queryKey: key, exact: true })
      updateTurn(queryClient, sessionId, turn)
      void queryClient.invalidateQueries({ queryKey: sessionsKey })
    },
    onError: (error, submission) => {
      if (error instanceof ApiError && [401, 403, 404, 422].includes(error.status)) {
        setDraft(submission.text)
        setSendError(error.message)
        return
      }
      const notice: SaveNotice = {
        ...submission, savedMessage: error instanceof ApiError ? error.savedMessage : undefined,
        status: 'checking',
      }
      setNotices((current) => [...current, notice])
      void reconcileSubmission(notice)
      void queryClient.invalidateQueries({ queryKey: sessionsKey, exact: true })
    },
  })
  const turns = session.data?.turns ?? []
  const pending = send.isPending ? send.variables : undefined
  const messageCount = turns.reduce((count, turn) => count + (turn.reply?.status === 'succeeded' ? 2 : 1), 0)

  useEffect(() => {
    if (transcript.current) transcript.current.scrollTop = transcript.current.scrollHeight
  }, [messageCount, pending])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!draft.trim() || send.isPending) return
    setSendError('')
    setDraft('')
    send.mutate({ id: crypto.randomUUID(), text: draft })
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
            {turns.length === 0 && !pending && <li className="text-muted">Say hello in German to begin.</li>}
            {turns.map((turn) => (
              <Fragment key={turn.user_message.id}>
                <ChatMessage key={`${turn.user_message.id}:user`} message={turn.user_message} corrections={turn.corrections} />
                {turn.reply?.status === 'succeeded' && (
                  <ChatMessage key={`${turn.reply.message.id}:assistant`} message={turn.reply.message} />
                )}
              </Fragment>
            ))}
            {pending && (
              <>
                <ChatMessage message={{ role: 'user', text: pending.text }} />
                <li className="self-start rounded-lg bg-paper px-4 py-3">
                  <div role="status">
                    <span className="sr-only">Waiting for the reply and review…</span>
                    <span aria-hidden="true" className="flex h-4 items-center gap-1">
                      <span className="size-1.5 rounded-full bg-muted motion-safe:animate-bounce" />
                      <span className="size-1.5 rounded-full bg-muted motion-safe:animate-bounce [animation-delay:120ms]" />
                      <span className="size-1.5 rounded-full bg-muted motion-safe:animate-bounce [animation-delay:240ms]" />
                    </span>
                  </div>
                </li>
              </>
            )}
          </ol>
          <div className="space-y-3 border-t border-line p-4 empty:hidden">
            {turns.map((turn) => (
              <Fragment key={turn.user_message.id}>
                <RetryControl sessionId={sessionId} turn={turn} component="reply" reloadHistory={reloadHistory} />
                <RetryControl sessionId={sessionId} turn={turn} component="review" reloadHistory={reloadHistory} />
              </Fragment>
            ))}
          </div>
          <form onSubmit={submit} className="border-t border-line p-4">
            {sendError && <p className="mb-3 text-sm text-red-800" role="alert">{sendError}</p>}
            {notices.map((notice) => (
              <div key={notice.id} className="mb-3 rounded-md bg-paper px-3 py-2 text-sm">
                <p role="status">
                  {notice.savedMessage ? 'Message saved. The reply or review could not be confirmed.' : 'Message save is unconfirmed.'}
                  {notice.status === 'refreshed' && !notice.savedMessage && ' Check the refreshed conversation before sending again.'}
                  {notice.status === 'unavailable' && ' History could not be reloaded.'}
                  {notice.status === 'checking' && ' Checking saved history.'}
                </p>
                {!turns.some((turn) => turn.user_message.id === notice.savedMessage?.id) && (
                  <p lang="de" className="mt-1 whitespace-pre-wrap wrap-anywhere">{notice.text}</p>
                )}
                <div className="mt-2 flex gap-3">
                  <button type="button" className="underline" disabled={notice.status === 'checking'} onClick={() => void reconcileSubmission(notice)}>
                    Check history
                  </button>
                  <button type="button" className="underline" onClick={() => setNotices((current) => current.filter((item) => item.id !== notice.id))}>
                    Dismiss
                  </button>
                </div>
              </div>
            ))}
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
          </form>
        </div>
      )}
    </section>
  )
}

function RetryControl({ sessionId, turn, component, reloadHistory }: {
  sessionId: string
  turn: Turn
  component: Component
  reloadHistory: () => Promise<SessionDetail | undefined>
}) {
  const { getToken } = useAuth()
  const queryClient = useQueryClient()
  const [check, setCheck] = useState<'checking' | 'unconfirmed' | null>(null)
  const turnId = turn.user_message.id
  const failed = turn[component]?.status === 'failed'

  async function checkOutcome() {
    setCheck('checking')
    try {
      const history = await reloadHistory()
      const saved = history?.turns.find((item) => item.user_message.id === turnId)
      setCheck(saved?.[component] ? null : 'unconfirmed')
    } catch {
      setCheck('unconfirmed')
    }
  }

  const retry = useMutation({
    mutationFn: () => apiRequest<Turn>(getToken, `/chat/${encodeURIComponent(turnId)}/retry/${component}`, {
      method: 'POST',
      signal: AbortSignal.timeout(75_000),
    }),
    onSuccess: async (updated) => {
      await queryClient.cancelQueries({ queryKey: sessionKey(sessionId), exact: true })
      updateTurn(queryClient, sessionId, updated, component)
    },
    onError: () => { void checkOutcome() },
  })

  if (!failed && !retry.isPending && !check) return null

  const label = component === 'reply' ? 'Reply' : 'Review'
  return (
    <div className="text-sm">
      <p className="text-muted" role="status">
        {retry.isPending ? `Retrying ${component}…`
          : check === 'checking' ? `Checking saved ${component}…`
            : check === 'unconfirmed' ? `${label} save is unconfirmed.` : `${label} unavailable.`}
        {' '}<span lang="de">“{turn.user_message.text}”</span>
      </p>
      {check === 'unconfirmed' ? (
        <button type="button" className="cursor-pointer underline" onClick={() => void checkOutcome()}>
          Check history
        </button>
      ) : (
        <button type="button" className="cursor-pointer underline disabled:cursor-default" disabled={retry.isPending || !!check} onClick={() => retry.mutate()}>
          Retry {component}
        </button>
      )}
    </div>
  )
}

function ChatMessage({ message, corrections }: {
  message: Pick<Message, 'role' | 'text'>
  corrections?: Correction[]
}) {
  const isUser = message.role === 'user'

  return (
    <li className={`max-w-[92%] sm:max-w-[80%] ${isUser ? 'self-end' : 'self-start'}`}>
      <div className={`rounded-lg px-4 py-3 ${isUser ? 'bg-tint' : 'bg-paper'}`}>
        <div className="mb-1 text-xs font-semibold text-muted">{isUser ? 'You' : 'Tuttly'}</div>
        <p lang="de" className="whitespace-pre-wrap wrap-anywhere">{message.text}</p>
      </div>
      {corrections?.length === 0 && <p className="mt-1 text-xs text-muted">Reviewed. No corrections.</p>}
      {corrections && corrections.length > 0 && (
        <ul aria-label="Corrections" className="mt-2 space-y-3 border-l-2 border-brand pl-3 text-sm">
          {corrections.map((correction) => (
            <li key={correction.id}>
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
