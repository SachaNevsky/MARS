// frontend/src/features/visits/VisitPage.tsx

import { useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useDeleteVisit, useVisit } from '@/features/visits/api'
import {
	useAnalysis,
	useAnalysisVideo,
	useDeleteAnalysis,
	useUpdateAnalysisAnnotations,
	useVisitAnalyses,
} from '@/features/analyses/api'
import {
	annotationsOf,
	type AnalysisAnnotations,
} from '@/features/analyses/annotations'
import {
	AnnotationFields,
	AnnotationSummary,
	PhaseBadge,
} from '@/features/analyses/AnnotationControls'
import { ApiError } from '@/shared/api/client'
import { actionLabel } from '@/features/visits/actions'
import { ConfirmButton } from '@/shared/components/ConfirmButton'
import { Button } from '@/shared/components/ui/Button'
import {
	IconAssessment,
	IconBack,
	IconCamera,
	IconCancel,
	IconCollapse,
	IconEdit,
	IconExpand,
	IconExport,
	IconHideVideo,
	IconSave,
	IconShowVideo,
} from '@/shared/components/ui/icons'
import { formatDate, formatDateTime } from '@/shared/format'
import type { Analysis, AnalysisSummary, Visit } from '@/types/models'
import {
	DEGREES,
	FIELD_GROUPS,
	GROUP_HELP,
	RANGE_HELP,
	formatValue,
	helpLines,
	metricsForAction,
	summaryValue,
	type FieldGroup,
	type MetricHelp,
	type RangeRow,
	type SummaryField,
} from '@/features/visits/metrics'
import { HelpButton, type TooltipAlign } from '@/shared/components/HelpButton'
import { SessionChart } from '@/features/visits/SessionChart'

const RANGE_TITLE = 'Range of motion'

const GROUP_TITLES: Record<FieldGroup, string> = {
	smoothness: 'Smoothness',
	compensation: 'Compensation (trunk motion)',
	speed: 'Speed',
}

export function VisitPage() {
	const { patientId, visitId } = useParams()
	if (!patientId) return <p>Missing patient id.</p>
	if (!visitId) return <NewAssessment patientId={patientId} />
	return <VisitLoader patientId={patientId} visitId={visitId} />
}

function NewAssessment({ patientId }: { patientId: string }) {
	const today = new Date().toISOString().slice(0, 10)

	return (
		<div className="space-y-4">
			<BackLink patientId={patientId} />
			<h1 className="text-xl font-bold text-gray-900 sm:text-2xl">
				New Arm Movement Assessment
			</h1>
			<p className="text-base text-gray-500">{formatDate(today)}</p>

			<AddVideoCard patientId={patientId} />
		</div>
	)
}

function VisitLoader({
	patientId,
	visitId,
}: {
	patientId: string
	visitId: string
}) {
	const visitQuery = useVisit(patientId, visitId)
	if (visitQuery.isLoading) {
		return <p className="text-base text-gray-500">Loading...</p>
	}
	if (visitQuery.isError || !visitQuery.data) {
		return <p className="text-base text-red-600">Could not load visit.</p>
	}
	return <VisitEditor patientId={patientId} visit={visitQuery.data} />
}

function VisitEditor({ patientId, visit }: { patientId: string; visit: Visit }) {
	const navigate = useNavigate()
	const deleteVisit = useDeleteVisit(patientId)

	return (
		<div className="space-y-4">
			<BackLink patientId={patientId} />

			<div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
				<h1 className="text-xl font-bold text-gray-900 sm:text-2xl">
					Visit · {formatDate(visit.date)}
				</h1>
				<div className="flex flex-wrap items-center gap-2">
					<Button
						variant="primary"
						icon={<IconExport />}
						onClick={() =>
							navigate(`/patients/${patientId}/export?visitId=${visit.id}`)
						}
					>
						Export visit data
					</Button>
					<ConfirmButton
						label="Delete visit"
						confirmLabel="Delete visit"
						onConfirm={() =>
							deleteVisit.mutate(visit.id, {
								onSuccess: () => navigate(`/patients/${patientId}`),
							})
						}
						pending={deleteVisit.isPending}
						pendingLabel="Deleting..."
					/>
				</div>
			</div>

			<p className="text-sm text-gray-500">
				Created {formatDateTime(visit.created_at)}
			</p>

			<hr className="border-gray-200" />
			<AnalysisSection patientId={patientId} visitId={visit.id} />
		</div>
	)
}

function BackLink({ patientId }: { patientId: string }) {
	return (
		<p>
			<Link
				to={`/patients/${patientId}`}
				className="inline-flex items-center gap-2 text-base text-blue-700 hover:underline sm:text-lg"
			>
				<IconBack />
				Back to patient
			</Link>
		</p>
	)
}

function AnalysisSection({
	patientId,
	visitId,
}: {
	patientId: string
	visitId: string
}) {
	const analysesQuery = useVisitAnalyses(patientId, visitId)
	const analyses = analysesQuery.data ?? []

	return (
		<div className="space-y-4">
			<h2 className="text-lg font-semibold text-gray-900 sm:text-xl">
				Arm Movement Analysis
			</h2>

			<AddVideoCard patientId={patientId} visitId={visitId} />

			<SessionChart analyses={analyses} />

			{analyses.length === 0 ? (
				<p className="text-base text-gray-500">
					No analyses yet. Add a video above to start.
				</p>
			) : (
				<div className="space-y-3">
					{analyses.map((a) => (
						<AnalysisCard
							key={a.id}
							patientId={patientId}
							visitId={visitId}
							analysisId={a.id}
							initial={a}
						/>
					))}
				</div>
			)}
		</div>
	)
}

function AddVideoCard({
	patientId,
	visitId,
}: {
	patientId: string
	visitId?: string
}) {
	const navigate = useNavigate()

	return (
		<section className="w-full space-y-4 rounded-lg border border-gray-200 bg-white p-4">
			<h3 className="flex items-center gap-2 text-base font-semibold text-gray-900 sm:text-lg">
				<IconAssessment />
				New Assessment
			</h3>
			<Button
				variant="primary"
				icon={<IconCamera />}
				onClick={() =>
					navigate(
						`/patients/${patientId}/assessment/record${visitId ? `?visitId=${visitId}` : ''
						}`,
					)
				}
				className="w-full py-4"
			>
				Record or upload
			</Button>
		</section>
	)
}

function AnalysisCard({
	patientId,
	visitId,
	analysisId,
	initial,
}: {
	patientId: string
	visitId: string
	analysisId: string
	initial: Analysis
}) {
	const { data } = useAnalysis(patientId, visitId, analysisId)
	const analysis = data ?? initial
	const deleteAnalysis = useDeleteAnalysis(patientId, visitId)
	const [editing, setEditing] = useState(false)

	return (
		<div className="rounded-lg border border-gray-200 bg-white p-4">
			<div className="mb-2 flex items-start justify-between gap-3">
				<div className="min-w-0">
					<span className="flex flex-wrap items-center gap-2 text-base font-medium text-gray-900 sm:text-lg">
						{actionLabel(analysis.action)} · {analysis.hand} · #{analysis.number}
						<PhaseBadge phase={analysis.phase} />
					</span>
					<p className="text-sm text-gray-500">
						{formatDateTime(analysis.created_at)}
					</p>
				</div>
				<div className="flex shrink-0 flex-wrap items-center justify-end gap-2">
					{!editing && (
						<Button
							variant="secondary"
							icon={<IconEdit />}
							onClick={() => setEditing(true)}
						>
							Edit details
						</Button>
					)}
					<ConfirmButton
						label="Delete"
						confirmLabel="Delete analysis"
						onConfirm={() => deleteAnalysis.mutate(analysis.id)}
						pending={deleteAnalysis.isPending}
						pendingLabel="Deleting..."
					/>
				</div>
			</div>

			{editing && (
				<AnnotationEditor
					patientId={patientId}
					visitId={visitId}
					analysis={analysis}
					onDone={() => setEditing(false)}
				/>
			)}

			<AnalysisBody
				analysis={analysis}
				footerStart={
					editing ? null : (
						<AnnotationSummary annotations={annotationsOf(analysis)} />
					)
				}
			/>

			{analysis.keep_video && analysis.status === 'complete' && (
				<AnalysisVideo
					patientId={patientId}
					visitId={visitId}
					analysisId={analysis.id}
				/>
			)}
		</div>
	)
}

function AnnotationEditor({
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

function AnalysisVideo({
	patientId,
	visitId,
	analysisId,
}: {
	patientId: string
	visitId: string
	analysisId: string
}) {
	const [visible, setVisible] = useState(false)
	const { data: url, isLoading, isError } = useAnalysisVideo(
		patientId,
		visitId,
		analysisId,
		visible,
	)

	return (
		<div className="mt-3 space-y-2">
			<Button
				variant="secondary"
				icon={visible ? <IconHideVideo /> : <IconShowVideo />}
				onClick={() => setVisible((v) => !v)}
			>
				{visible ? 'Hide video' : 'View video'}
			</Button>

			{visible && isLoading && (
				<p className="text-base text-gray-500">Loading video...</p>
			)}
			{visible && isError && (
				<p className="text-base text-red-600">Could not load the video.</p>
			)}
			{visible && url && (
				<video
					src={url}
					controls
					playsInline
					preload="metadata"
					className="block max-h-[45vh] w-full rounded-lg bg-black object-contain sm:max-h-[55vh]"
				/>
			)}
		</div>
	)
}

function AnalysisBody({
	analysis,
	footerStart,
}: {
	analysis: Analysis
	footerStart: ReactNode
}) {
	if (analysis.status === 'queued' || analysis.status === 'processing') {
		return (
			<div className="space-y-3">
				<div className="flex items-center gap-2 text-base text-gray-600">
					<span className="inline-block h-3 w-3 animate-pulse rounded-full bg-blue-500" />
					Processing... (this can take a minute)
				</div>
				{footerStart}
			</div>
		)
	}

	if (analysis.status === 'failed') {
		return (
			<div className="space-y-3">
				<div className="rounded border border-red-200 bg-red-50 p-3 text-base text-red-700">
					Analysis failed: {analysis.error_message ?? 'unknown error'}
				</div>
				{footerStart}
			</div>
		)
	}

	return (
		<AnalysisSummaryTables
			action={analysis.action}
			summary={analysis.result?.summary_json ?? null}
			footerStart={footerStart}
		/>
	)
}

interface SummaryColumn {
	group: FieldGroup
	fields: SummaryField[]
}

function AnalysisSummaryTables({
	action,
	summary,
	footerStart,
}: {
	action: string
	summary: AnalysisSummary | null
	footerStart: ReactNode
}) {
	const [expanded, setExpanded] = useState(false)

	if (!summary || Object.keys(summary).length === 0) {
		return (
			<div className="space-y-3">
				<p className="text-base text-gray-500">
					No summary metrics for this analysis.
				</p>
				{footerStart}
			</div>
		)
	}

	const metrics = metricsForAction(action)
	const simpleRange = metrics.simple.range
	const showRange = expanded
		? metrics.ranges.length > 0
		: simpleRange !== undefined

	const columns: SummaryColumn[] = FIELD_GROUPS.flatMap((group) => {
		if (expanded) {
			const fields = metrics.fields[group]
			return fields.length > 0 ? [{ group, fields }] : []
		}
		const field = metrics.simple[group]
		return field ? [{ group, fields: [field] }] : []
	})

	const sectionCount = (showRange ? 1 : 0) + columns.length
	const helpAlignAt = (position: number): TooltipAlign =>
		sectionCount > 1 && position === sectionCount - 1 ? 'end' : 'start'
	const columnOffset = showRange ? 1 : 0

	return (
		<div className="space-y-5 pt-3">
			<div className="flex flex-col gap-4 lg:flex-row lg:items-start">
				{showRange &&
					(expanded ? (
						<RangeTable
							rows={metrics.ranges}
							summary={summary}
							helpAlign={helpAlignAt(0)}
						/>
					) : (
						simpleRange && (
							<SummaryFieldTable
								title={RANGE_TITLE}
								help={RANGE_HELP}
								fields={[simpleRange]}
								summary={summary}
								helpAlign={helpAlignAt(0)}
							/>
						)
					))}
				{columns.map((column, index) => (
					<SummaryFieldTable
						key={column.group}
						title={GROUP_TITLES[column.group]}
						help={GROUP_HELP[column.group]}
						fields={column.fields}
						summary={summary}
						helpAlign={helpAlignAt(columnOffset + index)}
					/>
				))}
			</div>

			<div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
				<div className="min-w-0">{footerStart}</div>
				<div className="flex shrink-0 justify-end">
					<Button
						variant="secondary"
						icon={expanded ? <IconCollapse /> : <IconExpand />}
						onClick={() => setExpanded((e) => !e)}
					>
						{expanded ? 'Show fewer metrics' : 'Show all metrics'}
					</Button>
				</div>
			</div>
		</div>
	)
}

function RangeTable({
	rows,
	summary,
	helpAlign = 'start',
}: {
	rows: RangeRow[]
	summary: AnalysisSummary
	helpAlign?: TooltipAlign
}) {
	return (
		<section className="lg:flex-1">
			<SectionHeading
				title={`${RANGE_TITLE} (${DEGREES})`}
				help={RANGE_HELP}
				helpAlign={helpAlign}
			/>
			<div className="overflow-x-auto pb-2">
				<table className="w-full text-sm">
					<thead>
						<tr className="text-gray-600">
							<th className="px-2 py-1 text-left font-medium">Measure</th>
							<th className="px-2 py-1 text-right font-medium">Min</th>
							<th className="px-2 py-1 text-right font-medium">Max</th>
							<th className="px-2 py-1 text-right font-medium">Range</th>
						</tr>
					</thead>
					<tbody>
						{rows.map((row) => (
							<tr key={row.label} className="border-t border-gray-100">
								<td className="whitespace-nowrap px-2 py-1 font-medium text-gray-700">
									{row.label}
								</td>
								{(
									[
										{ key: row.minKey, name: 'min', help: row.help.min },
										{ key: row.maxKey, name: 'max', help: row.help.max },
										{ key: row.romKey, name: 'range', help: row.help.range },
									] satisfies { key: string; name: string; help: MetricHelp }[]
								).map((cell) => (
									<td key={cell.key} className="px-2 py-1 text-right tabular-nums">
										<span className="inline-flex items-center justify-end gap-2">
											{formatValue(summaryValue(summary, cell.key))}
											<HelpButton
												label={`${row.label} ${cell.name}`}
												lines={helpLines(cell.help)}
												align="end"
											/>
										</span>
									</td>
								))}
							</tr>
						))}
					</tbody>
				</table>
			</div>
		</section>
	)
}

function SummaryFieldTable({
	title,
	help,
	fields,
	summary,
	helpAlign = 'start',
}: {
	title: string
	help: MetricHelp
	fields: SummaryField[]
	summary: AnalysisSummary
	helpAlign?: TooltipAlign
}) {
	return (
		<section className="lg:flex-1">
			<SectionHeading title={title} help={help} helpAlign={helpAlign} />
			<table className="w-full text-sm">
				<tbody>
					{fields.map((field) => (
						<tr key={field.key} className="border-t border-gray-100">
							<td className="px-2 py-1 pr-6 text-gray-700">
								<span className="inline-flex items-center gap-2">
									<span>
										{field.label}
										{field.unit ? ` (${field.unit})` : ''}
									</span>
									{field.help && (
										<HelpButton
											label={field.label}
											lines={helpLines(field.help)}
											align={helpAlign}
										/>
									)}
								</span>
							</td>
							<td className="px-2 py-1 text-right tabular-nums">
								{formatValue(summaryValue(summary, field.key))}
							</td>
						</tr>
					))}
				</tbody>
			</table>
		</section>
	)
}

function SectionHeading({
	title,
	help,
	helpAlign = 'start',
}: {
	title: string
	help: MetricHelp
	helpAlign?: TooltipAlign
}) {
	return (
		<h4 className="mb-2 flex items-center gap-2 text-base font-semibold text-gray-800">
			{title}
			<HelpButton label={title} lines={helpLines(help)} align={helpAlign} />
		</h4>
	)
}