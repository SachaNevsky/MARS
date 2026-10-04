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
import { actionName } from '@/features/visits/actions'
import { CHART_SERIES, summaryValue } from '@/features/visits/metrics'
import { Button } from '@/shared/components/ui/Button'
import { IconCancel, IconSettings } from '@/shared/components/ui/icons'
import { formatDate, formatDateTime } from '@/shared/format'
import type { Analysis, Visit } from '@/types/models'

type Hand = 'left' | 'right'
type HandFilter = 'both' | Hand
type XMode = 'visit' | 'analysis'
type Aggregate = 'mean' | 'max'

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
const FIELD_LABEL_CLASS = 'mb-1 block truncate font-medium text-gray-700'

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

function aggregateValues(values: number[], how: Aggregate): number | null {
	if (values.length === 0) return null
	if (how === 'max') return Math.max(...values)
	return values.reduce((sum, v) => sum + v, 0) / values.length
}

function localDate(iso: string): string {
	const date = new Date(iso)
	const pad = (n: number) => String(n).padStart(2, '0')
	return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

function buildPoints(
	analyses: Analysis[],
	visits: Visit[],
	seriesKey: string,
	xMode: XMode,
	aggregate: Aggregate,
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
			.map((analysis) => {
				const value = valueOf(analysis)
				return {
					key: analysis.id,
					label: formatDate(localDate(analysis.created_at)),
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
					aggregate,
				)

			const label = formatDate(visitById.get(visitId)?.date ?? '')
			return {
				key: visitId,
				label,
				tooltipLabel: label,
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

	const [settingsOpen, setSettingsOpen] = useState(false)
	const [selectedAction, setSelectedAction] = useState<string | null>(null)
	const [seriesKey, setSeriesKey] = useState(CHART_SERIES[0].key)
	const [xMode, setXMode] = useState<XMode>('visit')
	const [aggregate, setAggregate] = useState<Aggregate>('mean')
	const [handFilter, setHandFilter] = useState<HandFilter>('both')

	const completed = useMemo(
		() =>
			(analysesQuery.data ?? []).filter(
				(a) => a.status === 'complete' && a.result,
			),
		[analysesQuery.data],
	)

	const actions = useMemo(
		() => [...new Set(completed.map((a) => a.action))].sort(),
		[completed],
	)

	const action =
		selectedAction !== null && actions.includes(selectedAction)
			? selectedAction
			: (actions[0] ?? null)

	const points = useMemo(
		() =>
			action === null
				? []
				: buildPoints(
					completed.filter((a) => a.action === action),
					visitsQuery.data ?? [],
					seriesKey,
					xMode,
					aggregate,
				),
		[completed, action, visitsQuery.data, seriesKey, xMode, aggregate],
	)

	const pointByKey = useMemo(
		() => new Map(points.map((p) => [p.key, p])),
		[points],
	)

	const visibleHands = handFilter === 'both' ? HANDS : [handFilter]
	const starts = visitStarts(points, visibleHands)
	const floor = belowAxis(points, visibleHands)

	const series = CHART_SERIES.find((s) => s.key === seriesKey)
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
				<div className="flex items-end gap-3 lg:contents">
					<label className="block min-w-0 flex-1 text-base">
						<span className={FIELD_LABEL_CLASS}>Action</span>
						<select
							value={action}
							onChange={(e) => setSelectedAction(e.target.value)}
							className={SELECT_CLASS}
						>
							{actions.map((a) => (
								<option key={a} value={a}>
									{actionName(a)}
								</option>
							))}
						</select>
					</label>
					<Button
						variant="secondary"
						className="lg:hidden"
						icon={settingsOpen ? <IconCancel /> : <IconSettings />}
						onClick={() => setSettingsOpen((s) => !s)}
					>
						{settingsOpen ? 'Close' : 'Options'}
					</Button>
				</div>

				<div
					className={`${settingsOpen ? 'grid' : 'hidden'} gap-4 rounded-lg border border-gray-200 p-4 lg:contents`}
				>
					<ChartSettings
						seriesKey={seriesKey}
						setSeriesKey={setSeriesKey}
						xMode={xMode}
						setXMode={setXMode}
						aggregate={aggregate}
						setAggregate={setAggregate}
						handFilter={handFilter}
						setHandFilter={setHandFilter}
					/>
				</div>
			</div>

			<div className="h-64 sm:h-72 lg:h-96">
				<ResponsiveContainer width="100%" height="100%">
					<LineChart data={points}>
						<CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
						<XAxis
							dataKey="key"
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
	seriesKey,
	setSeriesKey,
	xMode,
	setXMode,
	aggregate,
	setAggregate,
	handFilter,
	setHandFilter,
}: {
	seriesKey: string
	setSeriesKey: (v: string) => void
	xMode: XMode
	setXMode: (v: XMode) => void
	aggregate: Aggregate
	setAggregate: (v: Aggregate) => void
	handFilter: HandFilter
	setHandFilter: (v: HandFilter) => void
}) {
	return (
		<>
			<label className={FIELD_CLASS}>
				<span className={FIELD_LABEL_CLASS}>Metric</span>
				<select
					value={seriesKey}
					onChange={(e) => setSeriesKey(e.target.value)}
					className={SELECT_CLASS}
				>
					{CHART_SERIES.map((s) => (
						<option key={s.key} value={s.key}>
							{s.label}
						</option>
					))}
				</select>
			</label>

			<label className={FIELD_CLASS}>
				<span className={FIELD_LABEL_CLASS}>X axis</span>
				<select
					value={xMode}
					onChange={(e) => setXMode(e.target.value as XMode)}
					className={SELECT_CLASS}
				>
					<option value="visit">Per visit</option>
					<option value="analysis">Per analysis</option>
				</select>
			</label>

			{xMode === 'visit' && (
				<label className={FIELD_CLASS}>
					<span className={FIELD_LABEL_CLASS}>Combine repeats by</span>
					<select
						value={aggregate}
						onChange={(e) => setAggregate(e.target.value as Aggregate)}
						className={SELECT_CLASS}
					>
						<option value="mean">Average</option>
						<option value="max">Highest</option>
					</select>
				</label>
			)}

			<label className={FIELD_CLASS}>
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
			</label>
		</>
	)
}