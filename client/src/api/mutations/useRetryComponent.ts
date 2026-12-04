import { useMutation, useQueryClient } from '@tanstack/react-query'
import { queryKeys } from '../queryKeys'
import { useFetch } from '../useFetch'
import type { Component, Turn } from '../types'
import { updateTurn } from '../updateTurn'

export function useRetryComponent(sessionId: string, turnId: string, component: Component) {
  const fetch = useFetch()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => fetch<Turn>({
      path: `/chat/${encodeURIComponent(turnId)}/retry/${component}`,
      method: 'POST',
      signal: AbortSignal.timeout(75_000),
    }),
    onSuccess: async (turn) => {
      await queryClient.cancelQueries({ queryKey: queryKeys.session(sessionId), exact: true })
      updateTurn(queryClient, sessionId, turn, component)
    },
  })
}
