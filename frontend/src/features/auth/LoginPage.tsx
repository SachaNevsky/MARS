import { useState } from 'react'
import type { SyntheticEvent } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useLogin } from '@/features/auth/api'

interface LocationState {
  from?: string
}

export function LoginPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const navigate = useNavigate()
  const location = useLocation()
  const login = useLogin()

  const intendedDestination =
    (location.state as LocationState | null)?.from ?? '/'

  const handleSubmit = (e: SyntheticEvent) => {
    e.preventDefault()
    login.mutate(
      { email, password },
      {
        onSuccess: () => {
          navigate(intendedDestination, { replace: true })
        },
      },
    )
  }

  return (
    <div style={{ maxWidth: 360 }}>
      <h1>Login</h1>
      <form onSubmit={handleSubmit}>
        <div style={{ marginBottom: '1rem' }}>
          <label htmlFor="email" style={{ display: 'block' }}>
            Email
          </label>
          <input
            id="email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            autoComplete="email"
            style={{ width: '100%' }}
          />
        </div>
        <div style={{ marginBottom: '1rem' }}>
          <label htmlFor="password" style={{ display: 'block' }}>
            Password
          </label>
          <input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            autoComplete="current-password"
            style={{ width: '100%' }}
          />
        </div>
        {login.isError && (
          <p style={{ color: 'crimson' }}>Incorrect email or password.</p>
        )}
        <button type="submit" disabled={login.isPending}>
          {login.isPending ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </div>
  )
}
