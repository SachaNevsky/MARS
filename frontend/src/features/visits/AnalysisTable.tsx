// frontend/src/features/visits/AnalysisTable.tsx

import {
    useEffect,
    useId,
    useLayoutEffect,
    useMemo,
    useRef,
    useState,
    type ReactNode,
} from 'react'
import { useDeleteAnalysis } from '@/features/analyses/api'
import {
    annotationsOf,
    hasAnnotationText,
    PHASE_BADGE,
} from '@/features/analyses/annotations'
import { AnnotationSummary } from '@/features/analyses/AnnotationControls'
import {
    AnalysisVideoPlayer,
    AnnotationEditor,
} from '@/features/analyses/AnalysisPanels'
import { actionName, orderActions } from '@/features/visits/actions'
import {
    formatValue,
    FUNCTIONAL_TASK_METRICS,
    helpLines,
    METRIC_GROUPS,
    metricsForAction,
    RANGE_ROWS,
    summaryValue,
    type MetricGroup,
    type SummaryField,
} from '@/features/visits/metrics'
import { ConfirmButton } from '@/shared/components/ConfirmButton'
import { HelpButton } from '@/shared/components/HelpButton'
import { Button } from '@/shared/components/ui/Button'
import {
    IconCollapse,
    IconEdit,
    IconExpand,
    IconFilter,
    IconKeep,
    IconNotes,
    IconSettings,
    IconSortDown,
    IconMore,
    IconSortUp,
    IconVideo,
} from '@/shared/components/ui/icons'
import type { Analysis, AnalysisPhase } from '@/types/models'
import { ActionOptions } from '@/features/visits/SelectOptions'

type FilterColumn = 'action' | 'hand' | 'phase'
type SortDirection = 1 | -1
type RowPanel = 'video' | 'edit'
type PopoverAlign = 'start' | 'end'

interface SortState {
    key: string
    direction: SortDirection
}

interface SortOption extends SortState {
    label: string
}

interface Position {
    top: number
    left: number
}

const FILTER_COLUMNS: FilterColumn[] = ['action', 'hand', 'phase']

const COLUMN_LABEL: Record<FilterColumn, string> = {
    action: 'Action',
    hand: 'Hand',
    phase: 'Phase',
}

const COLUMN_SORTS: Record<FilterColumn, SortOption[]> = {
    action: [
        { key: 'time', direction: -1, label: 'Newest first' },
        { key: 'time', direction: 1, label: 'Oldest first' },
        { key: 'action', direction: 1, label: 'Action A to Z' },
        { key: 'action', direction: -1, label: 'Action Z to A' },
    ],
    hand: [
        { key: 'hand', direction: 1, label: 'Left first' },
        { key: 'hand', direction: -1, label: 'Right first' },
    ],
    phase: [
        { key: 'phase', direction: 1, label: 'Pre first' },
        { key: 'phase', direction: -1, label: 'Post first' },
    ],
}

const DEFAULT_SORT: SortState = { key: 'time', direction: -1 }

const NO_FILTERS: Record<FilterColumn, string[]> = {
    action: [],
    hand: [],
    phase: [],
}

const PHASE_RANK: Record<AnalysisPhase, number> = { pre: 0, post: 1 }

const PHASE_SHORT: Record<AnalysisPhase, string> = { pre: 'Pre', post: 'Post' }

const SECTIONS = FUNCTIONAL_TASK_METRICS
const FIELDS = SECTIONS.flatMap((section) => section.fields)
const GROUP_STARTS = new Set(
    SECTIONS.flatMap((section) => section.fields.slice(0, 1).map((f) => f.key)),
)
const COLUMN_COUNT = FILTER_COLUMNS.length + FIELDS.length + 1

const VIEWPORT_MARGIN = 16
const PANEL_GAP = 4

const TIME_FORMAT = new Intl.DateTimeFormat(undefined, {
    hour: '2-digit',
    minute: '2-digit',
})

const ICON_BUTTON =
    'inline-flex h-7 w-7 items-center justify-center rounded-md bg-purple-200 text-purple-900 transition-colors hover:bg-purple-300 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-purple-200 lg:h-8 lg:w-8 2xl:h-9 2xl:w-9'

const PAD = 'px-1.5 py-1.5 lg:px-2 2xl:px-3 2xl:py-2'
const TEXT = 'text-[13px] lg:text-sm 2xl:text-base'
const SMALL_TEXT = 'text-[11px] lg:text-xs 2xl:text-sm'

const MENU_ITEM =
    'flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-base text-gray-800 hover:bg-gray-100'

function GroupTitle({ group }: { group: MetricGroup }) {
    const { title, unit } = METRIC_GROUPS[group]
    return (
        <span>
            {title}
            {unit && <span className="hidden min-[1320px]:inline">{` (${unit})`}</span>}
        </span>
    )
}

function metricKeysFor(action: string): Set<string> {
    return new Set(
        metricsForAction(action).flatMap((section) =>
            section.fields.map((field) => field.key),
        ),
    )
}

interface CellValue {
    value: number | null
    tag?: string
}

function cellValue(analysis: Analysis, column: SummaryField): CellValue | null {
    const fields = metricsForAction(analysis.action).flatMap((s) => s.fields)
    const summary = analysis.result?.summary_json
    const row = RANGE_ROWS.find((r) => r.romKey === column.key)
    if (fields.some((f) => f.key === column.key)) {
        return {
            value: summaryValue(summary, column.key),
            ...(row ? { tag: 'range' } : {}),
        }
    }
    const end = row
        ? fields.find((f) => f.key === row.maxKey || f.key === row.minKey)
        : undefined
    if (!row || !end) return null
    return {
        value: summaryValue(summary, end.key),
        tag: end.key === row.maxKey ? 'max' : 'min',
    }
}

function columnLabel(field: SummaryField): string {
    return RANGE_ROWS.find((r) => r.romKey === field.key)?.label ?? field.label
}

function metricSorts(field: SummaryField): SortOption[] {
    return [
        { key: field.key, direction: -1, label: 'Highest first' },
        { key: field.key, direction: 1, label: 'Lowest first' },
    ]
}

function filterValue(analysis: Analysis, column: FilterColumn): string {
    if (column === 'action') return analysis.action
    if (column === 'hand') return analysis.hand
    return analysis.phase ?? 'none'
}

function filterLabel(column: FilterColumn, value: string): string {
    if (column === 'action') return actionName(value)
    if (column === 'hand') return value.charAt(0).toUpperCase() + value.slice(1)
    return value === 'pre' || value === 'post' ? PHASE_BADGE[value] : 'Not set'
}

function sortValue(analysis: Analysis, key: string): string | number | null {
    if (key === 'time') return analysis.created_at
    if (key === 'action') {
        return `${actionName(analysis.action)} ${String(analysis.number).padStart(4, '0')}`
    }
    if (key === 'hand') return analysis.hand
    if (key === 'phase') {
        return analysis.phase === null ? null : PHASE_RANK[analysis.phase]
    }
    if (analysis.status !== 'complete' || !metricKeysFor(analysis.action).has(key)) {
        return null
    }
    return summaryValue(analysis.result?.summary_json, key)
}

function compareAnalyses(a: Analysis, b: Analysis, sort: SortState): number {
    const left = sortValue(a, sort.key)
    const right = sortValue(b, sort.key)
    const newestFirst = b.created_at.localeCompare(a.created_at)
    if (left === null && right === null) return newestFirst
    if (left === null) return 1
    if (right === null) return -1
    const order =
        typeof left === 'number' && typeof right === 'number'
            ? left - right
            : String(left).localeCompare(String(right))
    return order !== 0 ? order * sort.direction : newestFirst
}

export function AnalysisTable({
    patientId,
    visitId,
    analyses,
}: {
    patientId: string
    visitId: string
    analyses: Analysis[]
}) {
    const [sort, setSort] = useState<SortState>(DEFAULT_SORT)
    const [excluded, setExcluded] = useState<Record<FilterColumn, string[]>>(NO_FILTERS)
    const [actionFilter, setActionFilter] = useState<string | null>(null)
    const [panels, setPanels] = useState<Record<string, RowPanel>>({})

    const filterOptions = useMemo<Record<FilterColumn, string[]>>(
        () => ({
            action: orderActions([...new Set(analyses.map((a) => a.action))]),
            hand: [...new Set(analyses.map((a) => a.hand))].sort(),
            phase: ['pre', 'post', 'none'].filter((value) =>
                analyses.some((a) => filterValue(a, 'phase') === value),
            ),
        }),
        [analyses],
    )

    const selectedAction =
        actionFilter !== null && filterOptions.action.includes(actionFilter)
            ? actionFilter
            : null

    const rows = useMemo(
        () =>
            analyses
                .filter(
                    (a) =>
                        (selectedAction === null || a.action === selectedAction) &&
                        FILTER_COLUMNS.every(
                            (column) => !excluded[column].includes(filterValue(a, column)),
                        ),
                )
                .sort((a, b) => compareAnalyses(a, b, sort)),
        [analyses, selectedAction, excluded, sort],
    )

    const filtering =
        selectedAction !== null ||
        FILTER_COLUMNS.some((column) => excluded[column].length > 0)

    const clearFilters = () => {
        setActionFilter(null)
        setExcluded(NO_FILTERS)
    }

    const toggleFilter = (column: FilterColumn, value: string) =>
        setExcluded((current) => ({
            ...current,
            [column]: current[column].includes(value)
                ? current[column].filter((v) => v !== value)
                : [...current[column], value],
        }))

    const setPanel = (analysisId: string, panel: RowPanel | null) =>
        setPanels((current) => {
            const next = Object.fromEntries(
                Object.entries(current).filter(([id]) => id !== analysisId),
            )
            return panel === null ? next : { ...next, [analysisId]: panel }
        })

    return (
        <div className="space-y-2">
            <div className={`flex min-h-7 flex-wrap items-center gap-3 text-gray-600 ${SMALL_TEXT}`}>
                <span>
                    {rows.length} of {analyses.length} assessments
                </span>
                {filtering && (
                    <button
                        type="button"
                        onClick={clearFilters}
                        className="text-blue-700 hover:underline"
                    >
                        Clear filters
                    </button>
                )}
            </div>

            <div className="overflow-x-auto rounded-lg border border-gray-200 bg-white">
                <table className="w-full min-w-[40rem] table-auto border-collapse lg:min-w-[48rem] 2xl:min-w-[60rem]">
                    <thead>
                        <tr>
                            <th
                                colSpan={FILTER_COLUMNS.length}
                                className="px-1.5 pt-2 text-left align-bottom font-normal lg:px-2 2xl:px-3"
                            >
                                <select
                                    aria-label="Filter by action"
                                    value={selectedAction ?? ''}
                                    onChange={(e) => setActionFilter(e.target.value || null)}
                                    className={`w-full min-w-0 rounded border border-gray-300 bg-white px-2 py-1 text-gray-800 ${TEXT}`}
                                >
                                    <option value="">All actions</option>
                                    <ActionOptions values={filterOptions.action} />
                                </select>
                            </th>
                            {SECTIONS.map((section) => (
                                <th
                                    key={section.group}
                                    scope="colgroup"
                                    colSpan={section.fields.length}
                                    className={`border-l border-gray-200 px-1.5 pt-2 text-left font-semibold uppercase tracking-wide text-gray-500 lg:px-2 2xl:px-3 ${SMALL_TEXT}`}
                                >
                                    <span className="flex flex-col items-start gap-1 min-[1320px]:inline-flex min-[1320px]:flex-row min-[1320px]:items-center min-[1320px]:gap-2">
                                        <GroupTitle group={section.group} />
                                        <HelpButton
                                            label={METRIC_GROUPS[section.group].title}
                                            lines={helpLines(METRIC_GROUPS[section.group].help)}
                                        />
                                    </span>
                                </th>
                            ))}
                            <th />
                        </tr>
                        <tr className={`border-b border-gray-200 text-gray-600 ${SMALL_TEXT}`}>
                            {FILTER_COLUMNS.map((column) => (
                                <th
                                    key={column}
                                    scope="col"
                                    className={`w-px whitespace-nowrap text-left align-bottom font-medium ${PAD}`}
                                >
                                    <HeaderMenu
                                        title={COLUMN_LABEL[column]}
                                        align="start"
                                        options={COLUMN_SORTS[column]}
                                        sort={sort}
                                        onSort={setSort}
                                        filter={
                                            column === 'action'
                                                ? undefined
                                                : {
                                                    values: filterOptions[column],
                                                    excluded: excluded[column],
                                                    label: (value) => filterLabel(column, value),
                                                    onToggle: (value) => toggleFilter(column, value),
                                                }
                                        }
                                    />
                                </th>
                            ))}
                            {FIELDS.map((field) => (
                                <th
                                    key={field.key}
                                    scope="col"
                                    className={`text-right align-bottom font-medium ${PAD} ${GROUP_STARTS.has(field.key) ? 'border-l border-gray-200' : ''}`}
                                >
                                    <span className="flex flex-col items-end gap-1 min-[1320px]:inline-flex min-[1320px]:flex-row min-[1320px]:gap-1.5">
                                        <HeaderMenu
                                            title={columnLabel(field)}
                                            align="end"
                                            options={metricSorts(field)}
                                            sort={sort}
                                            onSort={setSort}
                                        />
                                        {field.help && (
                                            <HelpButton
                                                label={field.label}
                                                lines={helpLines(field.help)}
                                                align="end"
                                            />
                                        )}
                                    </span>
                                </th>
                            ))}
                            <th scope="col" className="w-px">
                                <span className="sr-only">Notes, video and options</span>
                            </th>
                        </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-100">
                        {rows.map((analysis) => (
                            <AnalysisRows
                                key={analysis.id}
                                patientId={patientId}
                                visitId={visitId}
                                analysis={analysis}
                                panel={panels[analysis.id] ?? null}
                                onPanel={(panel) => setPanel(analysis.id, panel)}
                            />
                        ))}
                        {rows.length === 0 && (
                            <tr>
                                <td
                                    colSpan={COLUMN_COUNT}
                                    className={`px-3 py-6 text-center text-gray-500 ${TEXT}`}
                                >
                                    No assessments match these filters.
                                </td>
                            </tr>
                        )}
                    </tbody>
                </table>
            </div>
        </div>
    )
}

function AnalysisRows({
    patientId,
    visitId,
    analysis,
    panel,
    onPanel,
}: {
    patientId: string
    visitId: string
    analysis: Analysis
    panel: RowPanel | null
    onPanel: (panel: RowPanel | null) => void
}) {
    const deleteAnalysis = useDeleteAnalysis(patientId, visitId)
    const canPlay = analysis.keep_video && analysis.status === 'complete'
    const time = TIME_FORMAT.format(new Date(analysis.created_at))

    return (
        <>
            <tr>
                <td
                    className={`w-32 whitespace-normal min-[1320px]:w-px min-[1320px]:whitespace-nowrap ${PAD} ${TEXT}`}
                >
                    <div className="font-medium leading-snug text-gray-900 line-clamp-2 min-[1320px]:line-clamp-none">
                        {actionName(analysis.action)}
                    </div>
                    <div className={`whitespace-nowrap text-gray-500 ${SMALL_TEXT}`}>
                        {`#${analysis.number} \u00b7 ${time}`}
                    </div>
                </td>
                <td
                    className={`w-px whitespace-nowrap capitalize text-gray-700 ${PAD} ${TEXT}`}
                >
                    <span className="min-[1320px]:hidden" title={analysis.hand}>
                        {analysis.hand.charAt(0).toUpperCase()}
                    </span>
                    <span className="hidden min-[1320px]:inline">{analysis.hand}</span>
                </td>
                <td className={`w-px whitespace-nowrap ${PAD}`}>
                    <PhasePill phase={analysis.phase} />
                </td>
                {analysis.status === 'complete' ? (
                    FIELDS.map((field) => (
                        <td
                            key={field.key}
                            className={`text-right font-semibold tabular-nums text-gray-900 ${PAD} ${TEXT} ${GROUP_STARTS.has(field.key) ? 'border-l border-gray-200' : ''}`}
                        >
                            <MetricCell cell={cellValue(analysis, field)} unit={field.unit} />
                        </td>
                    ))
                ) : (
                    <td
                        colSpan={FIELDS.length}
                        className={`border-l border-gray-200 ${PAD} ${TEXT}`}
                    >
                        <StatusText analysis={analysis} />
                    </td>
                )}
                <td className={`w-px whitespace-nowrap ${PAD}`}>
                    <div className="hidden items-center justify-end gap-1 min-[1320px]:flex 2xl:gap-1.5">
                        <RowButtons
                            analysis={analysis}
                            panel={panel}
                            onPanel={onPanel}
                            onDelete={() => deleteAnalysis.mutate(analysis.id)}
                            deleting={deleteAnalysis.isPending}
                        />
                    </div>
                    <div className="flex justify-end min-[1320px]:hidden">
                        <Popover
                            label="Notes, video and options"
                            trigger={<IconMore />}
                            triggerClassName={ICON_BUTTON}
                        >
                            {(close) => (
                                <div className="flex items-center gap-1.5">
                                    <RowButtons
                                        analysis={analysis}
                                        panel={panel}
                                        onPanel={(next) => {
                                            onPanel(next)
                                            close()
                                        }}
                                        onDelete={() => deleteAnalysis.mutate(analysis.id)}
                                        deleting={deleteAnalysis.isPending}
                                    />
                                </div>
                            )}
                        </Popover>
                    </div>
                </td>
            </tr>
            {panel === 'video' && canPlay && (
                <tr>
                    <td colSpan={COLUMN_COUNT} className="bg-gray-50 px-3 py-3">
                        <AnalysisVideoPlayer
                            patientId={patientId}
                            visitId={visitId}
                            analysisId={analysis.id}
                        />
                    </td>
                </tr>
            )}
            {panel === 'edit' && (
                <tr>
                    <td colSpan={COLUMN_COUNT} className="bg-gray-50 px-3 pt-3">
                        <AnnotationEditor
                            patientId={patientId}
                            visitId={visitId}
                            analysis={analysis}
                            onDone={() => onPanel(null)}
                        />
                    </td>
                </tr>
            )}
        </>
    )
}

function MetricCell({ cell, unit }: { cell: CellValue | null; unit?: string }) {
    if (cell === null) {
        return <span className="font-normal text-gray-300">-</span>
    }
    return (
        <>
            <span className="block">{formatValue(cell.value, unit)}</span>
            {cell.tag && (
                <span className="block text-[0.75em] font-normal leading-tight text-gray-500">
                    {cell.tag}
                </span>
            )}
        </>
    )
}

function RowButtons({
    analysis,
    panel,
    onPanel,
    onDelete,
    deleting,
}: {
    analysis: Analysis
    panel: RowPanel | null
    onPanel: (panel: RowPanel | null) => void
    onDelete: () => void
    deleting: boolean
}) {
    const annotations = annotationsOf(analysis)
    const canPlay = analysis.keep_video && analysis.status === 'complete'

    return (
        <>
            <Popover
                label="Notes"
                trigger={<IconNotes />}
                triggerClassName={ICON_BUTTON}
                disabled={!hasAnnotationText(annotations)}
            >
                {() => (
                    <div className="max-w-xs p-1">
                        <AnnotationSummary annotations={annotations} />
                    </div>
                )}
            </Popover>
            <button
                type="button"
                aria-label={panel === 'video' ? 'Hide video' : 'Show video'}
                title={panel === 'video' ? 'Hide video' : 'Show video'}
                aria-expanded={panel === 'video'}
                disabled={!canPlay}
                onClick={() => onPanel(panel === 'video' ? null : 'video')}
                className={ICON_BUTTON}
            >
                {panel === 'video' ? <IconCollapse /> : <IconVideo />}
            </button>
            <Popover
                label="Options"
                trigger={<IconSettings />}
                triggerClassName={ICON_BUTTON}
            >
                {(close) => (
                    <div className="flex flex-col items-stretch gap-2">
                        <Button
                            variant="secondary"
                            icon={<IconEdit />}
                            onClick={() => {
                                onPanel('edit')
                                close()
                            }}
                        >
                            Edit details
                        </Button>
                        <ConfirmButton
                            label="Delete"
                            confirmLabel="Delete analysis"
                            onConfirm={onDelete}
                            pending={deleting}
                            pendingLabel="Deleting..."
                        />
                    </div>
                )}
            </Popover>
        </>
    )
}

function StatusText({ analysis }: { analysis: Analysis }) {
    if (analysis.status === 'failed') {
        return (
            <span className="block truncate text-red-700">
                Analysis failed: {analysis.error_message ?? 'unknown error'}
            </span>
        )
    }
    return (
        <span className="flex items-center gap-2 text-gray-600">
            <span className="inline-block h-3 w-3 animate-pulse rounded-full bg-blue-500" />
            Processing...
        </span>
    )
}

function PhasePill({ phase }: { phase: AnalysisPhase | null }) {
    if (phase === null) return <span className="text-gray-300">-</span>
    return (
        <span
            className={`rounded px-2 py-0.5 font-medium ring-1 ${SMALL_TEXT} ${phase === 'pre'
                ? 'bg-amber-50 text-amber-800 ring-amber-200'
                : 'bg-teal-50 text-teal-800 ring-teal-200'
                }`}
        >
            {PHASE_SHORT[phase]}
        </span>
    )
}

function HeaderMenu({
    title,
    align,
    options,
    sort,
    onSort,
    filter,
}: {
    title: string
    align: PopoverAlign
    options: SortOption[]
    sort: SortState
    onSort: (sort: SortState) => void
    filter?: {
        values: string[]
        excluded: string[]
        label: (value: string) => string
        onToggle: (value: string) => void
    }
}) {
    const sortedHere = options.some((option) => option.key === sort.key)
    const filtered = filter !== undefined && filter.excluded.length > 0
    const icon = filtered ? (
        <IconFilter size={14} />
    ) : sortedHere ? (
        sort.direction < 0 ? (
            <IconSortDown size={14} />
        ) : (
            <IconSortUp size={14} />
        )
    ) : (
        <IconExpand size={14} />
    )

    return (
        <Popover
            label={`Sort and filter ${title}`}
            align={align}
            trigger={
                <>
                    <span>{title}</span>
                    <span className="mb-0.5 shrink-0">{icon}</span>
                </>
            }
            triggerClassName={`-mx-1 inline-flex items-end gap-1 rounded px-1 py-0.5 font-medium leading-snug hover:bg-gray-100 hover:text-gray-900 ${align === 'end' ? 'text-right' : 'text-left'} ${sortedHere || filtered ? 'text-gray-900' : ''}`}
        >
            {(close) => (
                <div className="flex min-w-48 flex-col">
                    {options.map((option) => {
                        const active =
                            option.key === sort.key && option.direction === sort.direction
                        return (
                            <button
                                key={option.label}
                                type="button"
                                onClick={() => {
                                    onSort({ key: option.key, direction: option.direction })
                                    close()
                                }}
                                className={MENU_ITEM}
                            >
                                <span className="inline-flex w-4 shrink-0 justify-center">
                                    {active && <IconKeep size={16} />}
                                </span>
                                {option.label}
                            </button>
                        )
                    })}
                    {filter && filter.values.length > 0 && (
                        <>
                            <hr className="my-1 border-gray-200" />
                            {filter.values.map((value) => (
                                <label key={value} className={`${MENU_ITEM} cursor-pointer`}>
                                    <input
                                        type="checkbox"
                                        checked={!filter.excluded.includes(value)}
                                        onChange={() => filter.onToggle(value)}
                                        className="h-4 w-4"
                                    />
                                    {filter.label(value)}
                                </label>
                            ))}
                        </>
                    )}
                </div>
            )}
        </Popover>
    )
}

function Popover({
    label,
    trigger,
    triggerClassName,
    disabled = false,
    align = 'end',
    children,
}: {
    label: string
    trigger: ReactNode
    triggerClassName: string
    disabled?: boolean
    align?: PopoverAlign
    children: (close: () => void) => ReactNode
}) {
    const [open, setOpen] = useState(false)
    const [position, setPosition] = useState<Position | null>(null)
    const containerRef = useRef<HTMLSpanElement>(null)
    const buttonRef = useRef<HTMLButtonElement>(null)
    const panelRef = useRef<HTMLDivElement>(null)
    const panelId = useId()

    const close = () => {
        setOpen(false)
        setPosition(null)
    }

    useEffect(() => {
        if (!open) return
        const handlePointerDown = (event: PointerEvent) => {
            if (
                event.target instanceof Node &&
                containerRef.current?.contains(event.target)
            ) {
                return
            }
            setOpen(false)
            setPosition(null)
        }
        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.key !== 'Escape') return
            setOpen(false)
            setPosition(null)
        }
        document.addEventListener('pointerdown', handlePointerDown)
        document.addEventListener('keydown', handleKeyDown)
        return () => {
            document.removeEventListener('pointerdown', handlePointerDown)
            document.removeEventListener('keydown', handleKeyDown)
        }
    }, [open])

    useLayoutEffect(() => {
        if (!open) return
        const place = () => {
            const button = buttonRef.current
            const panel = panelRef.current
            if (!button || !panel) return
            const anchor = button.getBoundingClientRect()
            const width = panel.offsetWidth
            const viewportWidth = document.documentElement.clientWidth
            const preferred = align === 'end' ? anchor.right - width : anchor.left
            const left = Math.max(
                VIEWPORT_MARGIN,
                Math.min(preferred, viewportWidth - VIEWPORT_MARGIN - width),
            )
            setPosition({ top: anchor.bottom + PANEL_GAP, left })
        }
        place()
        const observer = new ResizeObserver(place)
        if (panelRef.current) observer.observe(panelRef.current)
        window.addEventListener('scroll', place, true)
        window.addEventListener('resize', place)
        return () => {
            observer.disconnect()
            window.removeEventListener('scroll', place, true)
            window.removeEventListener('resize', place)
        }
    }, [open, align])

    return (
        <span ref={containerRef} className="relative inline-flex">
            <button
                ref={buttonRef}
                type="button"
                aria-label={label}
                title={label}
                aria-expanded={open}
                aria-controls={open ? panelId : undefined}
                disabled={disabled}
                onClick={() => (open ? close() : setOpen(true))}
                className={triggerClassName}
            >
                {trigger}
            </button>
            {open && (
                <div
                    ref={panelRef}
                    id={panelId}
                    role="dialog"
                    aria-label={label}
                    style={{
                        top: position?.top ?? 0,
                        left: position?.left ?? 0,
                        visibility: position ? 'visible' : 'hidden',
                    }}
                    className="fixed z-40 w-max max-w-[min(24rem,calc(100vw-2rem))] rounded-lg border border-gray-200 bg-white p-2 text-left text-base font-normal normal-case tracking-normal text-gray-900 shadow-lg"
                >
                    {children(close)}
                </div>
            )}
        </span>
    )
}