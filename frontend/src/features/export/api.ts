// frontend/src/features/export/api.ts

import { useMutation } from '@tanstack/react-query'
import { apiRequestBlob } from '@/shared/api/client'
import type { Side } from '@/types/models'

export type ExportAudience = 'session' | 'handover' | 'progress'
export type TrendValue = 'pre' | 'best'

export type ExportScope =
	| { kind: 'visit'; visit_id: string }
	| { kind: 'range'; date_from: string; date_to: string }

export interface ExportActionRequest {
	action: string
	metrics: string[]
	comment: string
}

export interface ExportRequest {
	audience: ExportAudience
	scope: ExportScope
	actions: ExportActionRequest[]
	affected_side: Side
	include_unaffected: boolean
	trend_value: TrendValue
	show_post: boolean
	show_change: boolean
	include_trial_notes: boolean
	include_overview: boolean
	include_charts: boolean
	include_method: boolean
	include_best: boolean
	include_percent_unaffected: boolean
	summary_text: string
	recommendation: string
	timezone: string
}

export function useExportPdf(patientId: string) {
	return useMutation({
		mutationFn: (request: ExportRequest) =>
			apiRequestBlob(`/patients/${patientId}/exports/pdf`, {
				method: 'POST',
				body: request,
			}),
	})
}
