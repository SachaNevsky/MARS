// frontend/src/features/visits/metrics.ts

import type { AnalysisSummary } from '@/types/models'

export const DEGREES = '\u00b0'

export interface RangeRow {
	label: string
	minKey: string
	maxKey: string
	romKey: string
}

export const RANGE_ROWS: RangeRow[] = [
	{
		label: 'Shoulder RoM',
		minKey: 'shoulder flexion min deg',
		maxKey: 'shoulder flexion max deg',
		romKey: 'shoulder flexion rom deg',
	},
	{
		label: 'Shoulder abduction',
		minKey: 'shoulder abduction min deg',
		maxKey: 'shoulder abduction max deg',
		romKey: 'shoulder abduction rom deg',
	},
	{
		label: 'Elbow flexion',
		minKey: 'elbow flexion min deg',
		maxKey: 'elbow flexion max deg',
		romKey: 'elbow flexion rom deg',
	},
]

export interface SummaryField {
	key: string
	label: string
	unit?: string
}

export const SMOOTHNESS_FIELDS: SummaryField[] = [
	{ key: 'wrist movement units', label: 'Wrist movement units' },
	{
		key: 'wrist acc zero crossings',
		label: 'Wrist acceleration zero crossings',
	},
	{ key: 'elbow movement units', label: 'Elbow movement units' },
	{
		key: 'elbow angular acc zero crossings',
		label: 'Elbow angular acceleration zero crossings',
	},
]

export const COMPENSATION_FIELDS: SummaryField[] = [
	{ key: 'trunk max displacement norm', label: 'Max linear displacement' },
	{ key: 'trunk linear movement units', label: 'Linear movement units' },
	{
		key: 'trunk max angular displacement deg',
		label: 'Max angular displacement',
		unit: DEGREES,
	},
	{ key: 'trunk angular rom deg', label: 'Angular range', unit: DEGREES },
	{ key: 'trunk angular movement units', label: 'Angular movement units' },
]

/** The single headline metric shown per column in the simplified summary view. */
export const SIMPLE_FIELDS = {
	range: {
		key: 'shoulder flexion max deg',
		label: 'Max Shoulder RoM',
		unit: DEGREES,
	},
	smoothness: { key: 'elbow movement units', label: 'Elbow movement units' },
	compensation: {
		key: 'trunk max angular displacement deg',
		label: 'Max angular displacement',
		unit: DEGREES,
	},
} satisfies Record<string, SummaryField>

export const CHART_SERIES: SummaryField[] = [
	...RANGE_ROWS.map((r) => ({
		key: r.romKey,
		label: `${r.label} range`,
		unit: DEGREES,
	})),
	...SMOOTHNESS_FIELDS,
	...COMPENSATION_FIELDS,
]

export function summaryValue(
	summary: AnalysisSummary | null | undefined,
	key: string,
): number | null {
	const value = summary?.[key]
	return typeof value === 'number' && Number.isFinite(value) ? value : null
}

export function formatValue(value: number | null, unit?: string): string {
	if (value === null) return '-'
	return `${value.toFixed(2)}${unit ?? ''}`
}