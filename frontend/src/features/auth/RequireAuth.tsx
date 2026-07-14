import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { isUnauthorized, useCurrentUser } from '@/features/auth/api'

export function RequireAuth({ children }: { children: ReactNode }) {
  const { data: user, isLoading, isError, error } = useCurrentUser()
  const location = useLocation()

  if (isLoading) {
    return <p>Loading...</p>
  }

  if (isError && isUnauthorized(error)) {
    return (
      <Navigate
        to="/login"
        state={{ from: location.pathname + location.search }}
        replace
      />
    )
  }

  if (!user) {
    // Some other failure (network, server error) - show a generic message
    // rather than silently redirecting.
    return <p>Could not verify session. Please try again.</p>
  }

  return <>{children}</>
}
