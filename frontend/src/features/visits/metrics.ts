import type { KinematicsRow } from '@/types/models'

export interface Measure {
  /** Key as produced by the pipeline. */
  key: keyof KinematicsRow
  label: string
}

// The phase columns are indices, not measurements, so they are not shown.
// They remain in the stored kinematics.
export const MEASURES: Measure[] = [
  { key: 'shoulder elevation', label: 'Shoulder elevation' },
  {
    key: 'shoulder plane of elevation',
    label: 'Shoulder plane of elevation',
  },
  {
    key: 'shoulder flex sagittal proj',
    label: 'Shoulder flexion (sagittal)',
  },
  {
    key: 'shoulder abd frontal proj',
    label: 'Shoulder abduction (frontal)',
  },
  {
    key: 'shoulder rot transverse proj',
    label: 'Shoulder rotation (transverse)',
  },
  { key: 'elbow flex-ext', label: 'Elbow flexion/extension' },
  { key: 'trunk displacement norm', label: 'Trunk displacement' },
  { key: 'elbow velocity norm', label: 'Elbow velocity' },
  { key: 'wrist velocity norm', label: 'Wrist velocity' },
]

export interface MetricDefinition {
  id: string
  label: string
  compute: (values: number[]) => number | null
  unit?: string
  optional?: boolean
}

function series(rows: KinematicsRow[], measure: Measure): number[] {
  return rows
    .map((row) => Number(row[measure.key]))
    .filter((v) => Number.isFinite(v))
}

/** Peak-to-peak excursion: the span the measure covers over the movement. */
export function computeRange(values: number[]): number | null {
  if (values.length === 0) return null
  return Math.max(...values) - Math.min(...values)
}

export function computeSmoothness(values: number[]): number | null {
  return computeRange(values)
}

export function computeCompensation(values: number[]): number | null {
  return computeRange(values)
}

export const METRICS: MetricDefinition[] = [
  { id: 'range', label: 'Range', compute: computeRange, unit: '°' },
  {
    id: 'smoothness',
    label: 'Smoothness',
    compute: computeSmoothness,
    unit: '°',
  },
  {
    id: 'compensation',
    label: 'Compensation',
    compute: computeCompensation,
    unit: '°',
    optional: true,
  },
]

export interface MetricRow {
  id: string
  label: string
  unit: string
  values: (number | null)[]
}

export function computeMetrics(rows: KinematicsRow[]): MetricRow[] {
  const columns = MEASURES.map((measure) => series(rows, measure))

  return METRICS.map((metric) => ({
    id: metric.id,
    label: metric.label,
    unit: metric.unit ?? '',
    values: columns.map((values) => metric.compute(values)),
  })).filter((row, index) => {
    const definition = METRICS[index]
    // Drop an optional metric entirely when nothing could be computed.
    return !definition.optional || row.values.some((v) => v !== null)
  })
}

/** One metric value for one measure, or null when it cannot be computed. */
export function metricValue(
  rows: KinematicsRow[],
  measureKey: keyof KinematicsRow,
  metricId: string,
): number | null {
  const definition = METRICS.find((m) => m.id === metricId)
  const measure = MEASURES.find((m) => m.key === measureKey)
  if (!definition || !measure) return null
  return definition.compute(series(rows, measure))
}