import { createBrowserRouter } from 'react-router-dom'
import { RootLayout } from '@/app/RootLayout'
import { LoginPage } from '@/features/auth/LoginPage'
import { RequireAuth } from '@/features/auth/RequireAuth'
import { PatientListPage } from '@/features/patients/PatientListPage'
import { NewPatientPage } from '@/features/patients/NewPatientPage'
import { EditPatientPage } from '@/features/patients/EditPatientPage'
import { PatientDetailPage } from '@/features/patients/PatientDetailPage'
import { VisitPage } from '@/features/visits/VisitPage'

export const router = createBrowserRouter([
  {
    element: <RootLayout />,
    children: [
      { path: '/login', element: <LoginPage /> },
      {
        path: '/',
        element: (
          <RequireAuth>
            <PatientListPage />
          </RequireAuth>
        ),
      },
      {
        path: '/patients/new',
        element: (
          <RequireAuth>
            <NewPatientPage />
          </RequireAuth>
        ),
      },
      {
        path: '/patients/:patientId',
        element: (
          <RequireAuth>
            <PatientDetailPage />
          </RequireAuth>
        ),
      },
      {
        path: '/patients/:patientId/edit',
        element: (
          <RequireAuth>
            <EditPatientPage />
          </RequireAuth>
        ),
      },
      {
        path: '/patients/:patientId/visits/:visitId',
        element: (
          <RequireAuth>
            <VisitPage />
          </RequireAuth>
        ),
      },
    ],
  },
])
