// frontend/src/features/analyses/annotations.ts

import type { AnalysisPhase } from '@/types/models'

export interface AnalysisAnnotations {
    phase: AnalysisPhase | null
    tags: string[]
    notes: string
}

export const EMPTY_ANNOTATIONS: AnalysisAnnotations = {
    phase: null,
    tags: [],
    notes: '',
}

export const PHASE_LABEL = 'Intervention'

export const PHASE_OPTIONS: { value: AnalysisPhase | null; label: string }[] = [
    { value: null, label: 'Not set' },
    { value: 'pre', label: 'Pre' },
    { value: 'post', label: 'Post' },
]

export const PHASE_BADGE: Record<AnalysisPhase, string> = {
    pre: 'Pre-intervention',
    post: 'Post-intervention',
}

export const QUICK_TAGS: string[] = ['KTape', 'Stretching', 'Fatigued']

export const NOTES_MAX_LENGTH = 2000

export function annotationsOf(source: AnalysisAnnotations): AnalysisAnnotations {
    return { phase: source.phase, tags: source.tags, notes: source.notes }
}

export function hasAnnotationText(annotations: AnalysisAnnotations): boolean {
    return annotations.tags.length > 0 || annotations.notes.trim() !== ''
}