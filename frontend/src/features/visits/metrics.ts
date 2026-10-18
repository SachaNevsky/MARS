// frontend/src/features/visits/metrics.ts

import type { AnalysisSummary } from '@/types/models'

export const DEGREES = '\u00b0'

export interface MetricHelp {
	what: string
	read: string
}

export function helpLines(help: MetricHelp): string[] {
	return [help.what, help.read]
}

export interface RangeRow {
	label: string
	minKey: string
	maxKey: string
	romKey: string
	help: { min: MetricHelp; max: MetricHelp; range: MetricHelp }
}

export const SHOULDER_FLEXION_RANGE: RangeRow = {
	label: 'Shoulder flexion',
	minKey: 'shoulder flexion min deg',
	maxKey: 'shoulder flexion max deg',
	romKey: 'shoulder flexion rom deg',
	help: {
		min: {
			what: 'Minimum sagittal-plane shoulder angle; negative values are extension.',
			read: 'Lower means more shoulder extension was reached.',
		},
		max: {
			what: 'Peak sagittal-plane shoulder flexion angle.',
			read: 'Higher means more shoulder flexion was reached.',
		},
		range: {
			what: 'Maximum minus minimum sagittal-plane shoulder flexion/extension angle over the trial.',
			read: 'Higher is better: greater sagittal shoulder excursion.',
		},
	},
}

export const SHOULDER_ABDUCTION_RANGE: RangeRow = {
	label: 'Shoulder abduction',
	minKey: 'shoulder abduction min deg',
	maxKey: 'shoulder abduction max deg',
	romKey: 'shoulder abduction rom deg',
	help: {
		min: {
			what: 'Minimum frontal-plane shoulder angle; negative values are adduction past neutral.',
			read: 'Lower means more shoulder adduction was reached.',
		},
		max: {
			what: 'Peak frontal-plane shoulder abduction angle.',
			read: 'Higher means more shoulder abduction was reached.',
		},
		range: {
			what: 'Maximum minus minimum frontal-plane shoulder abduction/adduction angle over the trial.',
			read: 'Higher is better: greater frontal-plane shoulder excursion.',
		},
	},
}

export const ELBOW_FLEXION_RANGE: RangeRow = {
	label: 'Elbow flexion',
	minKey: 'elbow flexion min deg',
	maxKey: 'elbow flexion max deg',
	romKey: 'elbow flexion rom deg',
	help: {
		min: {
			what: 'Minimum elbow flexion angle; 0 is full extension.',
			read: 'Lower means the elbow came closer to full extension.',
		},
		max: {
			what: 'Peak elbow flexion angle.',
			read: 'Higher means more elbow flexion was reached.',
		},
		range: {
			what: 'Maximum minus minimum elbow flexion/extension angle over the trial.',
			read: 'Higher is better: greater elbow excursion.',
		},
	},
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
	help?: MetricHelp
}

const WRIST_MOVEMENT_UNITS: SummaryField = {
	key: 'wrist movement units',
	label: 'Wrist movement units',
	better: 'lower',
	help: {
		what: 'Number of wrist speed peaks above threshold, at least 150 ms apart, across the trial.',
		read: 'Lower is better: fewer sub-movements, so a smoother, less fragmented reach.',
	},
}
const WRIST_ZERO_CROSSINGS: SummaryField = {
	key: 'wrist acc zero crossings',
	label: 'Wrist acceleration zero crossings',
	better: 'lower',
	help: {
		what: 'Number of sign changes in wrist acceleration across the trial.',
		read: 'Lower is better: fewer corrective accelerations.',
	},
}
const WRIST_SPARC: SummaryField = {
	key: 'wrist sparc',
	label: 'Wrist smoothness (SPARC)',
	better: 'higher',
	help: {
		what: 'Spectral arc length (SPARC) of the wrist speed profile.',
		read: 'Closer to 0 is better: more negative means a less smooth movement.',
	},
}
const ELBOW_MOVEMENT_UNITS: SummaryField = {
	key: 'elbow movement units',
	label: 'Elbow movement units',
	better: 'lower',
	help: {
		what: 'Number of elbow angular speed peaks above threshold, at least 150 ms apart.',
		read: 'Lower is better: fewer sub-movements at the elbow.',
	},
}
const ELBOW_ZERO_CROSSINGS: SummaryField = {
	key: 'elbow angular acc zero crossings',
	label: 'Elbow angular acceleration zero crossings',
	better: 'lower',
	help: {
		what: 'Number of sign changes in elbow angular acceleration across the trial.',
		read: 'Lower is better: fewer corrective accelerations at the elbow.',
	},
}
const TRUNK_MAX_DISPLACEMENT: SummaryField = {
	key: 'trunk max displacement norm',
	label: 'Max linear displacement',
	better: 'lower',
	help: {
		what: 'Peak linear displacement of the upper trunk from its start position, normalised to trunk length.',
		read: 'Lower is better: 0.1 is 10% of trunk length; higher means more trunk compensation.',
	},
}
const TRUNK_LINEAR_MOVEMENT_UNITS: SummaryField = {
	key: 'trunk linear movement units',
	label: 'Linear movement units',
	better: 'lower',
	help: {
		what: 'Number of trunk linear speed peaks above threshold across the trial.',
		read: 'Lower is better: fewer separate trunk movements, so less trunk recruitment.',
	},
}
const TRUNK_MAX_INCLINATION_CHANGE: SummaryField = {
	key: 'trunk max angular displacement deg',
	label: 'Maximum trunk inclination change',
	unit: DEGREES,
	better: 'lower',
	help: {
		what: 'Largest absolute change in trunk inclination from the starting trunk orientation.',
		read: 'Lower is better: larger values mean more trunk compensation.',
	},
}
const TRUNK_ANGULAR_RANGE: SummaryField = {
	key: 'trunk angular rom deg',
	label: 'Angular range',
	unit: DEGREES,
	better: 'lower',
	help: {
		what: 'Maximum minus minimum trunk inclination angle over the trial.',
		read: 'Lower is better: a stable trunk shows little angular excursion.',
	},
}
const TRUNK_ANGULAR_MOVEMENT_UNITS: SummaryField = {
	key: 'trunk angular movement units',
	label: 'Angular movement units',
	better: 'lower',
	help: {
		what: 'Number of trunk angular speed peaks above threshold across the trial.',
		read: 'Lower is better: fewer repeated trunk flexion or side-flexion movements.',
	},
}
const TRUNK_ANGULAR_SPARC: SummaryField = {
	key: 'trunk angular sparc',
	label: 'Angular smoothness (SPARC)',
	help: {
		what: 'Spectral arc length (SPARC) of the trunk angular speed profile.',
		read: 'Closer to 0 is smoother; unreliable when trunk movement is minimal.',
	},
}
const PEAK_ELBOW_ANGULAR_VELOCITY: SummaryField = {
	key: 'peak elbow angular velocity deg_s',
	label: 'Peak elbow angular velocity',
	unit: `${DEGREES}/s`,
	better: 'higher',
	help: {
		what: 'Maximum absolute elbow flexion/extension angular velocity across the trial.',
		read: 'Higher is better: faster peak elbow rotation, usually a more efficient movement.',
	},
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

export type MetricGroup = 'range' | 'smoothness' | 'compensation'

export interface MetricGroupInfo {
	title: string
	unit?: string
	help: MetricHelp
}

export const METRIC_GROUPS: Record<MetricGroup, MetricGroupInfo> = {
	range: {
		title: 'Range of motion',
		unit: DEGREES,
		help: {
			what: 'Active joint angular excursion during the task, in degrees.',
			read: 'Larger excursions mean more active ROM was used for the task.',
		},
	},
	smoothness: {
		title: 'Smoothness',
		help: {
			what: 'Movement quality from the fragmentation of the speed profile.',
			read: 'Fewer sub-movements mean smoother, better-controlled movement.',
		},
	},
	compensation: {
		title: 'Compensation',
		unit: DEGREES,
		help: {
			what: 'Trunk involvement during the task, as change in trunk inclination.',
			read: 'Less trunk movement means less compensatory strategy.',
		},
	},
}

export interface MetricSection {
	group: MetricGroup
	fields: SummaryField[]
}

export function rangeField(row: RangeRow): SummaryField {
	return {
		key: row.romKey,
		label: `${row.label} range`,
		unit: DEGREES,
		better: 'higher',
		help: row.help.range,
	}
}

export function rangeMinField(row: RangeRow): SummaryField {
	return {
		key: row.minKey,
		label: `${row.label} min`,
		unit: DEGREES,
		help: row.help.min,
	}
}

export function rangeMaxField(row: RangeRow): SummaryField {
	return {
		key: row.maxKey,
		label: `${row.label} max`,
		unit: DEGREES,
		help: row.help.max,
	}
}

export const FUNCTIONAL_TASK_METRICS: MetricSection[] = [
	{ group: 'range', fields: RANGE_ROWS.map(rangeField) },
	{ group: 'smoothness', fields: [WRIST_MOVEMENT_UNITS] },
	{ group: 'compensation', fields: [TRUNK_MAX_INCLINATION_CHANGE] },
]

type JointEnd = 'max' | 'min'

function rangeOfMotionTask(row: RangeRow, end: JointEnd): MetricSection[] {
	const field: SummaryField =
		end === 'max'
			? { ...rangeMaxField(row), better: 'higher' }
			: { ...rangeMinField(row), better: 'lower' }
	return [{ group: 'range', fields: [field] }]
}

const ACTION_METRICS: Record<string, MetricSection[]> = {
	shoulder_flexion: rangeOfMotionTask(SHOULDER_FLEXION_RANGE, 'max'),
	shoulder_extension: rangeOfMotionTask(SHOULDER_FLEXION_RANGE, 'min'),
	shoulder_abduction: rangeOfMotionTask(SHOULDER_ABDUCTION_RANGE, 'max'),
	elbow_flexion: rangeOfMotionTask(ELBOW_FLEXION_RANGE, 'max'),
	elbow_extension: rangeOfMotionTask(ELBOW_FLEXION_RANGE, 'min'),
}

export function metricsForAction(action: string): MetricSection[] {
	return ACTION_METRICS[action] ?? FUNCTIONAL_TASK_METRICS
}

export function chartSeriesFor(sections: MetricSection[]): SummaryField[] {
	return sections.flatMap((section) => section.fields)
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