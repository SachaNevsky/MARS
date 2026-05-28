import { Outlet } from 'react-router-dom'
import { NavBar } from '@/shared/components/NavBar'

export function RootLayout() {
  return (
    <>
      <NavBar />
      <main style={{ padding: '1rem' }}>
        <Outlet />
      </main>
    </>
  )
}
