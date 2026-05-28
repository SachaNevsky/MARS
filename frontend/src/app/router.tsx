import { createBrowserRouter } from 'react-router-dom'
import { RootLayout } from '@/app/RootLayout'
import { LoginPage } from '@/features/auth/LoginPage'
import { PatientListPage } from '@/features/patients/PatientListPage'
import { PatientDetailPage } from '@/features/patients/PatientDetailPage'
import { VisitPage } from '@/features/visits/VisitPage'

export const router = createBrowserRouter([
  {
    element: <RootLayout />,
    children: [
      { path: '/login', element: <LoginPage /> },
      { path: '/', element: <PatientListPage /> },
      { path: '/patients/:patientId', element: <PatientDetailPage /> },
      { path: '/visits/:visitId', element: <VisitPage /> },
    ],
  },
])
