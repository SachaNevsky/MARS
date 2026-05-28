import { NavLink } from 'react-router-dom'

const linkStyle = ({ isActive }: { isActive: boolean }) => ({
  marginRight: '1rem',
  fontWeight: isActive ? 'bold' : 'normal',
})

export function NavBar() {
  return (
    <nav style={{ padding: '1rem', borderBottom: '1px solid #ccc' }}>
      <NavLink to="/" style={linkStyle}>
        Patients
      </NavLink>
      <NavLink to="/login" style={linkStyle}>
        Login
      </NavLink>
    </nav>
  )
}
