import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiRequest, apiRequestBlob } from '@/shared/api/client'
import type { Analysis } from '@/types/models'

const analysisKeys = {
	forVisit: (patientId: string, visitId: string) =>
		['patients', patientId, 'visits', visitId, 'analyses'] as const,
	detail: (patientId: string, visitId: string, analysisId: string) =>
		[
			'patients',
			patientId,
			'visits',
			visitId,
			'analyses',
			analysisId,
		] as const,
}

const TERMINAL: ReadonlySet<string> = new Set(['complete', 'failed'])

function base(patientId: string, visitId: string): string {
	return `/patients/${patientId}/visits/${visitId}/analyses`
}

// List a visit's analyses (newest first). Result is not loaded here.
export function useVisitAnalyses(patientId: string, visitId: string) {
	return useQuery({
		queryKey: analysisKeys.forVisit(patientId, visitId),
		queryFn: () => apiRequest<Analysis[]>(base(patientId, visitId)),
	})
}

// One analysis, with its result. Polls every 3s until terminal, then stops.
export function useAnalysis(
	patientId: string,
	visitId: string,
	analysisId: string | null,
) {
	return useQuery({
		queryKey: analysisKeys.detail(patientId, visitId, analysisId ?? ''),
		queryFn: () =>
			apiRequest<Analysis>(`${base(patientId, visitId)}/${analysisId}`),
		enabled: analysisId !== null,
		refetchInterval: (query) => {
			const status = query.state.data?.status
			if (status && TERMINAL.has(status)) return false
			return 3000
		},
	})
}

export interface CreateAnalysisInput {
	video: File
	action: string
	hand: string
	keepVideo: boolean
	durationMs?: number
}

export function useCreateAnalysis(patientId: string, visitId: string) {
	const queryClient = useQueryClient()
	return useMutation({
		mutationFn: (data: CreateAnalysisInput) => {
			const formData = new FormData()
			formData.append('video', data.video)
			formData.append('action', data.action)
			formData.append('hand', data.hand)
			formData.append('keep_video', data.keepVideo ? 'true' : 'false')
			if (data.durationMs !== undefined) {
				formData.append('duration_ms', String(data.durationMs))
			}
			return apiRequest<Analysis>(base(patientId, visitId), {
				method: 'POST',
				formData,
			})
		},
		onSuccess: () => {
			queryClient.invalidateQueries({
				queryKey: analysisKeys.forVisit(patientId, visitId),
			})
		},
	})
}

export function useCreateAnalysisForVisit(patientId: string) {
	const queryClient = useQueryClient()
	return useMutation({
		mutationFn: ({
			visitId,
			data,
		}: {
			visitId: string
			data: CreateAnalysisInput
		}) => {
			const formData = new FormData()
			formData.append('video', data.video)
			formData.append('action', data.action)
			formData.append('hand', data.hand)
			formData.append('keep_video', data.keepVideo ? 'true' : 'false')
			if (data.durationMs !== undefined) {
				formData.append('duration_ms', String(data.durationMs))
			}
			return apiRequest<Analysis>(base(patientId, visitId), {
				method: 'POST',
				formData,
			})
		},
		onSuccess: (_res, { visitId }) => {
			queryClient.invalidateQueries({
				queryKey: analysisKeys.forVisit(patientId, visitId),
			})
		},
	})
}

// Fetch a kept video on demand (not on page load) and cache the blob URL.
export function useAnalysisVideo(
	patientId: string,
	visitId: string,
	analysisId: string,
	enabled: boolean,
) {
	return useQuery({
		queryKey: [...analysisKeys.detail(patientId, visitId, analysisId), 'video'],
		queryFn: () =>
			apiRequestBlob(`${base(patientId, visitId)}/${analysisId}/video`),
		enabled,
		staleTime: Infinity,
		gcTime: Infinity,
	})
}

export function useDeleteAnalysis(patientId: string, visitId: string) {
	const queryClient = useQueryClient()
	return useMutation({
		mutationFn: (analysisId: string) =>
			apiRequest<void>(`${base(patientId, visitId)}/${analysisId}`, {
				method: 'DELETE',
			}),
		onSuccess: () => {
			queryClient.invalidateQueries({
				queryKey: analysisKeys.forVisit(patientId, visitId),
			})
		},
	})
}

export function usePatientAnalyses(patientId: string) {
	return useQuery({
		queryKey: ['patients', patientId, 'analyses'] as const,
		queryFn: () => apiRequest<Analysis[]>(`/patients/${patientId}/analyses`),
	})
}