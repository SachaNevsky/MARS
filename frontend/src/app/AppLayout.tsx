// frontend/src/app/AppLayout.tsx

import { useState } from 'react'
import type { ReactNode } from 'react'
import {
  Link,
  matchPath,
  NavLink,
  Outlet,
  useLocation,
  useNavigate,
} from 'react-router-dom'
import { useAppConfig, useCurrentUser, useLogout } from '@/features/auth/api'
import {
  IconPatient,
  IconSettings,
  IconSignOut,
} from '@/shared/components/ui/icons'

const WIDE_CONTENT_PATHS = [
  '/patients/:patientId',
  '/patients/:patientId/assessment/new',
  '/patients/:patientId/visits/:visitId',
  '/patients/:patientId/export',
]

function isWideContentPath(pathname: string): boolean {
  return WIDE_CONTENT_PATHS.some((pattern) => {
    const match = matchPath(pattern, pathname)
    return match !== null && match.params.patientId !== 'new'
  })
}

function SidebarLink({
  to,
  label,
  icon,
  onNavigate,
}: {
  to: string
  label: string
  icon: ReactNode
  onNavigate: () => void
}) {
  return (
    <NavLink
      to={to}
      end
      onClick={onNavigate}
      className={({ isActive }) =>
        `flex items-center gap-3 whitespace-nowrap rounded-md px-3 py-3 text-base font-medium sm:text-lg lg:gap-2 lg:px-2.5 lg:py-2 lg:text-base 2xl:gap-3 2xl:px-3 2xl:py-3 2xl:text-lg ${isActive
          ? 'bg-blue-100 text-blue-800'
          : 'text-gray-700 hover:bg-gray-100'
        }`
      }
    >
      <span className="shrink-0">{icon}</span>
      {label}
    </NavLink>
  )
}

export function AppLayout() {
  const { data: user } = useCurrentUser()
  const logout = useLogout()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const close = () => setOpen(false)

  const handleLogout = () => {
    logout.mutate(undefined, {
      onSuccess: () => navigate('/login', { replace: true }),
    })
  }

  const { data: config } = useAppConfig()
  const authEnabled = config?.auth_enabled !== false

  const { pathname } = useLocation()
  const wideContent = isWideContentPath(pathname)

  return (
    <div className="flex h-screen bg-stone-100">
      {open && (
        <div
          className="fixed inset-0 z-30 bg-black/40 lg:hidden"
          onClick={close}
          aria-hidden
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-gray-200 bg-white transition-transform lg:static lg:w-auto lg:max-w-44 lg:shrink-0 lg:translate-x-0 2xl:w-64 2xl:max-w-none ${open ? 'translate-x-0' : '-translate-x-full'
          }`}
      >
        <div className="flex items-center justify-between px-4 py-4 lg:px-3 lg:py-3 2xl:px-4 2xl:py-4">
          <Link to="/" onClick={close} className="flex items-center gap-2">
            <div className="h-8 w-8 rounded-md bg-blue-600" aria-hidden />
            <span className="text-lg font-bold text-gray-900 sm:text-xl lg:text-lg 2xl:text-xl">
              MARS
            </span>
          </Link>
          <button
            onClick={close}
            aria-label="Close menu"
            className="rounded-md p-2 text-gray-500 hover:bg-gray-100 lg:hidden"
          >
            ✕
          </button>
        </div>
        <nav className="flex-1 space-y-1 px-3 py-2 lg:px-2 2xl:px-3">
          <SidebarLink
            to="/"
            label="Patients"
            icon={<IconPatient />}
            onNavigate={close}
          />
          <SidebarLink
            to="/settings"
            label="Settings"
            icon={<IconSettings />}
            onNavigate={close}
          />
        </nav>
        <div className="border-t border-gray-200 p-3 lg:p-2 2xl:p-3">
          {authEnabled ? (
            <>
              <div className="mb-2 flex items-center gap-3 lg:gap-2 2xl:gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gray-200 text-gray-600 lg:h-8 lg:w-8 2xl:h-9 2xl:w-9">
                  <IconPatient />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-base font-medium text-gray-900 lg:whitespace-normal lg:break-words lg:text-sm 2xl:truncate 2xl:text-base">
                    {user ? user.name : '...'}
                  </p>
                </div>
              </div>
              <button
                onClick={handleLogout}
                disabled={logout.isPending}
                className="inline-flex w-full items-center justify-center gap-2 whitespace-nowrap rounded-md border border-gray-300 bg-white px-3 py-2 text-base font-medium text-gray-700 transition-colors hover:border-gray-400 hover:bg-gray-100 disabled:cursor-not-allowed disabled:opacity-50 lg:py-1.5 lg:text-sm 2xl:py-2 2xl:text-base"
              >
                <span className="shrink-0">
                  <IconSignOut />
                </span>
                {logout.isPending ? 'Signing out...' : 'Sign out'}
              </button>
            </>
          ) : (
            <p className="rounded-md bg-amber-50 px-3 py-2 text-base font-medium text-amber-800 lg:px-2 lg:text-sm 2xl:px-3 2xl:text-base">
              Authentication disabled
            </p>
          )}
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-gray-200 bg-white px-4 py-3 lg:hidden">
          <button
            onClick={() => setOpen(true)}
            aria-label="Open menu"
            className="rounded-md p-2 text-gray-700 hover:bg-gray-100"
          >
            <span className="block h-0.5 w-6 bg-current" />
            <span className="mt-1.5 block h-0.5 w-6 bg-current" />
            <span className="mt-1.5 block h-0.5 w-6 bg-current" />
          </button>
          <span className="text-lg font-bold text-gray-900">MARS</span>
        </header>

        <main
          className={`flex-1 overflow-auto bg-stone-100 p-4 sm:p-6 lg:px-6 ${wideContent ? 'min-[1952px]:pr-64' : '2xl:pr-64'
            }`}
        >
          <div
            className={`mx-auto w-full ${wideContent ? 'max-w-[88rem]' : 'max-w-5xl'}`}
          >
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}