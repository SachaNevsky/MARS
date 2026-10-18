// frontend/src/features/auth/api.ts

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiRequest, ApiError } from '@/shared/api/client'
import type { User } from '@/types/models'

const authKeys = {
  me: ['auth', 'me'] as const,
}

// "Am I logged in?" - calls /auth/me. 401 = not logged in.
export function useCurrentUser() {
  return useQuery({
    queryKey: authKeys.me,
    queryFn: () => apiRequest<User>('/auth/me'),
    retry: false, // don't retry on 401; that's our "not logged in" signal
    staleTime: 60_000,
  })
}

export interface LoginInput {
  email: string
  password: string
}

export function useLogin() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ email, password }: LoginInput) => {
      // The OAuth2 password flow uses 'username' for the identifier.
      const form = new URLSearchParams()
      form.set('username', email)
      form.set('password', password)
      return apiRequest<User>('/auth/login', { method: 'POST', form })
    },
    onSuccess: (user) => {
      // Prime the cache with the user we just got from /login
      // so useCurrentUser doesn't have to re-fetch.
      queryClient.setQueryData(authKeys.me, user)
    },
  })
}

export function useLogout() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => apiRequest<void>('/auth/logout', { method: 'POST' }),
    onSuccess: () => {
      // Wipe ALL cached data - patient lists etc. belonged to the
      // previous user and shouldn't carry over.
      queryClient.clear()
    },
  })
}

// Helper to check whether an error from useCurrentUser is a 401
// (the "not logged in" signal) vs. some other failure.
export function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401
}

export interface AppConfig {
  auth_enabled: boolean
}

// Server-side flags the UI needs before login. Never refetched: it cannot
// change without an API restart.
export function useAppConfig() {
  return useQuery({
    queryKey: ['config'] as const,
    queryFn: () => apiRequest<AppConfig>('/config'),
    staleTime: Infinity,
    gcTime: Infinity,
  })
}
