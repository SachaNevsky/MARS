import type { AnalysisSummary } from '@/types/models'

// All metrics are computed by the analysis script on the raw signal, before
// phase-normalisation, so nothing is recomputed here: this module only names
// and groups the values for display.

export interface RangeRow {
  label: string
  minKey: string
  maxKey: string
  romKey: string
}

export const RANGE_ROWS: RangeRow[] = [
  {
    label: 'Shoulder flexion',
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
    unit: '°',
  },
  { key: 'trunk angular rom deg', label: 'Angular range', unit: '°' },
  { key: 'trunk angular movement units', label: 'Angular movement units' },
]

// Detection thresholds are algorithm parameters, not patient measurements,
// so they are deliberately not shown: 'trunk linear mu threshold' and
// 'trunk angular mu threshold deg_s'.

/** Every value that can be plotted over time, in display order. */
export const CHART_SERIES: SummaryField[] = [
  ...RANGE_ROWS.map((r) => ({
    key: r.romKey,
    label: `${r.label} range`,
    unit: '°',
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
