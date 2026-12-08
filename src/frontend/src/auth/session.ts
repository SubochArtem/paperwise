import type { QueryClient } from '@tanstack/react-query'
import { useQuery } from '@tanstack/react-query'
import { getMe } from '@/api/generated/identity/identity'
import type { CurrentUser } from '@/api/generated/model'
import { ApiError } from '@/api/client'

export const currentUserKey = ['auth', 'me'] as const

// null = not logged in; any other failure (API down) propagates.
async function fetchCurrentUser(): Promise<CurrentUser | null> {
  try {
    const response = await getMe()
    return response.status === 200 ? response.data : null
  } catch (error) {
    if (isUnauthorized(error)) return null
    throw error
  }
}

export const currentUserQuery = {
  queryKey: currentUserKey,
  queryFn: fetchCurrentUser,
  staleTime: Infinity,
  retry: false,
} as const

export function loadCurrentUser(queryClient: QueryClient): Promise<CurrentUser | null> {
  return queryClient.query({ ...currentUserQuery, staleTime: 'static' })
}

export function useCurrentUser(): CurrentUser | null {
  return useQuery(currentUserQuery).data ?? null
}

export function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401
}

// Called when the session ends: drop every cached response so nothing leaks to the next user.
export function clearSession(queryClient: QueryClient): void {
  queryClient.clear()
  queryClient.setQueryData(currentUserKey, null)
}

// A 401 while logged in means the session expired: forget it and let the root route redirect.
export function endExpiredSession(
  queryClient: QueryClient,
  router: { invalidate: () => Promise<void> },
) {
  if (!queryClient.getQueryData(currentUserKey)) return
  clearSession(queryClient)
  void router.invalidate()
}

// Only same-origin paths, so a crafted ?redirect= cannot send the user to another site.
export function safeRedirect(target: string | undefined): string {
  return target?.startsWith('/') && !target.startsWith('//') ? target : '/'
}
