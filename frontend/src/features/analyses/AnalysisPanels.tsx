// frontend/src/features/analyses/AnalysisPanels.tsx

import { useState } from 'react'
import {
    useAnalysisVideo,
    useUpdateAnalysisAnnotations,
} from '@/features/analyses/api'
import {
    annotationsOf,
    type AnalysisAnnotations,
} from '@/features/analyses/annotations'
import { AnnotationFields } from '@/features/analyses/AnnotationControls'
import { ApiError } from '@/shared/api/client'
import { Button } from '@/shared/components/ui/Button'
import {
    IconCancel,
    IconHideVideo,
    IconSave,
    IconShowVideo,
} from '@/shared/components/ui/icons'
import type { Analysis } from '@/types/models'

export function AnnotationEditor({
    patientId,
    visitId,
    analysis,
    onDone,
}: {
    patientId: string
    visitId: string
    analysis: Analysis
    onDone: () => void
}) {
    const [draft, setDraft] = useState<AnalysisAnnotations>(() =>
        annotationsOf(analysis),
    )
    const update = useUpdateAnalysisAnnotations(patientId, visitId)

    const error =
        update.error instanceof ApiError
            ? update.error.message
            : update.isError
                ? 'Could not save. Try again.'
                : null

    return (
        <div className="mb-3 space-y-4 rounded-lg border border-gray-200 bg-gray-50 p-4">
            <AnnotationFields value={draft} onChange={setDraft} />
            {error && <p className="text-base text-red-600">{error}</p>}
            <div className="flex justify-end gap-2">
                <Button
                    variant="secondary"
                    icon={<IconCancel />}
                    onClick={onDone}
                    disabled={update.isPending}
                >
                    Cancel
                </Button>
                <Button
                    variant="primary"
                    icon={<IconSave />}
                    onClick={() =>
                        update.mutate(
                            { analysisId: analysis.id, annotations: draft },
                            { onSuccess: onDone },
                        )
                    }
                    disabled={update.isPending}
                >
                    {update.isPending ? 'Saving...' : 'Save'}
                </Button>
            </div>
        </div>
    )
}

export function AnalysisVideo({
    patientId,
    visitId,
    analysisId,
}: {
    patientId: string
    visitId: string
    analysisId: string
}) {
    const [visible, setVisible] = useState(false)

    return (
        <div className="mt-3 space-y-2">
            <Button
                variant="secondary"
                icon={visible ? <IconHideVideo /> : <IconShowVideo />}
                onClick={() => setVisible((v) => !v)}
            >
                {visible ? 'Hide video' : 'View video'}
            </Button>
            {visible && (
                <AnalysisVideoPlayer
                    patientId={patientId}
                    visitId={visitId}
                    analysisId={analysisId}
                />
            )}
        </div>
    )
}

export function AnalysisVideoPlayer({
    patientId,
    visitId,
    analysisId,
}: {
    patientId: string
    visitId: string
    analysisId: string
}) {
    const { data: url, isLoading, isError } = useAnalysisVideo(
        patientId,
        visitId,
        analysisId,
        true,
    )

    if (isLoading) {
        return <p className="text-base text-gray-500">Loading video...</p>
    }
    if (isError || !url) {
        return <p className="text-base text-red-600">Could not load the video.</p>
    }
    return (
        <video
            src={url}
            controls
            playsInline
            preload="metadata"
            className="block max-h-[45vh] w-full rounded-lg bg-black object-contain sm:max-h-[55vh]"
        />
    )
}