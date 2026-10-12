// frontend/src/features/visits/VisitPage.tsx

import { useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useDeleteVisit, useVisit } from '@/features/visits/api'
import {
	useAnalysis,
	useDeleteAnalysis,
	useVisitAnalyses,
} from '@/features/analyses/api'
import { annotationsOf } from '@/features/analyses/annotations'
import {
	AnnotationSummary,
	PhaseBadge,
} from '@/features/analyses/AnnotationControls'
import {
	AnalysisVideo,
	AnnotationEditor,
} from '@/features/analyses/AnalysisPanels'
import { actionLabel } from '@/features/visits/actions'
import { AnalysisTable } from '@/features/visits/AnalysisTable'
import { ConfirmButton } from '@/shared/components/ConfirmButton'
import { Button } from '@/shared/components/ui/Button'
import {
	IconAssessment,
	IconBack,
	IconCamera,
	IconCards,
	IconEdit,
	IconExport,
	IconSettings,
	IconTable,
} from '@/shared/components/ui/icons'
import { formatDate, formatDateTime, fullName } from '@/shared/format'
import type { Analysis, AnalysisSummary, Visit } from '@/types/models'
import {
	formatValue,
	helpLines,
	METRIC_GROUPS,
	metricsForAction,
	summaryValue,
	type MetricSection,
	type SummaryField,
} from '@/features/visits/metrics'
import { HelpButton, type TooltipAlign } from '@/shared/components/HelpButton'
import { SessionChart } from '@/features/visits/SessionChart'
import { usePatient } from '@/features/patients/api'
import { StickyBanner, useScrolledPast } from '@/shared/components/StickyBanner'

type AnalysisView = 'cards' | 'table'

const VIEW_STORAGE_KEY = 'mars.visit-analysis-view'

const VIEW_OPTIONS: { value: AnalysisView; label: string; icon: ReactNode }[] = [
	{ value: 'cards', label: 'Cards', icon: <IconCards /> },
	{ value: 'table', label: 'Table', icon: <IconTable /> },
]

function readStoredView(): AnalysisView {
	try {
		return localStorage.getItem(VIEW_STORAGE_KEY) === 'table' ? 'table' : 'cards'
	} catch {
		return 'cards'
	}
}

function storeView(view: AnalysisView) {
	try {
		localStorage.setItem(VIEW_STORAGE_KEY, view)
	} catch {
		return
	}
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
	const { data: patient } = usePatient(patientId)
	const { markerRef, past } = useScrolledPast()

	const visitLabel = `${formatDate(visit.date)} Visit`

	return (
		<>
			<StickyBanner visible={past} tone="green">
				{patient ? `${fullName(patient)} - ${visitLabel}` : visitLabel}
			</StickyBanner>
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
				<div ref={markerRef} />
				<hr className="border-gray-200" />
				<AnalysisSection patientId={patientId} visitId={visit.id} />
			</div>
		</>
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
	const [view, setView] = useState<AnalysisView>(readStoredView)

	const chooseView = (next: AnalysisView) => {
		setView(next)
		storeView(next)
	}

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
				<>
					<ViewToggle view={view} onChange={chooseView} />
					{view === 'table' ? (
						<AnalysisTable
							patientId={patientId}
							visitId={visitId}
							analyses={analyses}
						/>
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
				</>
			)}
		</div>
	)
}

function ViewToggle({
	view,
	onChange,
}: {
	view: AnalysisView
	onChange: (view: AnalysisView) => void
}) {
	return (
		<div
			role="group"
			aria-label="Results layout"
			className="grid grid-cols-2 overflow-hidden rounded-md border border-gray-300 bg-white"
		>
			{VIEW_OPTIONS.map((option, index) => {
				const selected = option.value === view
				return (
					<button
						key={option.value}
						type="button"
						aria-pressed={selected}
						onClick={() => onChange(option.value)}
						className={`inline-flex items-center justify-center gap-2 px-3 py-2 text-base font-medium transition-colors sm:text-lg ${index > 0 ? 'border-l border-gray-300' : ''} ${selected
							? 'bg-purple-200 text-purple-900'
							: 'text-gray-700 hover:bg-gray-50'
							}`}
					>
						<span aria-hidden className="shrink-0">
							{option.icon}
						</span>
						{option.label}
					</button>
				)
			})}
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
	const [optionsOpen, setOptionsOpen] = useState(false)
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
					{optionsOpen && (
						<>
							{!editing && (
								<Button
									variant="secondary"
									icon={<IconEdit />}
									onClick={() => {
										setEditing(true)
										setOptionsOpen(false)
									}}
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
						</>
					)}
					<Button
						variant="secondary"
						onClick={() => setOptionsOpen((open) => !open)}
						aria-expanded={optionsOpen}
						title={optionsOpen ? 'Hide options' : 'Show options'}
					>
						<span aria-hidden className="flex h-6 items-center sm:h-7">
							<IconSettings />
						</span>
						<span className="sr-only">
							{optionsOpen ? 'Hide options' : 'Show options'}
						</span>
					</Button>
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
				footer={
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

function AnalysisBody({
	analysis,
	footer,
}: {
	analysis: Analysis
	footer: ReactNode
}) {
	if (analysis.status === 'queued' || analysis.status === 'processing') {
		return (
			<div className="space-y-3">
				<div className="flex items-center gap-2 text-base text-gray-600">
					<span className="inline-block h-3 w-3 animate-pulse rounded-full bg-blue-500" />
					Processing... (this can take a minute)
				</div>
				{footer}
			</div>
		)
	}

	if (analysis.status === 'failed') {
		return (
			<div className="space-y-3">
				<div className="rounded border border-red-200 bg-red-50 p-3 text-base text-red-700">
					Analysis failed: {analysis.error_message ?? 'unknown error'}
				</div>
				{footer}
			</div>
		)
	}

	const summary = analysis.result?.summary_json ?? null

	return (
		<div className="space-y-4 pt-2">
			{summary && Object.keys(summary).length > 0 ? (
				<>
					<MetricTable
						sections={metricsForAction(analysis.action)}
						summary={summary}
					/>
					<MetricList
						sections={metricsForAction(analysis.action)}
						summary={summary}
					/>
				</>
			) : (
				<p className="text-base text-gray-500">
					No summary metrics for this analysis.
				</p>
			)}
			{footer}
		</div>
	)
}

function MetricTable({
	sections,
	summary,
}: {
	sections: MetricSection[]
	summary: AnalysisSummary
}) {
	const fields = sections.flatMap((section) => section.fields)
	const groupStarts = new Set(
		sections.slice(1).flatMap((section) => section.fields.slice(0, 1)),
	)
	const alignAt = (index: number, count: number): TooltipAlign =>
		count > 1 && index >= count / 2 ? 'end' : 'start'
	const divider = (field: SummaryField) =>
		groupStarts.has(field) ? 'border-l border-gray-200' : ''
	const fieldsWithGroupUnit = new Set(
		sections
			.filter((section) => METRIC_GROUPS[section.group].unit)
			.flatMap((section) => section.fields),
	)
	const groupHasUnit = (field: SummaryField) => fieldsWithGroupUnit.has(field)

	let columnIndex = 0
	const sectionAlign = sections.map((section) => {
		const align = alignAt(columnIndex, fields.length)
		columnIndex += section.fields.length
		return align
	})

	return (
		<div className="hidden md:block">
			<table
				className={`border-collapse ${fields.length >= 3 ? 'w-full table-fixed' : 'w-auto'}`}
			>
				<thead>
					<tr>
						{sections.map((section, index) => (
							<th
								key={section.group}
								scope="colgroup"
								colSpan={section.fields.length}
								className={`px-3 pb-1 text-left text-sm font-semibold uppercase tracking-wide text-gray-500 ${index > 0 ? 'border-l border-gray-200' : ''}`}
							>
								<span className="inline-flex items-center gap-2">
									{groupTitle(section)}
									<HelpButton
										label={METRIC_GROUPS[section.group].title}
										lines={helpLines(METRIC_GROUPS[section.group].help)}
										align={sectionAlign[index]}
									/>
								</span>
							</th>
						))}
					</tr>
					<tr className="border-b border-gray-200">
						{fields.map((field, index) => (
							<th
								key={field.key}
								scope="col"
								className={`px-3 py-1 text-left align-bottom text-base font-medium text-gray-700 ${divider(field)}`}
							>
								<MetricLabel
									field={field}
									showUnit={!groupHasUnit(field)}
									align={alignAt(index, fields.length)}
								/>
							</th>
						))}
					</tr>
				</thead>
				<tbody>
					<tr>
						{fields.map((field) => (
							<td
								key={field.key}
								className={`px-3 pt-1.5 text-xl font-semibold tabular-nums text-gray-900 ${divider(field)}`}
							>
								{formatValue(summaryValue(summary, field.key), field.unit)}
							</td>
						))}
					</tr>
				</tbody>
			</table>
		</div>
	)
}

function MetricList({
	sections,
	summary,
}: {
	sections: MetricSection[]
	summary: AnalysisSummary
}) {
	return (
		<div className="space-y-4 md:hidden">
			{sections.map((section) => (
				<section key={section.group}>
					<h4 className="mb-1 flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-gray-500">
						{groupTitle(section)}
						<HelpButton
							label={METRIC_GROUPS[section.group].title}
							lines={helpLines(METRIC_GROUPS[section.group].help)}
						/>
					</h4>
					<dl className="divide-y divide-gray-100 border-y border-gray-100">
						{section.fields.map((field) => (
							<div
								key={field.key}
								className="flex items-center justify-between gap-3 py-1.5"
							>
								<dt className="text-base text-gray-700">
									<MetricLabel
										field={field}
										showUnit={!METRIC_GROUPS[section.group].unit}
										align="start"
									/>
								</dt>
								<dd className="text-lg font-semibold tabular-nums text-gray-900">
									{formatValue(summaryValue(summary, field.key), field.unit)}
								</dd>
							</div>
						))}
					</dl>
				</section>
			))}
		</div>
	)
}

function groupTitle(section: MetricSection): string {
	const { title, unit } = METRIC_GROUPS[section.group]
	return unit ? `${title} (${unit})` : title
}

function MetricLabel({
	field,
	showUnit,
	align,
}: {
	field: SummaryField
	showUnit: boolean
	align: TooltipAlign
}) {
	return (
		<span className="inline-flex items-start gap-1.5">
			<span>
				{field.label}
				{showUnit && field.unit ? ` (${field.unit})` : ''}
			</span>
			{field.help && (
				<HelpButton
					label={field.label}
					lines={helpLines(field.help)}
					align={align}
				/>
			)}
		</span>
	)
}