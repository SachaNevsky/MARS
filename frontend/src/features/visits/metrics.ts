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
			what: 'The furthest back the arm went (negative means behind the body).',
			read: 'Lower means the arm reached further back.',
		},
		max: {
			what: 'The furthest forward and up the arm went.',
			read: 'Higher means the arm was raised further forward.',
		},
		range: {
			what: 'How far the arm moved forwards and backwards in total.',
			read: 'Higher is better: a larger forward and backward movement at the shoulder.',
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
			what: 'The closest the arm came to the side of the body.',
			read: 'Lower means the arm came closer to, or across, the body.',
		},
		max: {
			what: 'The furthest the arm moved out to the side.',
			read: 'Higher means the arm was raised further out to the side.',
		},
		range: {
			what: 'How far the arm moved out to the side and back in total.',
			read: 'Higher is better: a larger sideways movement at the shoulder.',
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
			what: 'The straightest the elbow got.',
			read: 'Lower means the elbow straightened more (0 is fully straight).',
		},
		max: {
			what: 'The most the elbow bent.',
			read: 'Higher means the elbow bent more.',
		},
		range: {
			what: 'How much the elbow bent and straightened in total.',
			read: 'Higher is better: a larger elbow movement.',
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
		what: 'The number of separate speed-ups and slow-downs of the hand.',
		read: 'Lower is better: a smooth reach has only one or two.',
	},
}
const WRIST_ZERO_CROSSINGS: SummaryField = {
	key: 'wrist acc zero crossings',
	label: 'Wrist acceleration zero crossings',
	better: 'lower',
	help: {
		what: 'How often the hand switched between speeding up and slowing down.',
		read: 'Lower is better: fewer switches means a steadier movement.',
	},
}
const WRIST_SPARC: SummaryField = {
	key: 'wrist sparc',
	label: 'Wrist smoothness (SPARC)',
	better: 'higher',
	help: {
		what: 'An overall smoothness score for the hand\'s movement.',
		read: 'Closer to 0 is better: more negative means less smooth.',
	},
}
const ELBOW_MOVEMENT_UNITS: SummaryField = {
	key: 'elbow movement units',
	label: 'Elbow movement units',
	better: 'lower',
	help: {
		what: 'The number of separate speed-ups and slow-downs at the elbow.',
		read: 'Lower is better: fewer means a smoother elbow movement.',
	},
}
const ELBOW_ZERO_CROSSINGS: SummaryField = {
	key: 'elbow angular acc zero crossings',
	label: 'Elbow angular acceleration zero crossings',
	better: 'lower',
	help: {
		what: 'How often the elbow switched between speeding up and slowing down.',
		read: 'Lower is better: fewer switches means a steadier movement.',
	},
}
const TRUNK_MAX_DISPLACEMENT: SummaryField = {
	key: 'trunk max displacement norm',
	label: 'Max linear displacement',
	better: 'lower',
	help: {
		what: 'The furthest the upper body moved from where it started, relative to its length.',
		read: 'Lower is better: 0.1 means it moved a tenth of the upper body\'s length.',
	},
}
const TRUNK_LINEAR_MOVEMENT_UNITS: SummaryField = {
	key: 'trunk linear movement units',
	label: 'Linear movement units',
	better: 'lower',
	help: {
		what: 'The number of separate movements of the upper body.',
		read: 'Lower is better: more means the upper body kept joining in.',
	},
}
const TRUNK_MAX_INCLINATION_CHANGE: SummaryField = {
	key: 'trunk max angular displacement deg',
	label: 'Maximum trunk inclination change',
	unit: DEGREES,
	better: 'lower',
	help: {
		what: 'The most the upper body leaned away from its starting position, in degrees.',
		read: 'Lower is better: more lean means more compensation.',
	},
}
const TRUNK_ANGULAR_RANGE: SummaryField = {
	key: 'trunk angular rom deg',
	label: 'Angular range',
	unit: DEGREES,
	better: 'lower',
	help: {
		what: 'The total range of upper body lean during the task, in degrees.',
		read: 'Lower is better: a still upper body is ideal.',
	},
}
const TRUNK_ANGULAR_MOVEMENT_UNITS: SummaryField = {
	key: 'trunk angular movement units',
	label: 'Angular movement units',
	better: 'lower',
	help: {
		what: 'The number of separate leaning movements of the upper body.',
		read: 'Lower is better: more means repeated leaning.',
	},
}
const TRUNK_ANGULAR_SPARC: SummaryField = {
	key: 'trunk angular sparc',
	label: 'Angular smoothness (SPARC)',
	help: {
		what: 'A smoothness score for the upper body\'s leaning.',
		read: 'Closer to 0 is smoother, but it means little if the upper body barely moved.',
	},
}
const PEAK_ELBOW_ANGULAR_VELOCITY: SummaryField = {
	key: 'peak elbow angular velocity deg_s',
	label: 'Peak elbow angular velocity',
	unit: `${DEGREES}/s`,
	better: 'higher',
	help: {
		what: 'The fastest the elbow bent or straightened, in degrees per second.',
		read: 'Higher is better: faster usually means the movement was easier.',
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

export type FieldGroup = 'smoothness' | 'compensation' | 'speed'

export const FIELD_GROUPS: FieldGroup[] = ['smoothness', 'compensation', 'speed']

export const RANGE_HELP: MetricHelp = {
	what: 'How far each joint moved during the task, in degrees.',
	read: 'Larger ranges mean the joint moved more freely.',
}

export const GROUP_HELP: Record<FieldGroup, MetricHelp> = {
	smoothness: {
		what: 'How smooth and continuous the movement was.',
		read: 'Fewer stops and starts means a smoother, more controlled movement.',
	},
	compensation: {
		what: 'How much the upper body moved to help the arm.',
		read: 'Less upper body movement means the arm did more of the work itself.',
	},
	speed: {
		what: 'How fast the arm moved.',
		read: 'Faster usually means the movement was easier.',
	},
}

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