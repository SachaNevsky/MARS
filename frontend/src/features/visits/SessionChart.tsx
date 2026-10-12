// frontend/src/features/visits/SessionChart.tsx

import { useMemo, useState } from 'react'
import {
    CartesianGrid,
    Line,
    LineChart,
    ResponsiveContainer,
    Tooltip,
    XAxis,
    YAxis,
} from 'recharts'
import { PHASE_BADGE } from '@/features/analyses/annotations'
import { orderActions } from '@/features/visits/actions'
import { ActionOptions, MetricOptions } from '@/features/visits/SelectOptions'
import {
    chartSeriesFor,
    formatValue,
    helpLines,
    metricsForAction,
    summaryValue,
} from '@/features/visits/metrics'
import { HelpButton } from '@/shared/components/HelpButton'
import type { Analysis, AnalysisPhase } from '@/types/models'

type Hand = 'left' | 'right'
type HandFilter = 'both' | Hand

const HANDS: Hand[] = ['left', 'right']

const HAND_COLOUR: Record<Hand, string> = {
    left: '#16a34a',
    right: '#7e22ce',
}

const HAND_LABEL: Record<Hand, string> = {
    left: 'Left',
    right: 'Right',
}

const DOT_RADIUS = 5

const SELECT_CLASS = 'w-full rounded border border-gray-300 px-3 py-2 text-base'
const FIELD_CLASS = 'block min-w-0 text-base lg:flex-1'
const FIELD_LABEL_CLASS = 'mb-1 block truncate font-medium text-gray-700'

const TIME_FORMAT = new Intl.DateTimeFormat(undefined, {
    hour: '2-digit',
    minute: '2-digit',
})

interface SessionPoint {
    key: string
    time: string
    hand: Hand
    number: number
    phase: AnalysisPhase | null
    tags: string[]
    notes: string
    left: number | null
    right: number | null
}

function isHand(value: string): value is Hand {
    return value === 'left' || value === 'right'
}

function busiestAction(analyses: Analysis[]): string | null {
    const counts = new Map<string, number>()
    for (const analysis of analyses) {
        counts.set(analysis.action, (counts.get(analysis.action) ?? 0) + 1)
    }
    let best: string | null = null
    let bestCount = 0
    for (const [action, count] of counts) {
        if (count > bestCount) {
            best = action
            bestCount = count
        }
    }
    return best
}

export function SessionChart({ analyses }: { analyses: Analysis[] }) {
    const completed = useMemo(
        () =>
            analyses
                .filter((a) => a.status === 'complete' && a.result && isHand(a.hand))
                .slice()
                .sort((a, b) => a.created_at.localeCompare(b.created_at)),
        [analyses],
    )

    const actions = useMemo(
        () => orderActions([...new Set(completed.map((a) => a.action))]),
        [completed],
    )

    const [selectedAction, setSelectedAction] = useState<string | null>(null)
    const [seriesKey, setSeriesKey] = useState<string | null>(null)
    const [handFilter] = useState<HandFilter>('both')

    const action =
        selectedAction !== null && actions.includes(selectedAction)
            ? selectedAction
            : busiestAction(completed.filter((a) => actions.includes(a.action)))

    const sections = useMemo(
        () => (action === null ? [] : metricsForAction(action)),
        [action],
    )
    const seriesOptions = useMemo(() => chartSeriesFor(sections), [sections])
    const series =
        seriesOptions.find((s) => s.key === seriesKey) ?? seriesOptions[0] ?? null

    const visibleHands = useMemo(
        () => (handFilter === 'both' ? HANDS : [handFilter]),
        [handFilter],
    )

    const points: SessionPoint[] = useMemo(() => {
        if (action === null || series === null) return []
        return completed.flatMap((analysis) => {
            const hand = analysis.hand
            if (analysis.action !== action || !isHand(hand)) return []
            if (!visibleHands.includes(hand)) return []
            const value = summaryValue(analysis.result?.summary_json, series.key)
            return [
                {
                    key: analysis.id,
                    time: TIME_FORMAT.format(new Date(analysis.created_at)),
                    hand,
                    number: analysis.number,
                    phase: analysis.phase,
                    tags: analysis.tags,
                    notes: analysis.notes,
                    left: hand === 'left' ? value : null,
                    right: hand === 'right' ? value : null,
                },
            ]
        })
    }, [completed, action, series, visibleHands])

    const pointByKey = useMemo(
        () => new Map(points.map((p) => [p.key, p])),
        [points],
    )

    const phasesShown = new Set(points.map((p) => p.phase))

    if (action === null || series === null) return null

    const axisLabel = `${series.label}${series.unit ? ` (${series.unit})` : ''}`

    return (
        <section className="space-y-4 rounded-lg border border-gray-200 bg-white p-4">
            <h3 className="text-base font-semibold text-gray-900 sm:text-lg">
                Results within this visit
            </h3>

            <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:gap-4">
                <label className={FIELD_CLASS}>
                    <span className={FIELD_LABEL_CLASS}>Action</span>
                    <select
                        value={action}
                        onChange={(e) => setSelectedAction(e.target.value)}
                        className={SELECT_CLASS}
                    >
                        <ActionOptions values={actions} />
                    </select>
                </label>

                <label className={FIELD_CLASS}>
                    <span className="mb-1 flex items-center gap-2 font-medium text-gray-700">
                        <span className="truncate">Metric</span>
                        {series.help && (
                            <HelpButton label={series.label} lines={helpLines(series.help)} />
                        )}
                    </span>
                    <select
                        value={series.key}
                        onChange={(e) => setSeriesKey(e.target.value)}
                        className={SELECT_CLASS}
                    >
                        <MetricOptions sections={sections} />
                    </select>
                </label>

                {/* <label className={FIELD_CLASS}>
                    <span className={FIELD_LABEL_CLASS}>Hand</span>
                    <select
                        value={handFilter}
                        onChange={(e) => setHandFilter(e.target.value as HandFilter)}
                        className={SELECT_CLASS}
                    >
                        <option value="both">Both hands</option>
                        <option value="left">Left</option>
                        <option value="right">Right</option>
                    </select>
                </label> */}
            </div>

            {points.length === 0 ? (
                <p className="rounded-lg border border-dashed border-gray-300 p-6 text-center text-base text-gray-400">
                    No results for this hand.
                </p>
            ) : (
                <div className="h-64 sm:h-72 lg:h-80">
                    <ResponsiveContainer width="100%" height="100%">
                        <LineChart
                            data={points}
                            margin={{ top: 8, right: 20, bottom: 5, left: 5 }}
                        >
                            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                            <XAxis
                                dataKey="key"
                                interval={0}
                                padding={{ left: 12, right: 12 }}
                                tick={{ fontSize: 12 }}
                                tickFormatter={(key: string) => pointByKey.get(key)?.time ?? ''}
                            />
                            <YAxis
                                tick={{ fontSize: 12 }}
                                width={56}
                                label={{
                                    value: axisLabel,
                                    angle: -90,
                                    position: 'insideLeft',
                                    style: { fontSize: 12, textAnchor: 'middle' },
                                }}
                            />
                            <Tooltip
                                content={({ active, label }) => {
                                    const point =
                                        active && typeof label === 'string'
                                            ? pointByKey.get(label)
                                            : undefined
                                    return point ? (
                                        <SessionTooltip point={point} unit={series.unit} />
                                    ) : null
                                }}
                            />
                            {visibleHands.map((hand) => (
                                <Line
                                    key={hand}
                                    type="monotone"
                                    dataKey={hand}
                                    name={HAND_LABEL[hand]}
                                    stroke={HAND_COLOUR[hand]}
                                    strokeWidth={2}
                                    connectNulls
                                    isAnimationActive={false}
                                    dot={({ cx, cy, index }) => (
                                        <PhaseDot
                                            key={`${hand}-${index}`}
                                            cx={cx}
                                            cy={cy}
                                            colour={HAND_COLOUR[hand]}
                                            phase={points[index]?.phase ?? null}
                                            show={points[index]?.hand === hand}
                                        />
                                    )}
                                    activeDot={false}
                                />
                            ))}
                        </LineChart>
                    </ResponsiveContainer>
                </div>
            )}

            <ChartLegend hands={visibleHands} phases={phasesShown} />
        </section>
    )
}

function PhaseDot({
    cx,
    cy,
    colour,
    phase,
    show,
}: {
    cx: number | undefined
    cy: number | undefined
    colour: string
    phase: AnalysisPhase | null
    show: boolean
}) {
    if (!show || cx === undefined || cy === undefined) return <g />
    if (phase === null) {
        return (
            <rect
                x={cx - DOT_RADIUS + 1}
                y={cy - DOT_RADIUS + 1}
                width={(DOT_RADIUS - 1) * 2}
                height={(DOT_RADIUS - 1) * 2}
                fill="#ffffff"
                stroke={colour}
                strokeWidth={2}
            />
        )
    }
    return (
        <circle
            cx={cx}
            cy={cy}
            r={DOT_RADIUS}
            fill={phase === 'post' ? colour : '#ffffff'}
            stroke={colour}
            strokeWidth={2}
        />
    )
}

function ChartLegend({
    hands,
    phases,
}: {
    hands: Hand[]
    phases: Set<AnalysisPhase | null>
}) {
    const phaseEntries: { phase: AnalysisPhase | null; label: string }[] = [
        { phase: 'pre', label: PHASE_BADGE.pre },
        { phase: 'post', label: PHASE_BADGE.post },
        { phase: null, label: 'Not set' },
    ]

    return (
        <div className="flex flex-wrap items-center justify-center gap-x-5 gap-y-1 text-sm text-gray-600">
            {hands.map((hand) => (
                <span key={hand} className="inline-flex items-center gap-1.5">
                    <svg width={18} height={14} viewBox="0 0 18 14" aria-hidden="true">
                        <line
                            x1={1}
                            y1={7}
                            x2={17}
                            y2={7}
                            stroke={HAND_COLOUR[hand]}
                            strokeWidth={4}
                            strokeLinecap="round"
                        />
                    </svg>
                    {HAND_LABEL[hand]}
                </span>
            ))}
            {phaseEntries
                .filter((entry) => phases.has(entry.phase))
                .map((entry) => (
                    <span key={entry.label} className="inline-flex items-center gap-1.5">
                        <svg width={14} height={14} viewBox="0 0 14 14" aria-hidden="true">
                            <PhaseDot
                                cx={7}
                                cy={7}
                                colour="#4b5563"
                                phase={entry.phase}
                                show
                            />
                        </svg>
                        {entry.label}
                    </span>
                ))}
        </div>
    )
}

function SessionTooltip({
    point,
    unit,
}: {
    point: SessionPoint
    unit: string | undefined
}) {
    const value = point[point.hand]
    return (
        <div className="max-w-xs space-y-1 rounded-md border border-gray-200 bg-white px-3 py-2 text-sm shadow-lg">
            <p className="font-medium text-gray-900">
                {point.time} - {HAND_LABEL[point.hand]} #{point.number}
            </p>
            <p className="tabular-nums text-gray-800">{formatValue(value, unit)}</p>
            {point.phase !== null && (
                <p className="text-gray-700">{PHASE_BADGE[point.phase]}</p>
            )}
            {point.tags.length > 0 && (
                <p className="text-gray-700">{point.tags.join(', ')}</p>
            )}
            {point.notes.trim() !== '' && (
                <p className="whitespace-pre-wrap break-words text-gray-600">
                    {point.notes}
                </p>
            )}
        </div>
    )
}