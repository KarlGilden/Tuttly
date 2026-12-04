import type { QueryClient } from '@tanstack/react-query'
import type { SessionDetail, Turn, Component } from './types'
import { queryKeys } from './queryKeys'

export function updateTurn(
  queryClient: QueryClient, sessionId: string, turn: Turn, component?: Component,
) {
  queryClient.setQueryData<SessionDetail>(queryKeys.session(sessionId), (previous) => {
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
