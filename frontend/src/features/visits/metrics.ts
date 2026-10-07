// frontend/src/features/visits/metrics.ts

import type { AnalysisSummary } from '@/types/models'

export const DEGREES = '\u00b0'

export interface RangeRow {
	label: string
	minKey: string
	maxKey: string
	romKey: string
}

export const SHOULDER_FLEXION_RANGE: RangeRow = {
	label: 'Shoulder flexion',
	minKey: 'shoulder flexion min deg',
	maxKey: 'shoulder flexion max deg',
	romKey: 'shoulder flexion rom deg',
}

export const SHOULDER_ABDUCTION_RANGE: RangeRow = {
	label: 'Shoulder abduction',
	minKey: 'shoulder abduction min deg',
	maxKey: 'shoulder abduction max deg',
	romKey: 'shoulder abduction rom deg',
}

export const ELBOW_FLEXION_RANGE: RangeRow = {
	label: 'Elbow flexion',
	minKey: 'elbow flexion min deg',
	maxKey: 'elbow flexion max deg',
	romKey: 'elbow flexion rom deg',
}

export const RANGE_ROWS: RangeRow[] = [
	SHOULDER_FLEXION_RANGE,
	SHOULDER_ABDUCTION_RANGE,
	ELBOW_FLEXION_RANGE,
]

export type Better = 'higher' | 'lower'

export interface SummaryField {
	key: string
	label: string
	unit?: string
	better?: Better
}

const WRIST_MOVEMENT_UNITS: SummaryField = {
	key: 'wrist movement units',
	label: 'Wrist movement units',
	better: 'lower',
}
const WRIST_ZERO_CROSSINGS: SummaryField = {
	key: 'wrist acc zero crossings',
	label: 'Wrist acceleration zero crossings',
	better: 'lower',
}
const WRIST_SPARC: SummaryField = {
	key: 'wrist sparc',
	label: 'Wrist smoothness (SPARC)',
	better: 'higher',
}
const ELBOW_MOVEMENT_UNITS: SummaryField = {
	key: 'elbow movement units',
	label: 'Elbow movement units',
	better: 'lower',
}
const ELBOW_ZERO_CROSSINGS: SummaryField = {
	key: 'elbow angular acc zero crossings',
	label: 'Elbow angular acceleration zero crossings',
	better: 'lower',
}
const TRUNK_MAX_DISPLACEMENT: SummaryField = {
	key: 'trunk max displacement norm',
	label: 'Max linear displacement',
	better: 'lower',
}
const TRUNK_LINEAR_MOVEMENT_UNITS: SummaryField = {
	key: 'trunk linear movement units',
	label: 'Linear movement units',
	better: 'lower',
}
const TRUNK_MAX_INCLINATION_CHANGE: SummaryField = {
	key: 'trunk max angular displacement deg',
	label: 'Maximum trunk inclination change',
	unit: DEGREES,
	better: 'lower',
}
const TRUNK_ANGULAR_RANGE: SummaryField = {
	key: 'trunk angular rom deg',
	label: 'Angular range',
	unit: DEGREES,
	better: 'lower',
}
const TRUNK_ANGULAR_MOVEMENT_UNITS: SummaryField = {
	key: 'trunk angular movement units',
	label: 'Angular movement units',
	better: 'lower',
}
const TRUNK_ANGULAR_SPARC: SummaryField = {
	key: 'trunk angular sparc',
	label: 'Angular smoothness (SPARC)',
}
const PEAK_ELBOW_ANGULAR_VELOCITY: SummaryField = {
	key: 'peak elbow angular velocity deg_s',
	label: 'Peak elbow angular velocity',
	unit: `${DEGREES}/s`,
	better: 'higher',
}

export const SMOOTHNESS_FIELDS: SummaryField[] = [
	WRIST_MOVEMENT_UNITS,
	WRIST_ZERO_CROSSINGS,
	WRIST_SPARC,
	ELBOW_MOVEMENT_UNITS,
	ELBOW_ZERO_CROSSINGS,
]

export const COMPENSATION_FIELDS: SummaryField[] = [
	TRUNK_MAX_DISPLACEMENT,
	TRUNK_LINEAR_MOVEMENT_UNITS,
	TRUNK_MAX_INCLINATION_CHANGE,
	TRUNK_ANGULAR_RANGE,
	TRUNK_ANGULAR_MOVEMENT_UNITS,
	TRUNK_ANGULAR_SPARC,
]

export const SPEED_FIELDS: SummaryField[] = [PEAK_ELBOW_ANGULAR_VELOCITY]

export type FieldGroup = 'smoothness' | 'compensation' | 'speed'

export const FIELD_GROUPS: FieldGroup[] = ['smoothness', 'compensation', 'speed']

export interface MetricSet {
	ranges: RangeRow[]
	fields: Record<FieldGroup, SummaryField[]>
	simple: Partial<Record<'range' | FieldGroup, SummaryField>>
}

export function rangeField(row: RangeRow): SummaryField {
	return {
		key: row.romKey,
		label: `${row.label} range`,
		unit: DEGREES,
		better: 'higher',
	}
}

export function rangeMinField(row: RangeRow): SummaryField {
	return { key: row.minKey, label: `${row.label} min`, unit: DEGREES }
}

export function rangeMaxField(row: RangeRow): SummaryField {
	return { key: row.maxKey, label: `${row.label} max`, unit: DEGREES }
}

const ALL_METRICS: MetricSet = {
	ranges: RANGE_ROWS,
	fields: {
		smoothness: SMOOTHNESS_FIELDS,
		compensation: COMPENSATION_FIELDS,
		speed: SPEED_FIELDS,
	},
	simple: {
		range: rangeField(SHOULDER_FLEXION_RANGE),
		smoothness: WRIST_MOVEMENT_UNITS,
		compensation: TRUNK_MAX_INCLINATION_CHANGE,
	},
}

function rangeOfMotionTask(row: RangeRow): MetricSet {
	return {
		ranges: [row],
		fields: { smoothness: [], compensation: [], speed: [] },
		simple: { range: rangeField(row) },
	}
}

const ACTION_METRICS: Record<string, MetricSet> = {
	shoulder_flexion: rangeOfMotionTask(SHOULDER_FLEXION_RANGE),
	shoulder_extension: rangeOfMotionTask(SHOULDER_FLEXION_RANGE),
	shoulder_abduction: rangeOfMotionTask(SHOULDER_ABDUCTION_RANGE),
	elbow_flexion: rangeOfMotionTask(ELBOW_FLEXION_RANGE),
	elbow_extension: rangeOfMotionTask(ELBOW_FLEXION_RANGE),
}

export function metricsForAction(action: string): MetricSet {
	return ACTION_METRICS[action] ?? ALL_METRICS
}

export function chartSeriesFor(metrics: MetricSet): SummaryField[] {
	return [
		...metrics.ranges.flatMap((row) => [
			rangeField(row),
			rangeMinField(row),
			rangeMaxField(row),
		]),
		...FIELD_GROUPS.flatMap((group) => metrics.fields[group]),
	]
}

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