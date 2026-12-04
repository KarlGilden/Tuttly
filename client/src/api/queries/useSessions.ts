import { useQuery } from '@tanstack/react-query'
import { queryKeys } from '../queryKeys'
import type { Session } from '../types'
import { useFetch } from '../useFetch'

export function useSessions() {
  const fetch = useFetch()
  return useQuery({
    queryKey: queryKeys.sessions,
    queryFn: ({ signal }) => fetch<Session[]>({ path: '/sessions', signal }),
  })
}
