import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useCurrentUser, useLogout } from '@/features/auth/api'

function SidebarLink({ to, label }: { to: string; label: string }) {
  return (
    <NavLink
      to={to}
      end
      className={({ isActive }) =>
        `block rounded-md px-3 py-2 text-sm font-medium ${
          isActive
            ? 'bg-blue-100 text-blue-800'
            : 'text-gray-700 hover:bg-gray-100'
        }`
      }
    >
      {label}
    </NavLink>
  )
}

export function AppLayout() {
  const { data: user } = useCurrentUser()
  const logout = useLogout()
  const navigate = useNavigate()

  const handleLogout = () => {
    logout.mutate(undefined, {
      onSuccess: () => navigate('/login', { replace: true }),
    })
  }

  return (
    <div className="flex h-screen bg-gray-50">
      {/* Sidebar */}
      <aside className="flex w-60 flex-col border-r border-gray-200 bg-white">
        {/* Logo + notification */}
        <div className="flex items-center justify-between px-4 py-4">
          <Link to="/" className="flex items-center gap-2">
            <div className="h-8 w-8 rounded-md bg-blue-600" aria-hidden />
            <span className="text-lg font-bold text-gray-900">MARS</span>
          </Link>
          <button
            className="rounded-full p-2 text-gray-500 hover:bg-gray-100"
            aria-label="Notifications"
            title="Notifications (coming soon)"
          >
            <span
              className="block h-4 w-4 rounded-full border-2 border-gray-400"
              aria-hidden
            />
          </button>
        </div>

        {/* Nav */}
        <nav className="flex-1 space-y-1 px-3 py-2">
          <SidebarLink to="/" label="Patients" />
          <SidebarLink to="/settings" label="Settings" />
        </nav>

        {/* User */}
        <div className="border-t border-gray-200 p-3">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-full bg-gray-300" aria-hidden />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-gray-900">
                {user ? user.name : '…'}
              </p>
            </div>
          </div>
          <button
            onClick={handleLogout}
            disabled={logout.isPending}
            className="mt-2 w-full rounded-md px-3 py-1.5 text-left text-sm text-gray-600 hover:bg-gray-100"
          >
            {logout.isPending ? 'Signing out…' : 'Sign out'}
          </button>
        </div>
      </aside>

      {/* Main content area — no top bar */}
      <main className="flex-1 overflow-auto p-6">
        <Outlet />
      </main>
    </div>
  )
}
