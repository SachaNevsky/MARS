import { NavLink, useNavigate } from 'react-router-dom'
import { useCurrentUser, useLogout } from '@/features/auth/api'

const linkStyle = ({ isActive }: { isActive: boolean }) => ({
  marginRight: '1rem',
  fontWeight: isActive ? 'bold' : 'normal',
})

export function NavBar() {
  const { data: user } = useCurrentUser()
  const logout = useLogout()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout.mutate(undefined, {
      onSuccess: () => navigate('/login', { replace: true }),
    })
  }

  return (
    <nav
      style={{
        padding: '1rem',
        borderBottom: '1px solid #ccc',
        display: 'flex',
        alignItems: 'center',
        gap: '1rem',
      }}
    >
      <NavLink to="/" style={linkStyle}>
        Patients
      </NavLink>
      <div style={{ marginLeft: 'auto', display: 'flex', gap: '1rem', alignItems: 'center' }}>
        {user ? (
          <>
            <span style={{ color: '#666' }}>{user.email}</span>
            <button onClick={handleLogout} disabled={logout.isPending}>
              {logout.isPending ? 'Signing out...' : 'Sign out'}
            </button>
          </>
        ) : (
          <NavLink to="/login" style={linkStyle}>
            Login
          </NavLink>
        )}
      </div>
    </nav>
  )
}
