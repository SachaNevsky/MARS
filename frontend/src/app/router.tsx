// frontend/src/app/router.tsx

import { createBrowserRouter } from 'react-router-dom'
import { AppLayout } from '@/app/AppLayout'
import { LoginPage } from '@/features/auth/LoginPage'
import { RequireAuth } from '@/features/auth/RequireAuth'
import { PatientListPage } from '@/features/patients/PatientListPage'
import { NewPatientPage } from '@/features/patients/NewPatientPage'
import { EditPatientPage } from '@/features/patients/EditPatientPage'
import { PatientDetailPage } from '@/features/patients/PatientDetailPage'
import { SettingsPage } from '@/features/settings/SettingsPage'
import { VisitPage } from '@/features/visits/VisitPage'
import { RecordPage } from '@/features/visits/RecordPage'
import { ExportPage } from '@/features/export/ExportPage'

export const router = createBrowserRouter([
  { path: '/login', element: <LoginPage /> },
  {
    element: (
      <RequireAuth>
        <AppLayout />
      </RequireAuth>
    ),
    children: [
      { path: '/', element: <PatientListPage /> },
      { path: '/patients/new', element: <NewPatientPage /> },
      { path: '/patients/:patientId', element: <PatientDetailPage /> },
      { path: '/patients/:patientId/edit', element: <EditPatientPage /> },
      { path: '/patients/:patientId/assessment/new', element: <VisitPage /> },
      { path: '/patients/:patientId/visits/:visitId', element: <VisitPage /> },
      { path: '/settings', element: <SettingsPage /> },
      { path: '/patients/:patientId/assessment/record', element: <RecordPage /> },
      { path: '/patients/:patientId/export', element: <ExportPage /> },
    ],
  },
])
