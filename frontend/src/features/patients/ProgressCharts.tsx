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
import {
	chartSeriesFor,
	helpLines,
	metricsForAction,
	summaryValue,
	type Better,
	type SummaryField,
} from '@/features/visits/metrics'
import { HelpButton } from '@/shared/components/HelpButton'
import { Button } from '@/shared/components/ui/Button'
import { IconCancel, IconSettings } from '@/shared/components/ui/icons'
import { formatDate, formatDateTime } from '@/shared/format'
import type { Analysis, Visit } from '@/types/models'

type Hand = 'left' | 'right'
type HandFilter = 'both' | Hand
type XMode = 'visit' | 'analysis'
type Aggregate = 'mean' | 'best'
type Combine = 'mean' | 'max' | 'min'
type TimeScale = 'linear' | 'scaled'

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
	time: number
	label: string
	tooltipLabel: string
	visitId: string
	left: number | null
	right: number | null
}

interface VisitStart {
	key: string
	time: number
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

const SHORT_DATE = new Intl.DateTimeFormat(undefined, {
	day: 'numeric',
	month: 'short',
})

function parseLocalDate(isoDate: string): Date | null {
	const [year, month, day] = isoDate.split('-').map(Number)
	if (!year || !month || !day) return null
	return new Date(year, month - 1, day, 12)
}

function shortDate(isoDate: string): string {
	const date = parseLocalDate(isoDate)
	return date ? SHORT_DATE.format(date) : isoDate
}

function localDayAt(time: number, offsetDays: number, hour: number): number {
	const date = new Date(time)
	return new Date(
		date.getFullYear(),
		date.getMonth(),
		date.getDate() + offsetDays,
		hour,
	).getTime()
}

function timeAxis(points: ChartPoint[]): {
	domain: [number, number]
	ticks: number[]
} {
	if (points.length === 0) return { domain: [0, 1], ticks: [] }
	const times = points.map((p) => p.time)
	const first = Math.min(...times)
	const last = Math.max(...times)
	const ticks = [...new Set(times.map((time) => localDayAt(time, 0, 12)))].sort(
		(a, b) => a - b,
	)
	return {
		domain: [localDayAt(first, 0, 0), localDayAt(last, 1, 0)],
		ticks,
	}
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
					time: Date.parse(analysis.created_at),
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
				time:
					parseLocalDate(visitDate)?.getTime() ??
					Date.parse(group[0].created_at),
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
		starts.push({
			key: point.key,
			time: point.time,
			value: Math.max(...values),
		})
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
	const [seriesKey, setSeriesKey] = useState<string | null>(null)
	const [xMode, setXMode] = useState<XMode>('visit')
	const [aggregate, setAggregate] = useState<Aggregate>('mean')
	const [handFilter, setHandFilter] = useState<HandFilter>('both')
	const [timeScale, setTimeScale] = useState<TimeScale>('linear')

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

	const seriesOptions = useMemo(
		() => (action === null ? [] : chartSeriesFor(metricsForAction(action))),
		[action],
	)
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

	const pointByTime = useMemo(
		() => new Map(points.map((p) => [p.time, p])),
		[points],
	)

	const scaledAxis = useMemo(() => timeAxis(points), [points])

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
						seriesOptions={seriesOptions}
						seriesKey={activeSeriesKey}
						better={better}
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
						{timeScale === 'scaled' ? (
							<XAxis
								dataKey="time"
								type="number"
								domain={scaledAxis.domain}
								ticks={scaledAxis.ticks}
								tick={{ fontSize: 12 }}
								tickFormatter={(time: number) =>
									SHORT_DATE.format(new Date(time))
								}
							/>
						) : (
							<XAxis
								dataKey="key"
								interval={xMode === 'analysis' ? 0 : 'preserveEnd'}
								tick={{ fontSize: 12 }}
								tickFormatter={(key: string) =>
									pointByKey.get(key)?.label ?? ''
								}
							/>
						)}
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
							labelFormatter={(label: ReactNode) => {
								const point =
									typeof label === 'string'
										? pointByKey.get(label)
										: typeof label === 'number'
											? pointByTime.get(label)
											: undefined
								return point?.tooltipLabel ?? label
							}}
							formatter={(value) =>
								typeof value === 'number' ? value.toFixed(2) : value
							}
						/>
						<Legend />
						{starts.map((start) => (
							<ReferenceLine
								key={start.key}
								segment={[
									{
										x: timeScale === 'scaled' ? start.time : start.key,
										y: start.value,
									},
									{
										x: timeScale === 'scaled' ? start.time : start.key,
										y: floor,
									},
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

			<div className="flex justify-end">
				<label className="flex items-center gap-2 text-sm text-gray-700">
					<span className="font-medium">Time axis</span>
					<select
						value={timeScale}
						onChange={(e) => setTimeScale(e.target.value as TimeScale)}
						className="rounded border border-gray-300 px-2 py-1 text-sm"
					>
						<option value="linear">Linear time</option>
						<option value="scaled">Scaled time</option>
					</select>
				</label>
			</div>
		</div>
	)
}

function ChartSettings({
	seriesOptions,
	seriesKey,
	setSeriesKey,
	xMode,
	setXMode,
	aggregate,
	setAggregate,
	better,
	handFilter,
	setHandFilter,
}: {
	seriesOptions: SummaryField[]
	seriesKey: string
	setSeriesKey: (v: string) => void
	xMode: XMode
	setXMode: (v: XMode) => void
	aggregate: Aggregate
	setAggregate: (v: Aggregate) => void
	better: Better | undefined
	handFilter: HandFilter
	setHandFilter: (v: HandFilter) => void
}) {
	const selectedSeries = seriesOptions.find((s) => s.key === seriesKey)

	return (
		<>
			<label className={FIELD_CLASS}>
				<span className="mb-1 flex items-center gap-2 font-medium text-gray-700">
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
					{seriesOptions.map((s) => (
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
						value={better ? aggregate : 'mean'}
						disabled={!better}
						onChange={(e) => setAggregate(e.target.value as Aggregate)}
						className={`${SELECT_CLASS} disabled:bg-gray-100 disabled:text-gray-500`}
					>
						<option value="mean">Average</option>
						{better && (
							<option value="best">
								Best ({better === 'higher' ? 'highest' : 'lowest'})
							</option>
						)}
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