import { useMutation, useQueryClient } from '@tanstack/react-query'
import { queryKeys } from '../queryKeys'
import { useFetch } from '../useFetch'
import type { Session } from '../types'

export function useCreateSession() {
  const fetch = useFetch()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => fetch<Session>({ path: '/sessions', method: 'POST' }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.sessions, exact: true }),
  })
}
