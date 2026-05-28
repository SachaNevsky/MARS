import { useQuery } from '@tanstack/react-query'
import { apiRequest } from '@/shared/api/client'
import type { Patient } from '@/types/models'

const patientKeys = {
  all: ['patients'] as const,
  detail: (id: number) => ['patients', id] as const,
}

export function usePatients() {
  return useQuery({
    queryKey: patientKeys.all,
    queryFn: () => apiRequest<Patient[]>('/patients'),
  })
}

export function usePatient(id: number) {
  return useQuery({
    queryKey: patientKeys.detail(id),
    queryFn: () => apiRequest<Patient>(`/patients/${id}`),
  })
}
