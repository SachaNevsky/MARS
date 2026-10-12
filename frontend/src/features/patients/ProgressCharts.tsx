// frontend/src/features/patients/ProgressCharts.tsx

import { useMemo, useState, type ReactNode } from 'react'
import {
	CartesianGrid,
	Legend,
	Line,
	LineChart,
	ReferenceLine,
	ResponsiveContainer,
	Tooltip,
	XAxis,
	YAxis,
} from 'recharts'
import { usePatientAnalyses } from '@/features/analyses/api'
import { useVisits } from '@/features/visits/api'
import { isSelectableAction, orderActions } from '@/features/visits/actions'
import { ActionOptions, MetricOptions } from '@/features/visits/SelectOptions'
import {
	chartSeriesFor,
	helpLines,
	metricsForAction,
	summaryValue,
	type Better,
	type MetricHelp,
	type MetricSection,
} from '@/features/visits/metrics'
import { HelpButton } from '@/shared/components/HelpButton'
import { formatDate, formatDateTime } from '@/shared/format'
import type { Analysis, Visit } from '@/types/models'

type Hand = 'left' | 'right'
type HandFilter = 'both' | Hand
type XMode = 'visit' | 'analysis'
type Aggregate = 'mean' | 'best'
type Combine = 'mean' | 'max' | 'min'

const HANDS: Hand[] = ['left', 'right']

const HAND_COLOUR: Record<Hand, string> = {
	left: '#16a34a',
	right: '#7e22ce',
}

const HAND_LABEL: Record<Hand, string> = {
	left: 'Left',
	right: 'Right',
}

const SELECT_CLASS = 'w-full rounded border border-gray-300 px-3 py-2 text-base'
const FIELD_CLASS = 'block min-w-0 text-base lg:flex-1'
const FIELD_LABEL_CLASS = 'mb-1 flex items-center gap-2 font-medium text-gray-700'

const REPEATS_HELP: MetricHelp = {
	what: 'How the repeats of an action in one visit become a single point.',
	read: 'Average uses every repeat; Best uses the best repeat for this metric.',
}

const SHORT_DATE = new Intl.DateTimeFormat(undefined, {
	day: 'numeric',
	month: 'short',
})

interface ChartPoint {
	key: string
	label: string
	tooltipLabel: string
	visitId: string
	left: number | null
	right: number | null
}

interface VisitStart {
	key: string
	value: number
}

function aggregateValues(values: number[], how: Combine): number | null {
	if (values.length === 0) return null
	if (how === 'max') return Math.max(...values)
	if (how === 'min') return Math.min(...values)
	return values.reduce((sum, v) => sum + v, 0) / values.length
}

function localDate(iso: string): string {
	const date = new Date(iso)
	const pad = (n: number) => String(n).padStart(2, '0')
	return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

function shortDate(isoDate: string): string {
	const [year, month, day] = isoDate.split('-').map(Number)
	if (!year || !month || !day) return isoDate
	return SHORT_DATE.format(new Date(year, month - 1, day))
}

function buildPoints(
	analyses: Analysis[],
	visits: Visit[],
	seriesKey: string,
	xMode: XMode,
	combine: Combine,
): ChartPoint[] {
	const valueOf = (analysis: Analysis): number | null =>
		summaryValue(analysis.result?.summary_json, seriesKey)

	const visitById = new Map(visits.map((v) => [v.id, v]))
	const visitOrder = (visitId: string): string => {
		const visit = visitById.get(visitId)
		return visit ? `${visit.date} ${visit.created_at}` : ''
	}

	if (xMode === 'analysis') {
		return analyses
			.slice()
			.sort(
				(a, b) =>
					visitOrder(a.visit_id).localeCompare(visitOrder(b.visit_id)) ||
					a.created_at.localeCompare(b.created_at),
			)
			.map((analysis, index, sorted) => {
				const value = valueOf(analysis)
				const day = localDate(analysis.created_at)
				const sameDayAsPrevious =
					index > 0 && localDate(sorted[index - 1].created_at) === day
				return {
					key: analysis.id,
					label: sameDayAsPrevious ? '' : shortDate(day),
					tooltipLabel: formatDateTime(analysis.created_at),
					visitId: analysis.visit_id,
					left: analysis.hand === 'left' ? value : null,
					right: analysis.hand === 'right' ? value : null,
				}
			})
	}

	const byVisit = new Map<string, Analysis[]>()
	for (const analysis of analyses) {
		const existing = byVisit.get(analysis.visit_id) ?? []
		existing.push(analysis)
		byVisit.set(analysis.visit_id, existing)
	}

	return [...byVisit.entries()]
		.sort(([a], [b]) => visitOrder(a).localeCompare(visitOrder(b)))
		.map(([visitId, group]) => {
			const forHand = (hand: Hand) =>
				aggregateValues(
					group
						.filter((a) => a.hand === hand)
						.map(valueOf)
						.filter((v): v is number => v !== null),
					combine,
				)

			const visitDate = visitById.get(visitId)?.date ?? ''
			return {
				key: visitId,
				label: shortDate(visitDate),
				tooltipLabel: formatDate(visitDate),
				visitId,
				left: forHand('left'),
				right: forHand('right'),
			}
		})
}

function visitStarts(points: ChartPoint[], hands: Hand[]): VisitStart[] {
	const seen = new Set<string>()
	const starts: VisitStart[] = []
	for (const point of points) {
		if (seen.has(point.visitId)) continue
		const values = hands
			.map((hand) => point[hand])
			.filter((v): v is number => v !== null)
		if (values.length === 0) continue
		seen.add(point.visitId)
		starts.push({ key: point.key, value: Math.max(...values) })
	}
	return starts
}

function belowAxis(points: ChartPoint[], hands: Hand[]): number {
	const values = points
		.flatMap((point) => hands.map((hand) => point[hand]))
		.filter((v): v is number => v !== null)
	const low = Math.min(0, ...values)
	const high = Math.max(0, ...values)
	return low - (high - low + 1) * 2
}

export function ProgressCharts({ patientId }: { patientId: string }) {
	const analysesQuery = usePatientAnalyses(patientId)
	const visitsQuery = useVisits(patientId)

	const [selectedAction, setSelectedAction] = useState<string | null>(null)
	const [seriesKey, setSeriesKey] = useState<string | null>(null)
	const [xMode] = useState<XMode>('visit')
	const [aggregate, setAggregate] = useState<Aggregate>('mean')
	const [handFilter] = useState<HandFilter>('both')

	const completed = useMemo(
		() =>
			(analysesQuery.data ?? []).filter(
				(a) => a.status === 'complete' && a.result,
			),
		[analysesQuery.data],
	)

	const actions = useMemo(
		() =>
			orderActions([...new Set(completed.map((a) => a.action))]).filter(
				isSelectableAction,
			),
		[completed],
	)

	const action =
		selectedAction !== null && actions.includes(selectedAction)
			? selectedAction
			: (actions[0] ?? null)

	const sections = useMemo(
		() => (action === null ? [] : metricsForAction(action)),
		[action],
	)
	const seriesOptions = useMemo(() => chartSeriesFor(sections), [sections])
	const series =
		seriesOptions.find((s) => s.key === seriesKey) ?? seriesOptions[0] ?? null
	const activeSeriesKey = series?.key ?? ''
	const better = series?.better
	const combine: Combine =
		aggregate === 'best' && better
			? better === 'higher'
				? 'max'
				: 'min'
			: 'mean'

	const points = useMemo(
		() =>
			action === null
				? []
				: buildPoints(
					completed.filter((a) => a.action === action),
					visitsQuery.data ?? [],
					activeSeriesKey,
					xMode,
					combine,
				),
		[completed, action, visitsQuery.data, activeSeriesKey, xMode, combine],
	)

	const pointByKey = useMemo(
		() => new Map(points.map((p) => [p.key, p])),
		[points],
	)

	const visibleHands = handFilter === 'both' ? HANDS : [handFilter]
	const starts = visitStarts(points, visibleHands)
	const floor = belowAxis(points, visibleHands)

	const axisLabel = series
		? `${series.label}${series.unit ? ` (${series.unit})` : ''}`
		: ''

	if (analysesQuery.isLoading) {
		return <p className="text-base text-gray-500">Loading results...</p>
	}
	if (completed.length === 0 || action === null) {
		return (
			<p className="rounded-lg border border-dashed border-gray-300 p-6 text-center text-base text-gray-400">
				No completed analyses yet.
			</p>
		)
	}

	return (
		<div className="space-y-4">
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

				<ChartSettings
					sections={sections}
					seriesKey={activeSeriesKey}
					setSeriesKey={setSeriesKey}
					xMode={xMode}
					aggregate={aggregate}
					setAggregate={setAggregate}
					better={better}
				/>
			</div>

			<div className="h-64 sm:h-72 lg:h-96">
				<ResponsiveContainer width="100%" height="100%">
					<LineChart data={points}>
						<CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
						<XAxis
							dataKey="key"
							interval={xMode === 'analysis' ? 0 : 'preserveEnd'}
							tick={{ fontSize: 12 }}
							tickFormatter={(key: string) => pointByKey.get(key)?.label ?? ''}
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
							labelFormatter={(label: ReactNode) =>
								typeof label === 'string'
									? (pointByKey.get(label)?.tooltipLabel ?? label)
									: label
							}
							formatter={(value) =>
								typeof value === 'number' ? value.toFixed(2) : value
							}
						/>
						<Legend />
						{starts.map((start) => (
							<ReferenceLine
								key={start.key}
								segment={[
									{ x: start.key, y: start.value },
									{ x: start.key, y: floor },
								]}
								stroke="#6b7280"
								strokeDasharray="2 4"
								ifOverflow="hidden"
							/>
						))}
						{visibleHands.map((hand) => (
							<Line
								key={hand}
								type="monotone"
								dataKey={hand}
								name={HAND_LABEL[hand]}
								stroke={HAND_COLOUR[hand]}
								strokeWidth={2}
								connectNulls
							/>
						))}
					</LineChart>
				</ResponsiveContainer>
			</div>
		</div>
	)
}

function ChartSettings({
	sections,
	seriesKey,
	setSeriesKey,
	xMode,
	aggregate,
	setAggregate,
	better,
}: {
	sections: MetricSection[]
	seriesKey: string
	setSeriesKey: (v: string) => void
	xMode: XMode
	aggregate: Aggregate
	setAggregate: (v: Aggregate) => void
	better: Better | undefined
}) {
	const selectedSeries = chartSeriesFor(sections).find(
		(s) => s.key === seriesKey,
	)

	return (
		<>
			<label className={FIELD_CLASS}>
				<span className={FIELD_LABEL_CLASS}>
					<span className="truncate">Metric</span>
					{selectedSeries?.help && (
						<HelpButton
							label={selectedSeries.label}
							lines={helpLines(selectedSeries.help)}
						/>
					)}
				</span>
				<select
					value={seriesKey}
					onChange={(e) => setSeriesKey(e.target.value)}
					className={SELECT_CLASS}
				>
					<MetricOptions sections={sections} />
				</select>
			</label>

			{xMode === 'visit' && (
				<label className={FIELD_CLASS}>
					<span className={FIELD_LABEL_CLASS}>
						<span className="truncate">Repeats</span>
						<HelpButton
							label="Repeats"
							lines={helpLines(REPEATS_HELP)}
							align="end"
						/>
					</span>
					<select
						value={better ? aggregate : 'mean'}
						disabled={!better}
						onChange={(e) => setAggregate(e.target.value as Aggregate)}
						className={`${SELECT_CLASS} disabled:bg-gray-100 disabled:text-gray-500`}
					>
						<option value="mean">Average</option>
						{better && <option value="best">Best</option>}
					</select>
				</label>
			)}
		</>
	)
}