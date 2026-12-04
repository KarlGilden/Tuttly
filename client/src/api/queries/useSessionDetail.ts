import { useQuery } from '@tanstack/react-query'
import { queryKeys } from '../queryKeys'
import type { SessionDetail } from '../types'
import { useFetch } from '../useFetch'

export function useSessionDetail(sessionId: string) {
  const fetch = useFetch()
  return useQuery({
    queryKey: queryKeys.session(sessionId),
    queryFn: ({ signal }) => fetch<SessionDetail>({ path: `/sessions/${encodeURIComponent(sessionId)}`, signal }),
  })
}
