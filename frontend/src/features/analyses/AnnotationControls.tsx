// frontend/src/features/analyses/AnnotationControls.tsx

import { useId } from 'react'
import {
    hasAnnotationText,
    NOTES_MAX_LENGTH,
    PHASE_BADGE,
    PHASE_LABEL,
    PHASE_OPTIONS,
    QUICK_TAGS,
    type AnalysisAnnotations,
} from '@/features/analyses/annotations'
import type { AnalysisPhase } from '@/types/models'

export function AnnotationFields({
    value,
    onChange,
    rowClassName = '',
    labelClassName = '',
}: {
    value: AnalysisAnnotations
    onChange: (value: AnalysisAnnotations) => void
    rowClassName?: string
    labelClassName?: string
}) {
    const phaseLabelId = useId()
    const notesId = useId()

    const tagOptions = [
        ...QUICK_TAGS,
        ...value.tags.filter((tag) => !QUICK_TAGS.includes(tag)),
    ]

    const toggleTag = (tag: string) =>
        onChange({
            ...value,
            tags: value.tags.includes(tag)
                ? value.tags.filter((t) => t !== tag)
                : [...value.tags, tag],
        })

    const rowClass = `flex flex-col gap-1 text-base sm:text-lg ${rowClassName}`
    const labelClass = `font-medium text-gray-700 ${labelClassName}`

    return (
        <>
            <div className={rowClass}>
                <span id={phaseLabelId} className={labelClass}>
                    {PHASE_LABEL}
                </span>
                <div
                    role="group"
                    aria-labelledby={phaseLabelId}
                    className="inline-flex w-fit overflow-hidden rounded border border-gray-300"
                >
                    {PHASE_OPTIONS.map((option, index) => {
                        const selected = value.phase === option.value
                        return (
                            <button
                                key={option.label}
                                type="button"
                                aria-pressed={selected}
                                onClick={() => onChange({ ...value, phase: option.value })}
                                className={`px-4 py-2 text-base ${index > 0 ? 'border-l border-gray-300' : ''
                                    } ${selected
                                        ? 'bg-blue-50 font-medium text-blue-800'
                                        : 'bg-white text-gray-700 hover:bg-gray-50'
                                    }`}
                            >
                                {option.label}
                            </button>
                        )
                    })}
                </div>
            </div>

            <div className={rowClass}>
                <label htmlFor={notesId} className={labelClass}>
                    Notes
                </label>
                <div className="w-full space-y-2">
                    <div className="flex flex-wrap gap-2">
                        {tagOptions.map((tag) => {
                            const selected = value.tags.includes(tag)
                            return (
                                <button
                                    key={tag}
                                    type="button"
                                    aria-pressed={selected}
                                    onClick={() => toggleTag(tag)}
                                    className={`rounded-full border px-3 py-1 text-sm ${selected
                                        ? 'border-blue-400 bg-blue-50 font-medium text-blue-800'
                                        : 'border-gray-300 bg-white text-gray-700 hover:bg-gray-50'
                                        }`}
                                >
                                    {tag}
                                </button>
                            )
                        })}
                    </div>
                    <textarea
                        id={notesId}
                        value={value.notes}
                        onChange={(e) => onChange({ ...value, notes: e.target.value })}
                        maxLength={NOTES_MAX_LENGTH}
                        rows={2}
                        placeholder="Anything else worth recording"
                        className="w-full rounded border border-gray-300 px-3 py-2 text-base"
                    />
                </div>
            </div>
        </>
    )
}

export function PhaseBadge({ phase }: { phase: AnalysisPhase | null }) {
    if (phase === null) return null
    return (
        <span
            className={`rounded px-2 py-0.5 text-xs font-medium ring-1 sm:text-sm ${phase === 'pre'
                ? 'bg-amber-50 text-amber-800 ring-amber-200'
                : 'bg-teal-50 text-teal-800 ring-teal-200'
                }`}
        >
            {PHASE_BADGE[phase]}
        </span>
    )
}

export function AnnotationSummary({
    annotations,
}: {
    annotations: AnalysisAnnotations
}) {
    if (!hasAnnotationText(annotations)) return null
    return (
        <div className="min-w-0 space-y-1">
            {annotations.tags.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                    {annotations.tags.map((tag) => (
                        <span
                            key={tag}
                            className="rounded-full border border-gray-200 bg-gray-50 px-2.5 py-0.5 text-xs text-gray-700 sm:text-sm"
                        >
                            {tag}
                        </span>
                    ))}
                </div>
            )}
            {annotations.notes.trim() !== '' && (
                <p className="whitespace-pre-wrap break-words text-sm text-gray-600">
                    {annotations.notes}
                </p>
            )}
        </div>
    )
}