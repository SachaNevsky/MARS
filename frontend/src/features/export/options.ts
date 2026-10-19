// frontend/src/features/export/options.ts

import type {
	ExportAudience,
	ExportRequest,
	ExportScope,
	TrendValue,
} from '@/features/export/api'
import { FUNCTIONAL_ACTIONS, ROM_ACTIONS } from '@/features/visits/actions'
import {
	chartSeriesFor,
	FUNCTIONAL_TASK_METRICS,
} from '@/features/visits/metrics'
import type { Analysis, Side, Visit } from '@/types/models'

export type Audience = ExportAudience | 'patient'
export type ScopeKind = 'visit' | 'range'
export type RangePick = 'whole' | 'last2' | 'last4' | 'custom'

export interface AudienceOption {
	value: Audience
	label: string
	description: string
}

export const AUDIENCES: AudienceOption[] = [
	{
		value: 'session',
		label: 'Session notes',
		description: 'The Objective part of a SOAP note',
	},
	{
		value: 'handover',
		label: 'Handover / discharge',
		description: 'Another team, a discharge report or the GP',
	},
	{
		value: 'progress',
		label: 'Progress / advocacy',
		description: 'MDT, or the case for more rehab, a longer stay or funding',
	},
	{
		value: 'patient',
		label: 'Patient',
		description: 'A plain-language report for the patient',
	},
]

export const RANGE_PICKS: { value: RangePick; label: string }[] = [
	{ value: 'whole', label: 'Whole stay' },
	{ value: 'last2', label: 'Last 2 weeks' },
	{ value: 'last4', label: 'Last 4 weeks' },
	{ value: 'custom', label: 'Custom' },
]

export const FUNCTIONAL_METRIC_FIELDS = chartSeriesFor(FUNCTIONAL_TASK_METRICS)
export const FUNCTIONAL_METRIC_KEYS = FUNCTIONAL_METRIC_FIELDS.map((f) => f.key)
export const FUNCTIONAL_ACTION_VALUES = FUNCTIONAL_ACTIONS.map((a) => a.value)
export const ROM_ACTION_VALUES = ROM_ACTIONS.map((a) => a.value)
export const ALL_EXPORT_ACTIONS = [...FUNCTIONAL_ACTION_VALUES, ...ROM_ACTION_VALUES]

export const SUMMARY_MAX_LENGTH = 600
export const RECOMMENDATION_MAX_LENGTH = 600
export const ACTION_COMMENT_MAX_LENGTH = 300

/** Options remembered per audience. Nothing here identifies a patient. */
export interface ExportPreferences {
	scopeKind: ScopeKind
	rangePick: RangePick
	metrics: string[]
	excludedActions: string[]
	includeUnaffected: boolean
	trendValue: TrendValue
	showChange: boolean
	includeTrialNotes: boolean
	includeOverview: boolean
	includeCharts: boolean
	includeMethod: boolean
	includeBest: boolean
	includePercent: boolean
}

export function defaultPreferences(audience: ExportAudience): ExportPreferences {
	const common: ExportPreferences = {
		scopeKind: 'range',
		rangePick: 'whole',
		metrics: [...FUNCTIONAL_METRIC_KEYS],
		excludedActions: [],
		includeUnaffected: true,
		trendValue: 'pre',
		showChange: true,
		includeTrialNotes: true,
		includeOverview: true,
		includeCharts: true,
		includeMethod: true,
		includeBest: false,
		includePercent: true,
	}
	if (audience === 'session') {
		return { ...common, scopeKind: 'visit', includeMethod: false, includePercent: false }
	}
	if (audience === 'progress') {
		return { ...common, rangePick: 'last4', includeMethod: false }
	}
	return common
}

export function isSummaryAudience(audience: Audience): boolean {
	return audience === 'handover' || audience === 'progress'
}

export function isFunctionalAction(value: string): boolean {
	return FUNCTIONAL_ACTION_VALUES.includes(value)
}

const STORAGE_PREFIX = 'mars.export-preferences.'
const STORAGE_VERSION = 1
const NO_USER_KEY = 'this-device'

function storageKey(userId: string | null): string {
	return STORAGE_PREFIX + (userId ?? NO_USER_KEY)
}
const EXPORT_AUDIENCES: ExportAudience[] = ['session', 'handover', 'progress']

export interface StoredPreferences {
	lastAudience: ExportAudience
	byAudience: Partial<Record<ExportAudience, ExportPreferences>>
}

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isExportAudience(value: unknown): value is ExportAudience {
	return EXPORT_AUDIENCES.some((a) => a === value)
}

function pick<T>(value: unknown, allowed: readonly T[], fallback: T): T {
	return allowed.find((option) => option === value) ?? fallback
}

function bool(value: unknown, fallback: boolean): boolean {
	return typeof value === 'boolean' ? value : fallback
}

function parsePreferences(
	value: unknown,
	audience: ExportAudience,
): ExportPreferences | null {
	if (!isRecord(value)) return null
	const defaults = defaultPreferences(audience)
	const savedMetrics: unknown[] | null = Array.isArray(value.metrics) ? value.metrics : null
	const metrics = savedMetrics
		? FUNCTIONAL_METRIC_KEYS.filter((key) => savedMetrics.includes(key))
		: defaults.metrics
	const savedExcluded: unknown[] = Array.isArray(value.excludedActions)
		? value.excludedActions
		: []
	const scopeKinds: ScopeKind[] = audience === 'session' ? ['visit'] : ['visit', 'range']
	return {
		scopeKind: pick(value.scopeKind, scopeKinds, defaults.scopeKind),
		rangePick: pick(value.rangePick, RANGE_PICKS.map((p) => p.value), defaults.rangePick),
		metrics: metrics.length > 0 ? metrics : defaults.metrics,
		excludedActions: ALL_EXPORT_ACTIONS.filter((a) => savedExcluded.includes(a)),
		includeUnaffected: bool(value.includeUnaffected, defaults.includeUnaffected),
		trendValue: pick<TrendValue>(value.trendValue, ['pre', 'best'], defaults.trendValue),
		showChange: bool(value.showChange, defaults.showChange),
		includeTrialNotes: bool(value.includeTrialNotes, defaults.includeTrialNotes),
		includeOverview: bool(value.includeOverview, defaults.includeOverview),
		includeCharts: bool(value.includeCharts, defaults.includeCharts),
		includeMethod: bool(value.includeMethod, defaults.includeMethod),
		includeBest: bool(value.includeBest, defaults.includeBest),
		includePercent: bool(value.includePercent, defaults.includePercent),
	}
}

/**
 * Reads the saved preferences for this user, or for this device when nobody
 * is signed in. Anything unreadable is ignored.
 */
export function loadPreferences(userId: string | null): StoredPreferences | null {
	try {
		const raw = localStorage.getItem(storageKey(userId))
		if (raw === null) return null
		const data: unknown = JSON.parse(raw)
		if (!isRecord(data) || data.version !== STORAGE_VERSION) return null
		if (!isExportAudience(data.lastAudience)) return null
		const byAudience: Partial<Record<ExportAudience, ExportPreferences>> = {}
		const saved = isRecord(data.byAudience) ? data.byAudience : {}
		for (const audience of EXPORT_AUDIENCES) {
			const parsed = parsePreferences(saved[audience], audience)
			if (parsed) byAudience[audience] = parsed
		}
		return { lastAudience: data.lastAudience, byAudience }
	} catch {
		return null
	}
}

export function savePreferences(userId: string | null, stored: StoredPreferences) {
	try {
		localStorage.setItem(
			storageKey(userId),
			JSON.stringify({ version: STORAGE_VERSION, ...stored }),
		)
	} catch {
		return
	}
}

export function toIsoDate(date: Date): string {
	const month = String(date.getMonth() + 1).padStart(2, '0')
	const day = String(date.getDate()).padStart(2, '0')
	return `${date.getFullYear()}-${month}-${day}`
}

export function addDays(iso: string, days: number): string {
	const [year, month, day] = iso.split('-').map(Number)
	return toIsoDate(new Date(year, month - 1, day + days))
}

export interface DateRange {
	from: string
	to: string
}

export function wholeStay(visits: Visit[]): DateRange | null {
	if (visits.length === 0) return null
	const dates = visits.map((v) => v.date).sort()
	return { from: dates[0], to: dates[dates.length - 1] }
}

export function rangeFor(
	rangePick: RangePick,
	visits: Visit[],
	custom: DateRange | null,
	today: string,
): DateRange | null {
	if (rangePick === 'whole') return wholeStay(visits)
	if (rangePick === 'last2') return { from: addDays(today, -14), to: today }
	if (rangePick === 'last4') return { from: addDays(today, -28), to: today }
	return custom
}

export function visitsInRange(visits: Visit[], range: DateRange | null): Visit[] {
	if (range === null || range.from > range.to) return []
	return visits.filter((v) => v.date >= range.from && v.date <= range.to)
}

export function sortVisits(visits: Visit[]): Visit[] {
	return [...visits].sort((a, b) =>
		a.date === b.date ? a.created_at.localeCompare(b.created_at) : a.date.localeCompare(b.date),
	)
}

/** When a visit started: its first recording, or when it was created. */
export function visitStart(visit: Visit, analyses: Analysis[]): string {
	const times = analyses
		.filter((a) => a.visit_id === visit.id)
		.map((a) => a.created_at)
		.sort()
	return times[0] ?? visit.created_at
}

export function arms(affectedSide: Side | null, includeUnaffected: boolean): Side[] {
	if (affectedSide === null || includeUnaffected) return ['left', 'right']
	return [affectedSide]
}

/** Completed trials per action in the given visits and arms. */
export function trialCounts(
	analyses: Analysis[],
	visitIds: Set<string>,
	hands: Side[],
): Map<string, number> {
	const counts = new Map<string, number>()
	for (const analysis of analyses) {
		if (analysis.status !== 'complete' || !visitIds.has(analysis.visit_id)) continue
		if (!hands.some((hand) => hand === analysis.hand)) continue
		counts.set(analysis.action, (counts.get(analysis.action) ?? 0) + 1)
	}
	return counts
}

export interface ExportSelection {
	audience: Audience
	preferences: ExportPreferences
	scope: ExportScope | null
	visitCount: number
	actions: string[]
	metricsFor: (action: string) => string[]
	affectedSide: Side | null
	customRangeInvalid: boolean
	hasVisits: boolean
}

export function blockingReasons(selection: ExportSelection): string[] {
	const reasons: string[] = []
	if (selection.audience === 'patient') reasons.push('Patient exports are coming soon')
	if (!selection.hasVisits) reasons.push('This patient has no visits yet')
	else if (selection.customRangeInvalid) reasons.push('The start date must be on or before the end date')
	else if (selection.scope === null || selection.visitCount === 0) reasons.push('No visits in the chosen dates')
	if (selection.actions.length === 0) reasons.push('Select at least one action')
	if (
		selection.actions.some(
			(a) => isFunctionalAction(a) && selection.metricsFor(a).length === 0,
		)
	) {
		reasons.push('Each selected functional task needs at least one metric')
	}
	if (selection.affectedSide === null) reasons.push('Choose the affected side')
	return reasons
}

export function buildRequest(
	selection: ExportSelection,
	audience: ExportAudience,
	scope: ExportScope,
	affectedSide: Side,
	comments: Record<string, string>,
	summaryText: string,
	recommendation: string,
): ExportRequest {
	const p = selection.preferences
	const summary = isSummaryAudience(audience)
	return {
		audience,
		scope,
		actions: selection.actions.map((action) => ({
			action,
			metrics: isFunctionalAction(action) ? selection.metricsFor(action) : [],
			comment: summary ? (comments[action] ?? '').trim() : '',
		})),
		affected_side: affectedSide,
		include_unaffected: p.includeUnaffected,
		trend_value: p.trendValue,
		show_post: false,
		show_change: !summary && p.showChange,
		include_trial_notes: !summary && p.includeTrialNotes,
		include_overview: summary && p.includeOverview,
		include_charts: summary && p.includeCharts && scope.kind === 'range',
		include_method: summary && p.includeMethod,
		include_best: summary && p.includeBest,
		include_percent_unaffected: p.includePercent && p.includeUnaffected,
		summary_text: summaryText.trim(),
		recommendation: audience === 'progress' ? recommendation.trim() : '',
		timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
	}
}
