// frontend/src/features/patients/api.ts

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiRequest } from '@/shared/api/client'
import type { Patient, Side } from '@/types/models'

const patientKeys = {
  all: ['patients'] as const,
  detail: (id: string) => ['patients', id] as const,
}

export function usePatients() {
  return useQuery({
    queryKey: patientKeys.all,
    queryFn: () => apiRequest<Patient[]>('/patients'),
  })
}

export function usePatient(id: string) {
  return useQuery({
    queryKey: patientKeys.detail(id),
    queryFn: () => apiRequest<Patient>(`/patients/${id}`),
  })
}

export interface PatientCreateInput {
  first_name: string
  last_name: string
  date_of_birth: string
  participant_code: string
  affected_side: Side | null
  dominant_hand: Side | null
}

export function useCreatePatient() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: PatientCreateInput) =>
      apiRequest<Patient>('/patients', { method: 'POST', body: data }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: patientKeys.all })
    },
  })
}

export interface PatientUpdateInput {
  first_name?: string
  last_name?: string
  date_of_birth?: string
  participant_code?: string
  affected_side?: Side | null
  dominant_hand?: Side | null
}

export function useUpdatePatient(id: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: PatientUpdateInput) =>
      apiRequest<Patient>(`/patients/${id}`, { method: 'PATCH', body: data }),
    onSuccess: (updated) => {
      queryClient.setQueryData(patientKeys.detail(id), updated)
      queryClient.invalidateQueries({ queryKey: patientKeys.all })
    },
  })
}

export function useDeletePatient() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) =>
      apiRequest<void>(`/patients/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: patientKeys.all })
    },
  })
}
