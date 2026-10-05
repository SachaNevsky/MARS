// frontend/src/features/export/api.ts

import { useMutation } from '@tanstack/react-query'
import { apiRequestBlob } from '@/shared/api/client'

export interface ExportPdfInput {
    visitId: string | null
}

export function useExportPdf(patientId: string) {
    return useMutation({
        mutationFn: ({ visitId }: ExportPdfInput) =>
            apiRequestBlob(`/patients/${patientId}/exports/pdf`, {
                method: 'POST',
                body: {
                    visit_id: visitId,
                    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
                },
            }),
    })
}