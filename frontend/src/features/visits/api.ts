import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiRequest } from '@/shared/api/client'
import type { Visit } from '@/types/models'

const visitKeys = {
  forPatient: (patientId: string) => ['patients', patientId, 'visits'] as const,
  detail: (patientId: string, visitId: string) =>
    ['patients', patientId, 'visits', visitId] as const,
}

export function useVisits(patientId: string) {
  return useQuery({
    queryKey: visitKeys.forPatient(patientId),
    queryFn: () => apiRequest<Visit[]>(`/patients/${patientId}/visits`),
  })
}

export function useVisit(patientId: string, visitId: string) {
  return useQuery({
    queryKey: visitKeys.detail(patientId, visitId),
    queryFn: () =>
      apiRequest<Visit>(`/patients/${patientId}/visits/${visitId}`),
  })
}

export interface VisitCreateInput {
  date: string
  notes: string
}

export function useCreateVisit(patientId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: VisitCreateInput) =>
      apiRequest<Visit>(`/patients/${patientId}/visits`, {
        method: 'POST',
        body: data,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: visitKeys.forPatient(patientId),
      })
    },
  })
}

export interface VisitUpdateInput {
  date?: string
  notes?: string
}

export function useUpdateVisit(patientId: string, visitId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: VisitUpdateInput) =>
      apiRequest<Visit>(`/patients/${patientId}/visits/${visitId}`, {
        method: 'PATCH',
        body: data,
      }),
    onSuccess: (updated) => {
      // Update both the detail cache and the list cache.
      queryClient.setQueryData(visitKeys.detail(patientId, visitId), updated)
      queryClient.invalidateQueries({
        queryKey: visitKeys.forPatient(patientId),
      })
    },
  })
}

export function useDeleteVisit(patientId: string) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (visitId: string) =>
      apiRequest<void>(`/patients/${patientId}/visits/${visitId}`, {
        method: 'DELETE',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: visitKeys.forPatient(patientId),
      })
    },
  })
}
