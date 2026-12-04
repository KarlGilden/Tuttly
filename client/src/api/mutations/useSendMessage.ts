import { useMutation, useQueryClient } from '@tanstack/react-query'
import { queryKeys } from '../queryKeys'
import { useFetch } from '../useFetch'
import { ApiError } from '../ApiError'
import type { Submission, Turn } from '../types'
import { updateTurn } from '../updateTurn'

export function useSendMessage(sessionId: string) {
  const fetch = useFetch()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ text }: Submission) => fetch<Turn>({
      path: '/chat',
      method: 'POST',
      body: { session_id: sessionId, text },
      signal: AbortSignal.timeout(75_000),
    }),
    onSuccess: async (turn) => {
      await queryClient.cancelQueries({ queryKey: queryKeys.session(sessionId), exact: true })
      updateTurn(queryClient, sessionId, turn)
      void queryClient.invalidateQueries({ queryKey: queryKeys.sessions })
    },
    onError: (error) => {
      if (!(error instanceof ApiError && error.submissionRejected)) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.sessions, exact: true })
      }
    },
  })
}
