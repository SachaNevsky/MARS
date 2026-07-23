import { useMemo, useState, useRef } from 'react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { IconBack, IconChevron, IconChevronLeft } from '@/shared/components/ui/icons'
import { usePatientAnalyses } from '@/features/analyses/api'
import { useVisits } from '@/features/visits/api'
import { actionName } from '@/features/visits/actions'
import { MEASURES, METRICS, metricValue } from '@/features/visits/metrics'
import { Button } from '@/shared/components/ui/Button'
import { IconCancel, IconSettings } from '@/shared/components/ui/icons'
import { formatDate } from '@/shared/format'
import type { Analysis, Visit } from '@/types/models'

const HAND_COLOUR: Record<string, string> = {
  left: '#16a34a',
  right: '#7e22ce',
}

/** How the x axis is built from a patient's analyses. */
type XMode = 'visit' | 'analysis'
/** How several analyses of the same action collapse into one visit point. */
type Aggregate = 'mean' | 'max'

interface ChartPoint {
  x: string
  left: number | null
  right: number | null
}

function aggregateValues(values: number[], how: Aggregate): number | null {
  if (values.length === 0) return null
  if (how === 'max') return Math.max(...values)
  return values.reduce((sum, v) => sum + v, 0) / values.length
}

function buildPoints(
  analyses: Analysis[],
  visits: Visit[],
  measureKey: (typeof MEASURES)[number]['key'],
  metricId: string,
  xMode: XMode,
  aggregate: Aggregate,
): ChartPoint[] {
  const valueOf = (analysis: Analysis): number | null => {
    const rows = analysis.result?.kinematics_json
    if (!rows || rows.length === 0) return null
    return metricValue(rows, measureKey, metricId)
  }

  if (xMode === 'analysis') {
    // Each analysis is its own point. Left and right land on different x
    // values, so each series has gaps; the lines connect across them.
    return analyses
      .slice()
      .sort((a, b) => a.created_at.localeCompare(b.created_at))
      .map((analysis) => {
        const value = valueOf(analysis)
        return {
          x: formatDate(analysis.created_at),
          left: analysis.hand === 'left' ? value : null,
          right: analysis.hand === 'right' ? value : null,
        }
      })
  }

  const visitDate = new Map(visits.map((v) => [v.id, v.date]))
  const byVisit = new Map<string, Analysis[]>()
  for (const analysis of analyses) {
    const existing = byVisit.get(analysis.visit_id) ?? []
    existing.push(analysis)
    byVisit.set(analysis.visit_id, existing)
  }

  return [...byVisit.entries()]
    .sort(([a], [b]) =>
      (visitDate.get(a) ?? '').localeCompare(visitDate.get(b) ?? ''),
    )
    .map(([visitId, group]) => {
      const forHand = (hand: string) =>
        aggregateValues(
          group
            .filter((a) => a.hand === hand)
            .map(valueOf)
            .filter((v): v is number => v !== null),
          aggregate,
        )

      return {
        x: formatDate(visitDate.get(visitId) ?? ''),
        left: forHand('left'),
        right: forHand('right'),
      }
    })
}

export function ProgressCharts({ patientId }: { patientId: string }) {
  const analysesQuery = usePatientAnalyses(patientId)
  const visitsQuery = useVisits(patientId)

  const [settingsOpen, setSettingsOpen] = useState(false)
  const [metricId, setMetricId] = useState(METRICS[0].id)
  const [measureKey, setMeasureKey] = useState(MEASURES[0].key)
  const [xMode, setXMode] = useState<XMode>('visit')
  const [aggregate, setAggregate] = useState<Aggregate>('mean')
  const [hands, setHands] = useState<string[]>(['left', 'right'])
  const [hiddenActions, setHiddenActions] = useState<string[]>([])
  const stripRef = useRef<HTMLDivElement>(null)

  const scrollByCard = (direction: -1 | 1) => {
    const strip = stripRef.current
    if (!strip) return
    const card = strip.firstElementChild as HTMLElement | null
    const step = card ? card.offsetWidth + 16 : strip.clientWidth
    strip.scrollBy({ left: direction * step, behavior: 'smooth' })
  }

  const metric = METRICS.find((m) => m.id === metricId)
  const axisLabel = metric?.unit === '°' ? 'Degrees' : (metric?.unit ?? '')

  const completed = useMemo(
    () =>
      (analysesQuery.data ?? []).filter(
        (a) => a.status === 'complete' && a.result,
      ),
    [analysesQuery.data],
  )

  const actions = useMemo(
    () => [...new Set(completed.map((a) => a.action))].sort(),
    [completed],
  )

  const visibleActions = actions.filter((a) => !hiddenActions.includes(a))

  const toggle = (list: string[], value: string): string[] =>
    list.includes(value) ? list.filter((v) => v !== value) : [...list, value]

  if (analysesQuery.isLoading) {
    return <p className="text-base text-gray-500">Loading results...</p>
  }
  if (completed.length === 0) {
    return (
      <p className="rounded-lg border border-dashed border-gray-300 p-6 text-center text-base text-gray-400">
        No completed analyses yet.
      </p>
    )
  }

  return (
    <div className="relative">
      <div className="mb-3 flex items-center justify-between gap-3">
        <p className="text-base text-gray-500">
          {METRICS.find((m) => m.id === metricId)?.label} ·{' '}
          {MEASURES.find((m) => m.key === measureKey)?.label}
        </p>
        <Button
          variant="secondary"
          icon={settingsOpen ? <IconCancel /> : <IconSettings />}
          onClick={() => setSettingsOpen((s) => !s)}
        >
          {settingsOpen ? 'Close' : 'Chart options'}
        </Button>
      </div>

      {/* Horizontal strip: three charts on large screens, one on mobile,
          with the next peeking to show there is more. */}
      <div
        ref={stripRef}
        className="flex snap-x snap-mandatory gap-4 overflow-x-auto pb-4"
      >
        {visibleActions.map((action) => {
          const points = buildPoints(
            completed.filter((a) => a.action === action),
            visitsQuery.data ?? [],
            measureKey,
            metricId,
            xMode,
            aggregate,
          )

          return (
            <div
              key={action}
              className="w-[85%] shrink-0 snap-start rounded-lg border border-gray-200 bg-white p-3 lg:w-[31%]"
            >
              <h3 className="mb-2 truncate text-base font-medium text-gray-900">
                {actionName(action)}
              </h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={points}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                    <XAxis dataKey="x" tick={{ fontSize: 12 }} />
                    <YAxis
                      tick={{ fontSize: 12 }}
                      width={36}
                      label={{
                        value: axisLabel,
                        angle: -90,
                        position: 'insideLeft',
                        dx: 0,
                        style: { fontSize: 12, textAnchor: 'middle' },
                      }}
                    />
                    <Tooltip
                      formatter={(value) =>
                        typeof value === 'number' ? value.toFixed(2) : value
                      }
                    />
                    <Legend />
                    {hands.includes('left') && (
                      <Line
                        type="monotone"
                        dataKey="left"
                        name="Left"
                        stroke={HAND_COLOUR.left}
                        strokeWidth={2}
                        connectNulls
                      />
                    )}
                    {hands.includes('right') && (
                      <Line
                        type="monotone"
                        dataKey="right"
                        name="Right"
                        stroke={HAND_COLOUR.right}
                        strokeWidth={2}
                        connectNulls
                      />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )
        })}
      </div>

      {visibleActions.length > 1 && (
        <div className="flex justify-between">
          <Button
            variant="secondary"
            onClick={() => scrollByCard(-1)}
            aria-label="Previous chart"
            className="py-1"
          >
            <IconChevronLeft />
          </Button>
          <Button
            variant="secondary"
            onClick={() => scrollByCard(1)}
            aria-label="Next chart"
            className="py-1"
          >
            <IconChevron />
          </Button>
        </div>
      )}

      {settingsOpen && (
        <ChartSettings
          metricId={metricId}
          setMetricId={setMetricId}
          measureKey={measureKey}
          setMeasureKey={setMeasureKey}
          xMode={xMode}
          setXMode={setXMode}
          aggregate={aggregate}
          setAggregate={setAggregate}
          hands={hands}
          onToggleHand={(hand) => setHands((h) => toggle(h, hand))}
          actions={actions}
          hiddenActions={hiddenActions}
          onToggleAction={(action) =>
            setHiddenActions((h) => toggle(h, action))
          }
        />
      )}
    </div>
  )
}

function ChartSettings({
  metricId,
  setMetricId,
  measureKey,
  setMeasureKey,
  xMode,
  setXMode,
  aggregate,
  setAggregate,
  hands,
  onToggleHand,
  actions,
  hiddenActions,
  onToggleAction,
}: {
  metricId: string
  setMetricId: (v: string) => void
  measureKey: (typeof MEASURES)[number]['key']
  setMeasureKey: (v: (typeof MEASURES)[number]['key']) => void
  xMode: XMode
  setXMode: (v: XMode) => void
  aggregate: Aggregate
  setAggregate: (v: Aggregate) => void
  hands: string[]
  onToggleHand: (hand: string) => void
  actions: string[]
  hiddenActions: string[]
  onToggleAction: (action: string) => void
}) {
  const selectClass =
    'w-full rounded border border-gray-300 px-3 py-2 text-base'

  return (
    // Sits in the page margin on large screens; inline above the charts on
    // smaller ones, where there is no margin to use.
    <div className="mt-4 space-y-4 rounded-lg border border-gray-200 bg-white p-4 xl:absolute xl:left-full xl:top-0 xl:mt-0 xl:w-60 xl:shadow-lg">
      <label className="block text-base">
        <span className="mb-1 block font-medium text-gray-700">Metric</span>
        <select
          value={metricId}
          onChange={(e) => setMetricId(e.target.value)}
          className={selectClass}
        >
          {METRICS.map((m) => (
            <option key={m.id} value={m.id}>
              {m.label}
            </option>
          ))}
        </select>
      </label>

      <label className="block text-base">
        <span className="mb-1 block font-medium text-gray-700">Measure</span>
        <select
          value={measureKey}
          onChange={(e) =>
            setMeasureKey(e.target.value as (typeof MEASURES)[number]['key'])
          }
          className={selectClass}
        >
          {MEASURES.map((m) => (
            <option key={m.key} value={m.key}>
              {m.label}
            </option>
          ))}
        </select>
      </label>

      <label className="block text-base">
        <span className="mb-1 block font-medium text-gray-700">X axis</span>
        <select
          value={xMode}
          onChange={(e) => setXMode(e.target.value as XMode)}
          className={selectClass}
        >
          <option value="visit">Per visit</option>
          <option value="analysis">Per analysis</option>
        </select>
      </label>

      {xMode === 'visit' && (
        <label className="block text-base">
          <span className="mb-1 block font-medium text-gray-700">
            Combine repeats by
          </span>
          <select
            value={aggregate}
            onChange={(e) => setAggregate(e.target.value as Aggregate)}
            className={selectClass}
          >
            <option value="mean">Average</option>
            <option value="max">Highest</option>
          </select>
        </label>
      )}

      <fieldset className="space-y-1">
        <legend className="mb-1 text-base font-medium text-gray-700">
          Hands
        </legend>
        {['left', 'right'].map((hand) => (
          <label key={hand} className="flex items-center gap-2 text-base">
            <input
              type="checkbox"
              checked={hands.includes(hand)}
              onChange={() => onToggleHand(hand)}
              className="h-4 w-4"
            />
            <span className="capitalize text-gray-700">{hand}</span>
          </label>
        ))}
      </fieldset>

      <fieldset className="space-y-1">
        <legend className="mb-1 text-base font-medium text-gray-700">
          Actions
        </legend>
        {actions.map((action) => (
          <label key={action} className="flex items-center gap-2 text-base">
            <input
              type="checkbox"
              checked={!hiddenActions.includes(action)}
              onChange={() => onToggleAction(action)}
              className="h-4 w-4"
            />
            <span className="text-gray-700">{actionName(action)}</span>
          </label>
        ))}
      </fieldset>
    </div>
  )
}
