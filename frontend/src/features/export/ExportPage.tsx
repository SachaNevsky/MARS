// frontend/src/features/export/ExportPage.tsx

import { useEffect, useState, type ReactNode } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { useCurrentUser } from '@/features/auth/api'
import { usePatientAnalyses } from '@/features/analyses/api'
import { useExportPdf, type ExportAudience } from '@/features/export/api'
import {
	ACTION_COMMENT_MAX_LENGTH,
	ALL_EXPORT_ACTIONS,
	AUDIENCES,
	FUNCTIONAL_ACTION_VALUES,
	FUNCTIONAL_METRIC_FIELDS,
	FUNCTIONAL_METRIC_KEYS,
	RANGE_PICKS,
	RECOMMENDATION_MAX_LENGTH,
	ROM_ACTION_VALUES,
	SUMMARY_MAX_LENGTH,
	arms,
	blockingReasons,
	buildRequest,
	defaultPreferences,
	isFunctionalAction,
	isSummaryAudience,
	loadPreferences,
	rangeFor,
	savePreferences,
	sortVisits,
	toIsoDate,
	trialCounts,
	visitStart,
	visitsInRange,
	wholeStay,
	type DateRange,
	type ExportPreferences,
	type ExportSelection,
	type ScopeKind,
} from '@/features/export/options'
import { usePatient, useUpdatePatient } from '@/features/patients/api'
import { actionName, ACTION_CATEGORY_LABEL } from '@/features/visits/actions'
import { useVisits } from '@/features/visits/api'
import { ApiError } from '@/shared/api/client'
import { HelpButton } from '@/shared/components/HelpButton'
import { Button } from '@/shared/components/ui/Button'
import { IconBack, IconExport, IconRedo } from '@/shared/components/ui/icons'
import { Input } from '@/shared/components/ui/Input'
import { SideInput } from '@/shared/components/ui/SideInput'
import { TextArea } from '@/shared/components/ui/TextArea'
import { formatDate, fullName } from '@/shared/format'
import type { Analysis, Patient, Side, Visit } from '@/types/models'

const OBJECT_URL_LIFETIME_MS = 60_000
const EXPORT_AUDIENCES: ExportAudience[] = ['session', 'handover', 'progress']
const MONTHS_SHORT = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

const PERCENT_HELP = [
	"The affected arm's value as a percentage of the unaffected arm's, for the same action and visit.",
	'100% means both arms match. It is shown for ranges and maxima only.',
]

type PreferencesByAudience = Record<ExportAudience, ExportPreferences>

export function ExportPage() {
	const { patientId } = useParams()
	if (!patientId) return <p>Missing patient id.</p>
	return <ExportLoader patientId={patientId} />
}

function ExportLoader({ patientId }: { patientId: string }) {
	const [params] = useSearchParams()
	const patientQuery = usePatient(patientId)
	const visitsQuery = useVisits(patientId)
	const analysesQuery = usePatientAnalyses(patientId)
	const userQuery = useCurrentUser()

	if (
		patientQuery.isLoading ||
		visitsQuery.isLoading ||
		analysesQuery.isLoading ||
		userQuery.isLoading
	) {
		return <p className="text-base text-gray-500">Loading...</p>
	}
	if (patientQuery.isError || !patientQuery.data) {
		return <p className="text-base text-red-600">Could not load patient.</p>
	}
	if (visitsQuery.isError || analysesQuery.isError) {
		return <p className="text-base text-red-600">Could not load visits.</p>
	}
	return (
		<ExportForm
			patient={patientQuery.data}
			visits={visitsQuery.data ?? []}
			analyses={analysesQuery.data ?? []}
			userId={userQuery.data?.id ?? null}
			requestedVisitId={params.get('visitId')}
		/>
	)
}

function shortDate(iso: string): string {
	const [, month, day] = iso.split('-').map(Number)
	return `${day} ${MONTHS_SHORT[month - 1] ?? ''}`
}

function timeOf(isoDateTime: string): string {
	const date = new Date(isoDateTime)
	if (Number.isNaN(date.getTime())) return ''
	return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

function plural(count: number, word: string): string {
	return `${count} ${word}${count === 1 ? '' : 's'}`
}

function fitToPatient(
	preferences: ExportPreferences,
	audience: ExportAudience,
	visits: Visit[],
	today: string,
): ExportPreferences {
	if (preferences.scopeKind !== 'range' || preferences.rangePick === 'custom') {
		return preferences
	}
	const range = rangeFor(preferences.rangePick, visits, null, today)
	if (visitsInRange(visits, range).length > 0) return preferences
	return { ...preferences, rangePick: defaultPreferences(audience).rangePick }
}

function ExportForm({
	patient,
	visits: unsortedVisits,
	analyses,
	userId,
	requestedVisitId,
}: {
	patient: Patient
	visits: Visit[]
	analyses: Analysis[]
	userId: string | null
	requestedVisitId: string | null
}) {
	const visits = sortVisits(unsortedVisits)
	const today = toIsoDate(new Date())
	const latestVisit = visits[visits.length - 1] ?? null
	const requestedVisit = visits.find((v) => v.id === requestedVisitId) ?? null

	const [stored] = useState(() => loadPreferences(userId))
	const [audience, setAudience] = useState<ExportAudience>(
		stored?.lastAudience ?? (requestedVisit ? 'session' : 'handover'),
	)
	const [preferences, setPreferences] = useState<PreferencesByAudience>(() => {
		const initial = (a: ExportAudience) =>
			fitToPatient(stored?.byAudience[a] ?? defaultPreferences(a), a, visits, today)
		return { session: initial('session'), handover: initial('handover'), progress: initial('progress') }
	})
	const [visitId, setVisitId] = useState<string | null>(
		requestedVisit?.id ?? latestVisit?.id ?? null,
	)
	const [customRange, setCustomRange] = useState<DateRange | null>(() => wholeStay(visits))
	const [overrides, setOverrides] = useState<Record<string, string[]>>({})
	const [expanded, setExpanded] = useState<Set<string>>(new Set())
	const [comments, setComments] = useState<Record<string, string>>({})
	const [summaryText, setSummaryText] = useState('')
	const [recommendation, setRecommendation] = useState('')
	const [observationsText, setObservationsText] = useState('')
	const [chosenSide, setChosenSide] = useState<Side | null>(null)

	const exportPdf = useExportPdf(patient.id)
	const updatePatient = useUpdatePatient(patient.id)

	useEffect(() => {
		savePreferences(userId, { lastAudience: audience, byAudience: preferences })
	}, [userId, audience, preferences])

	const prefs = preferences[audience]
	const summaryMode = isSummaryAudience(audience)
	const scopeKind: ScopeKind = audience === 'session' ? 'visit' : prefs.scopeKind
	const update = (patch: Partial<ExportPreferences>) =>
		setPreferences((prev) => ({ ...prev, [audience]: { ...prev[audience], ...patch } }))

	const range = rangeFor(prefs.rangePick, visits, customRange, today)
	const customRangeInvalid =
		scopeKind === 'range' && prefs.rangePick === 'custom' && (range === null || range.from > range.to)
	const selectedVisit = visits.find((v) => v.id === visitId) ?? null
	const scopeVisits =
		scopeKind === 'visit'
			? selectedVisit
				? [selectedVisit]
				: []
			: visitsInRange(visits, range)
	const scope =
		scopeKind === 'visit'
			? selectedVisit
				? { kind: 'visit' as const, visit_id: selectedVisit.id }
				: null
			: range && !customRangeInvalid
				? { kind: 'range' as const, date_from: range.from, date_to: range.to }
				: null

	const affectedSide = patient.affected_side ?? chosenSide
	const counts = trialCounts(
		analyses,
		new Set(scopeVisits.map((v) => v.id)),
		arms(affectedSide, prefs.includeUnaffected),
	)
	const countOf = (action: string) => counts.get(action) ?? 0
	const excluded = new Set(prefs.excludedActions)
	const selectedActions = ALL_EXPORT_ACTIONS.filter(
		(a) => countOf(a) > 0 && !excluded.has(a),
	)
	const metricsFor = (action: string) => overrides[action] ?? prefs.metrics

	const selection: ExportSelection = {
		audience,
		preferences: prefs,
		scope,
		visitCount: scopeVisits.length,
		actions: selectedActions,
		metricsFor,
		affectedSide,
		customRangeInvalid,
		hasVisits: visits.length > 0,
	}
	const reasons = blockingReasons(selection)

	const setExcludedActions = (values: string[], exclude: boolean) =>
		setPreferences((prev) => {
			const next = new Set(prev[audience].excludedActions)
			for (const value of values) {
				if (exclude) next.add(value)
				else next.delete(value)
			}
			const excludedActions = ALL_EXPORT_ACTIONS.filter((a) => next.has(a))
			return { ...prev, [audience]: { ...prev[audience], excludedActions } }
		})
	const setActionChecked = (action: string, checked: boolean) =>
		setExcludedActions([action], !checked)
	const setGroupChecked = (values: string[], checked: boolean) =>
		setExcludedActions(values, !checked)
	const toggleExpanded = (action: string) =>
		setExpanded((prev) => {
			const next = new Set(prev)
			if (next.has(action)) next.delete(action)
			else next.add(action)
			return next
		})
	const toggleKey = (keys: string[], key: string, checked: boolean) =>
		FUNCTIONAL_METRIC_KEYS.filter((k) => (k === key ? checked : keys.includes(k)))

	const resetAudience = () => {
		setPreferences((prev) => ({ ...prev, [audience]: defaultPreferences(audience) }))
		setOverrides({})
		setExpanded(new Set())
	}

	const handleExport = () => {
		if (reasons.length > 0 || scope === null || affectedSide === null) return
		const request = buildRequest(
			selection,
			audience,
			scope,
			affectedSide,
			comments,
			summaryMode ? summaryText : observationsText,
			recommendation,
		)
		if (patient.affected_side === null && chosenSide !== null) {
			updatePatient.mutate({ affected_side: chosenSide })
		}
		const tab = window.open('', '_blank')
		if (tab) tab.document.title = 'Generating PDF...'
		exportPdf.mutate(request, {
			onSuccess: (url) => {
				if (tab) tab.location.href = url
				else window.location.assign(url)
				window.setTimeout(() => URL.revokeObjectURL(url), OBJECT_URL_LIFETIME_MS)
			},
			onError: () => tab?.close(),
		})
	}

	const exportError =
		exportPdf.error instanceof ApiError
			? exportPdf.error.message
			: exportPdf.isError
				? 'Could not generate the PDF. Try again.'
				: null

	const audienceLabel = AUDIENCES.find((a) => a.value === audience)?.label ?? ''
	const firstDate = scopeVisits[0]?.date
	const lastDate = scopeVisits[scopeVisits.length - 1]?.date
	const dateSummary =
		firstDate && lastDate
			? firstDate === lastDate
				? shortDate(firstDate)
				: `${shortDate(firstDate)} - ${shortDate(lastDate)}`
			: ''
	const summaryLine = [
		`${audienceLabel}: ${plural(selectedActions.length, 'action')}`,
		plural(scopeVisits.length, 'visit'),
		dateSummary,
	]
		.filter(Boolean)
		.join(', ')

	const backTo = requestedVisit
		? `/patients/${patient.id}/visits/${requestedVisit.id}`
		: `/patients/${patient.id}`

	return (
		<div className="space-y-4">
			<p>
				<Link
					to={backTo}
					className="inline-flex items-center gap-2 text-base text-blue-700 hover:underline sm:text-lg"
				>
					<IconBack />
					{requestedVisit ? 'Back to visit' : 'Back to patient'}
				</Link>
			</p>

			<div>
				<h1 className="text-xl font-bold text-gray-900 sm:text-2xl">Export data</h1>
				<p className="text-lg text-gray-700 sm:text-xl">
					{fullName(patient)} - {patient.participant_code}
				</p>
			</div>

			<Section
				number={1}
				title="Who is this for?"
				description="Each choice starts with its own defaults. Your last choices for each are remembered on this device."
			>
				<div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
					{AUDIENCES.map((option) => {
						const value = EXPORT_AUDIENCES.find((a) => a === option.value) ?? null
						const selected = value === audience
						return (
							<label
								key={option.value}
								className={`flex items-start gap-2 rounded-md border px-3 py-2 ${
									value === null
										? 'cursor-not-allowed border-gray-200 opacity-60'
										: selected
											? 'cursor-pointer border-blue-600 bg-blue-50'
											: 'cursor-pointer border-gray-300'
								}`}
							>
								<input
									type="radio"
									name="audience"
									checked={selected}
									disabled={value === null}
									onChange={() => value && setAudience(value)}
									className="mt-1.5 h-4 w-4"
								/>
								<span>
									<span className="block text-base font-medium text-gray-900">
										{option.label}
										{value === null && (
											<span className="ml-2 rounded-full bg-gray-200 px-2 py-0.5 text-xs font-normal text-gray-600">
												Coming soon
											</span>
										)}
									</span>
									<span className="block text-sm text-gray-600">{option.description}</span>
								</span>
							</label>
						)
					})}
				</div>
				{audience === 'progress' && (
					<div className="mt-4">
						<CommentField
							id="recommendation"
							label="Recommendation"
							helper="Shown at the top of the PDF, e.g. continued rehab, a longer stay or funding."
							value={recommendation}
							onChange={setRecommendation}
							maxLength={RECOMMENDATION_MAX_LENGTH}
						/>
					</div>
				)}
			</Section>

			<Section number={2} title="Which visits">
				<div className="flex flex-wrap items-center gap-x-6 gap-y-2">
					<Radio
						name="scope"
						label="Single visit"
						checked={scopeKind === 'visit'}
						onChange={() => update({ scopeKind: 'visit' })}
					/>
					<Radio
						name="scope"
						label="All visits"
						checked={scopeKind === 'range'}
						disabled={audience === 'session'}
						onChange={() => update({ scopeKind: 'range' })}
					/>
					{audience === 'session' && <Helper>Session notes cover one visit</Helper>}
				</div>
				<div className="mt-3 space-y-2">
					{visits.length === 0 ? (
						<Helper>This patient has no visits yet.</Helper>
					) : scopeKind === 'visit' ? (
						<>
							<select
								value={visitId ?? ''}
								onChange={(e) => setVisitId(e.target.value)}
								className="w-full rounded-md border border-gray-800 px-3 py-2 text-base sm:w-auto sm:text-lg"
							>
								{[...visits].reverse().map((visit) => (
									<option key={visit.id} value={visit.id}>
										{formatDate(visit.date)}, {timeOf(visitStart(visit, analyses))} -{' '}
										{visit.clinician_name}
									</option>
								))}
							</select>
							{summaryMode && (
								<Helper>
									With one visit there is no trend, so the PDF shows values only and no charts.
								</Helper>
							)}
						</>
					) : (
						<>
							<div
								role="group"
								aria-label="Date range"
								className="inline-flex flex-wrap overflow-hidden rounded-md border border-gray-300"
							>
								{RANGE_PICKS.map((option, index) => (
									<button
										key={option.value}
										type="button"
										aria-pressed={prefs.rangePick === option.value}
										onClick={() => update({ rangePick: option.value })}
										className={`px-3 py-1.5 text-base ${index > 0 ? 'border-l border-gray-300' : ''} ${
											prefs.rangePick === option.value
												? 'bg-blue-50 font-semibold text-blue-800'
												: 'bg-white text-gray-700 hover:bg-gray-50'
										}`}
									>
										{option.label}
									</button>
								))}
							</div>
							{prefs.rangePick === 'custom' && (
								<div className="flex flex-wrap gap-4">
									<label className="flex items-center gap-2 text-base text-gray-700">
										From
										<Input
											type="date"
											value={customRange?.from ?? ''}
											onChange={(e) =>
												setCustomRange((prev) => ({ from: e.target.value, to: prev?.to ?? e.target.value }))
											}
										/>
									</label>
									<label className="flex items-center gap-2 text-base text-gray-700">
										To
										<Input
											type="date"
											value={customRange?.to ?? ''}
											onChange={(e) =>
												setCustomRange((prev) => ({ from: prev?.from ?? e.target.value, to: e.target.value }))
											}
										/>
									</label>
								</div>
							)}
							<Helper>
								{customRangeInvalid
									? 'The start date must be on or before the end date.'
									: scopeVisits.length > 0
										? `${plural(scopeVisits.length, 'visit')}, ${dateSummary}`
										: 'No visits in this range.'}
							</Helper>
						</>
					)}
				</div>
			</Section>

			<Section
				number={3}
				title="Actions"
				description="Counts are completed trials in the chosen visits. Actions without trials can't be selected."
			>
				<div className="grid gap-6 md:grid-cols-2">
					{[
						{ title: ACTION_CATEGORY_LABEL.functional, values: FUNCTIONAL_ACTION_VALUES },
						{ title: ACTION_CATEGORY_LABEL.rom, values: ROM_ACTION_VALUES },
					].map((group) => {
						const available = group.values.filter((a) => countOf(a) > 0)
						return (
							<div key={group.title}>
								<div className="mb-1 flex items-baseline justify-between border-b border-gray-200 pb-1">
									<h3 className="text-sm font-semibold uppercase tracking-wide text-gray-500">
										{group.title}
									</h3>
									<span className="flex gap-3">
										<LinkButton onClick={() => setGroupChecked(available, true)}>Select all</LinkButton>
										<LinkButton onClick={() => setGroupChecked(group.values, false)}>Clear</LinkButton>
									</span>
								</div>
								<ul>
									{group.values.map((action) => (
										<ActionRow
											key={action}
											action={action}
											count={countOf(action)}
											checked={selectedActions.includes(action)}
											onCheck={(checked) => setActionChecked(action, checked)}
											summaryMode={summaryMode}
											expanded={expanded.has(action)}
											onToggleExpanded={() => toggleExpanded(action)}
											metrics={metricsFor(action)}
											overridden={overrides[action] !== undefined}
											onMetric={(key, checked) =>
												setOverrides((prev) => ({
													...prev,
													[action]: toggleKey(prev[action] ?? prefs.metrics, key, checked),
												}))
											}
											onUseGlobal={() =>
												setOverrides((prev) => {
													const next = { ...prev }
													delete next[action]
													return next
												})
											}
											comment={comments[action] ?? ''}
											onComment={(text) => setComments((prev) => ({ ...prev, [action]: text }))}
										/>
									))}
								</ul>
							</div>
						)
					})}
				</div>
			</Section>

			<Section
				number={4}
				title="Metrics for functional tasks"
				description="Applies to every selected functional task unless changed in its row above. Range of motion tasks always use their single maximum value."
			>
				<div className="flex flex-wrap gap-x-6 gap-y-2">
					{FUNCTIONAL_METRIC_FIELDS.map((field) => (
						<Check
							key={field.key}
							label={field.label}
							checked={prefs.metrics.includes(field.key)}
							onChange={(checked) => update({ metrics: toggleKey(prefs.metrics, field.key, checked) })}
						/>
					))}
				</div>
				{prefs.metrics.length === 0 && (
					<p className="mt-2 text-sm text-red-600">Pick at least one metric.</p>
				)}
			</Section>

			<Section number={5} title="Arms">
				{patient.affected_side ? (
					<p className="text-base text-gray-700">
						Affected side: <b>{patient.affected_side === 'left' ? 'Left' : 'Right'}</b>{' '}
						<span className="text-sm text-gray-500">
							(from the patient record; change it on the{' '}
							<Link to={`/patients/${patient.id}/edit`} className="text-blue-700 hover:underline">
								edit page
							</Link>
							)
						</span>
					</p>
				) : (
					<div className="space-y-1">
						<SideInput
							name="exportAffectedSide"
							legend="Affected side"
							value={chosenSide}
							onChange={setChosenSide}
							allowUnset={false}
							legendClassName="mb-1 block text-base font-medium text-gray-700"
						/>
						<Helper>
							{chosenSide === null
								? 'Required: not recorded for this patient.'
								: 'This will also be saved to the patient record.'}
						</Helper>
					</div>
				)}
				<div className="mt-3">
					<Check
						label="Include unaffected arm for comparison"
						checked={prefs.includeUnaffected}
						onChange={(checked) => update({ includeUnaffected: checked })}
					/>
				</div>
			</Section>

			<Section number={6} title="Pre and post">
				{summaryMode ? (
					<fieldset>
						<legend className="mb-1 text-base font-medium text-gray-700">
							Value per visit for trends
						</legend>
						<div className="flex flex-wrap gap-x-6 gap-y-2">
							<Radio
								name="trend"
								label="Pre (unlabelled counts as pre)"
								checked={prefs.trendValue === 'pre'}
								onChange={() => update({ trendValue: 'pre' })}
							/>
							<Radio
								name="trend"
								label="Best of visit"
								checked={prefs.trendValue === 'best'}
								onChange={() => update({ trendValue: 'best' })}
							/>
						</div>
					</fieldset>
				) : (
					<Check
						label="Show pre-to-post change"
						checked={prefs.showChange}
						onChange={(checked) => update({ showChange: checked })}
					/>
				)}
			</Section>

			<Section number={7} title="Include in the PDF">
				<div className="flex flex-wrap gap-x-6 gap-y-2">
					{!summaryMode && (
						<Check
							label="Trial notes"
							checked={prefs.includeTrialNotes}
							onChange={(checked) => update({ includeTrialNotes: checked })}
						/>
					)}
					{summaryMode && (
						<>
							<Check
								label="Overview table"
								checked={prefs.includeOverview}
								onChange={(checked) => update({ includeOverview: checked })}
							/>
							<Check
								label="Charts"
								checked={prefs.includeCharts && scopeKind === 'range'}
								disabled={scopeKind === 'visit'}
								onChange={(checked) => update({ includeCharts: checked })}
							/>
							<Check
								label="Method and glossary page"
								checked={prefs.includeMethod}
								onChange={(checked) => update({ includeMethod: checked })}
							/>
							<Check
								label="Best value column"
								checked={prefs.includeBest}
								onChange={(checked) => update({ includeBest: checked })}
							/>
						</>
					)}
					<Check
						label={summaryMode ? '% of unaffected side' : '% of unaffected side column'}
						checked={prefs.includePercent && prefs.includeUnaffected}
						disabled={!prefs.includeUnaffected}
						onChange={(checked) => update({ includePercent: checked })}
						help={<HelpButton label="% of unaffected side" lines={PERCENT_HELP} />}
					/>
				</div>
			</Section>

			<Section
				number={8}
				title="Clinician comments"
				description="Optional. Comments are not saved after the PDF is made."
			>
				{summaryMode ? (
					<>
						<CommentField
							id="clinician-summary"
							label="Clinician summary"
							value={summaryText}
							onChange={setSummaryText}
							maxLength={SUMMARY_MAX_LENGTH}
						/>
						<Helper>Comments for individual actions can be added in their rows above.</Helper>
					</>
				) : (
					<CommentField
						id="observations"
						label="Additional objective observations"
						helper="Objective findings only; this is the O section of your note"
						value={observationsText}
						onChange={setObservationsText}
						maxLength={SUMMARY_MAX_LENGTH}
					/>
				)}
			</Section>

			<div className="sticky bottom-0 z-10 flex flex-wrap items-center gap-2 rounded-lg border border-gray-200 bg-white p-2 shadow-md sm:flex-nowrap sm:gap-3 sm:p-3">
				<div className="order-first w-full min-w-0 sm:order-none sm:flex-1">
					<p className="text-sm text-gray-700 sm:text-base">{summaryLine}</p>
					{reasons.length > 0 && (
						<p className="text-xs text-red-600 sm:text-sm">{reasons.join('. ')}.</p>
					)}
					{exportError && <p className="text-xs text-red-600 sm:text-sm">{exportError}</p>}
				</div>
				<Button
					variant="secondary"
					icon={<IconRedo />}
					onClick={resetAudience}
					className="sm:order-first"
				>
					<span className="sm:hidden">Reset</span>
					<span className="hidden sm:inline">Reset to defaults</span>
				</Button>
				<Button
					variant="primary"
					icon={<IconExport />}
					onClick={handleExport}
					disabled={reasons.length > 0 || exportPdf.isPending}
					className="flex-1 sm:flex-none"
				>
					{exportPdf.isPending ? 'Generating...' : 'Generate PDF'}
				</Button>
			</div>
		</div>
	)
}

function Section({
	number,
	title,
	description,
	children,
}: {
	number: number
	title: string
	description?: string
	children: ReactNode
}) {
	return (
		<section className="rounded-lg border border-gray-200 bg-white p-4">
			<h2 className="flex items-center gap-2 text-base font-semibold text-gray-900 sm:text-lg">
				<span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-gray-100 text-sm text-gray-600">
					{number}
				</span>
				{title}
			</h2>
			{description && <p className="mt-1 text-sm text-gray-500">{description}</p>}
			<div className="mt-3">{children}</div>
		</section>
	)
}

function Helper({ children }: { children: ReactNode }) {
	return <p className="text-sm text-gray-500">{children}</p>
}

function LinkButton({ onClick, children }: { onClick: () => void; children: ReactNode }) {
	return (
		<button type="button" onClick={onClick} className="text-sm text-blue-700 hover:underline">
			{children}
		</button>
	)
}

function Radio({
	name,
	label,
	checked,
	disabled = false,
	onChange,
}: {
	name: string
	label: string
	checked: boolean
	disabled?: boolean
	onChange: () => void
}) {
	return (
		<label
			className={`flex items-center gap-2 text-base ${disabled ? 'cursor-not-allowed text-gray-400' : 'text-gray-700'}`}
		>
			<input
				type="radio"
				name={name}
				checked={checked}
				disabled={disabled}
				onChange={onChange}
				className="h-4 w-4"
			/>
			{label}
		</label>
	)
}

function Check({
	label,
	checked,
	disabled = false,
	onChange,
	help,
}: {
	label: string
	checked: boolean
	disabled?: boolean
	onChange: (checked: boolean) => void
	help?: ReactNode
}) {
	return (
		<span className="inline-flex items-center gap-2">
			<label
				className={`flex items-center gap-2 text-base ${disabled ? 'cursor-not-allowed text-gray-400' : 'text-gray-700'}`}
			>
				<input
					type="checkbox"
					checked={checked}
					disabled={disabled}
					onChange={(e) => onChange(e.target.checked)}
					className="h-4 w-4"
				/>
				{label}
			</label>
			{help}
		</span>
	)
}

function CommentField({
	id,
	label,
	helper,
	value,
	onChange,
	maxLength,
	rows = 3,
}: {
	id: string
	label: string
	helper?: string
	value: string
	onChange: (value: string) => void
	maxLength: number
	rows?: number
}) {
	return (
		<div className="space-y-1">
			<label htmlFor={id} className="block text-base font-medium text-gray-700">
				{label}
			</label>
			{helper && <Helper>{helper}</Helper>}
			<TextArea
				id={id}
				rows={rows}
				maxLength={maxLength}
				value={value}
				onChange={(e) => onChange(e.target.value)}
				className="w-full text-base"
			/>
			<p className="text-right text-xs text-gray-500">
				{value.length} / {maxLength}
			</p>
		</div>
	)
}

function ActionRow({
	action,
	count,
	checked,
	onCheck,
	summaryMode,
	expanded,
	onToggleExpanded,
	metrics,
	overridden,
	onMetric,
	onUseGlobal,
	comment,
	onComment,
}: {
	action: string
	count: number
	checked: boolean
	onCheck: (checked: boolean) => void
	summaryMode: boolean
	expanded: boolean
	onToggleExpanded: () => void
	metrics: string[]
	overridden: boolean
	onMetric: (key: string, checked: boolean) => void
	onUseGlobal: () => void
	comment: string
	onComment: (text: string) => void
}) {
	const functional = isFunctionalAction(action)
	const disabled = count === 0
	const canExpand = checked && (functional || summaryMode)
	const expandLabel = functional
		? summaryMode
			? 'Metrics and comment'
			: 'Metrics'
		: 'Comment'

	return (
		<li className="py-1">
			<div className="flex items-center gap-2">
				<label
					className={`flex flex-1 items-center gap-2 text-base ${disabled ? 'cursor-not-allowed text-gray-400' : 'text-gray-800'}`}
				>
					<input
						type="checkbox"
						checked={checked}
						disabled={disabled}
						onChange={(e) => onCheck(e.target.checked)}
						className="h-4 w-4"
					/>
					<span>
						{actionName(action)}{' '}
						<span className="text-sm text-gray-500">({plural(count, 'trial')})</span>
						{overridden && checked && (
							<span className="ml-2 rounded-full bg-blue-50 px-2 py-0.5 text-xs text-blue-800">
								Custom metrics
							</span>
						)}
					</span>
				</label>
				{canExpand && (
					<button
						type="button"
						onClick={onToggleExpanded}
						aria-expanded={expanded}
						className="rounded-md border border-gray-300 px-2 py-0.5 text-sm text-gray-700 hover:bg-gray-50"
					>
						{expanded ? 'Done' : expandLabel}
					</button>
				)}
			</div>
			{canExpand && expanded && (
				<div className="ml-6 mt-1 space-y-2 rounded-md border border-gray-200 bg-gray-50 p-3">
					{functional && (
						<div>
							<div className="flex items-center justify-between gap-2">
								<span className="text-sm text-gray-700">
									Metrics for this action{' '}
									<span className="text-gray-500">
										{overridden ? '(changed from the list below)' : '(using the list below)'}
									</span>
								</span>
								{overridden && <LinkButton onClick={onUseGlobal}>Use the list below</LinkButton>}
							</div>
							<div className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
								{FUNCTIONAL_METRIC_FIELDS.map((field) => (
									<Check
										key={field.key}
										label={field.label}
										checked={metrics.includes(field.key)}
										onChange={(value) => onMetric(field.key, value)}
									/>
								))}
							</div>
							{metrics.length === 0 && (
								<p className="mt-1 text-sm text-red-600">Pick at least one metric for this action.</p>
							)}
						</div>
					)}
					{summaryMode && (
						<CommentField
							id={`comment-${action}`}
							label="Comment for this action"
							value={comment}
							onChange={onComment}
							maxLength={ACTION_COMMENT_MAX_LENGTH}
							rows={2}
						/>
					)}
				</div>
			)}
		</li>
	)
}
