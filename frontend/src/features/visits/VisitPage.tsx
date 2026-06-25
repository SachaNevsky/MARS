import { useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ApiError } from '@/shared/api/client'
import {
  useCreateVisit,
  useDeleteVisit,
  useUpdateVisit,
  useVisit,
} from '@/features/visits/api'
import {
  useCreateAnalysis,
  useAnalysis,
  useVisitAnalyses,
} from '@/features/analyses/api'
import { ConfirmButton } from '@/shared/components/ConfirmButton'
import { Button } from '@/shared/components/ui/Button'
import { TextArea } from '@/shared/components/ui/TextArea'
import { formatDate, formatDateTime } from '@/shared/format'
import type { Analysis, KinematicsRow, Visit } from '@/types/models'

export function VisitPage() {
  const { patientId, visitId } = useParams()
  if (!patientId) return <p>Missing patient id.</p>
  if (!visitId) {
    return <NewAssessment patientId={patientId} />
  }
  return <VisitLoader patientId={patientId} visitId={visitId} />
}

function NewAssessment({ patientId }: { patientId: string }) {
  const navigate = useNavigate()
  const createVisit = useCreateVisit(patientId)
  const [notes, setNotes] = useState('')

  const today = new Date().toISOString().slice(0, 10)

  const handleSave = () => {
    const trimmed = notes.trim()
    if (trimmed.length === 0) return
    createVisit.mutate(
      { date: today, notes: trimmed },
      {
        onSuccess: (visit) =>
          navigate(`/patients/${patientId}/visits/${visit.id}`, {
            replace: true,
          }),
      },
    )
  }

  return (
    <div className="space-y-4">
      <p>
        <Link
          to={`/patients/${patientId}`}
          className="text-sm text-blue-700 hover:underline"
        >
          ← Back to patient
        </Link>
      </p>

      <h1 className="text-2xl font-bold text-gray-900">
        New Arm Movement Assessment
      </h1>
      <p className="text-sm text-gray-500">{formatDate(today)}</p>

      <h2 className="text-sm font-semibold text-gray-700">SOAP note</h2>
      <TextArea
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        rows={16}
        className="w-full"
        placeholder="S: subjective&#10;O: objective&#10;A: assessment&#10;P: plan"
      />
      <div className="flex items-center gap-2">
        <Button
          onClick={handleSave}
          disabled={createVisit.isPending || notes.trim().length === 0}
        >
          {createVisit.isPending ? 'Saving…' : 'Save assessment'}
        </Button>
        <span className="text-sm text-gray-500">
          Save the assessment to begin uploading videos for analysis.
        </span>
        {createVisit.isError && (
          <span className="text-sm text-red-600">Save failed</span>
        )}
      </div>
    </div>
  )
}

function VisitLoader({
  patientId,
  visitId,
}: {
  patientId: string
  visitId: string
}) {
  const visitQuery = useVisit(patientId, visitId)

  if (visitQuery.isLoading) return <p className="text-gray-500">Loading…</p>
  if (visitQuery.isError || !visitQuery.data) {
    return <p className="text-red-600">Could not load visit.</p>
  }
  return <VisitEditor patientId={patientId} visit={visitQuery.data} />
}

function VisitEditor({
  patientId,
  visit,
}: {
  patientId: string
  visit: Visit
}) {
  const navigate = useNavigate()
  const updateVisit = useUpdateVisit(patientId, visit.id)
  const deleteVisit = useDeleteVisit(patientId)

  const [notes, setNotes] = useState(visit.notes)

  const handleSave = () => {
    updateVisit.mutate({ notes })
  }

  const handleDelete = () => {
    deleteVisit.mutate(visit.id, {
      onSuccess: () => navigate(`/patients/${patientId}`),
    })
  }

  return (
    <div className="space-y-4">
      <p>
        <Link
          to={`/patients/${patientId}`}
          className="text-sm text-blue-700 hover:underline"
        >
          ← Back to patient
        </Link>
      </p>

      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">
          Visit · {formatDate(visit.date)}
        </h1>
        <ConfirmButton
          label="Delete visit"
          confirmLabel="Delete visit"
          onConfirm={handleDelete}
          pending={deleteVisit.isPending}
          pendingLabel="Deleting…"
        />
      </div>

      <p className="text-xs text-gray-500">
        Created {formatDateTime(visit.created_at)} · Last updated{' '}
        {formatDateTime(visit.updated_at)}
      </p>

      <h2 className="text-sm font-semibold text-gray-700">SOAP note</h2>
      <TextArea
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        rows={16}
        className="w-full"
        placeholder="S: subjective&#10;O: objective&#10;A: assessment&#10;P: plan"
      />
      <div className="flex items-center gap-2">
        <Button onClick={handleSave} disabled={updateVisit.isPending}>
          {updateVisit.isPending ? 'Saving…' : 'Save note'}
        </Button>
        {updateVisit.isSuccess && !updateVisit.isPending && (
          <span className="text-sm text-green-600">Saved</span>
        )}
        {updateVisit.isError && (
          <span className="text-sm text-red-600">Save failed</span>
        )}
      </div>

      <hr className="border-gray-200" />
      <AnalysisSection patientId={patientId} visitId={visit.id} />
    </div>
  )
}

// --- Arm movement analysis ---

const ACTIONS = [
  { value: 'drink', label: 'Drink' },
  { value: 'fugla', label: 'Fugla' },
  { value: 'shoulder_rom', label: 'Shoulder ROM' },
]
const HANDS = [
  { value: 'left', label: 'Left' },
  { value: 'right', label: 'Right' },
]

function actionLabel(value: string): string {
  return ACTIONS.find((a) => a.value === value)?.label ?? value
}

function AnalysisSection({
  patientId,
  visitId,
}: {
  patientId: string
  visitId: string
}) {
  const analysesQuery = useVisitAnalyses(patientId, visitId)
  const analyses = analysesQuery.data ?? []

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-gray-900">
        Arm Movement Analysis
      </h2>

      <UploadForm patientId={patientId} visitId={visitId} />

      {analyses.length === 0 ? (
        <p className="text-sm text-gray-500">
          No analyses yet. Upload a video above to start.
        </p>
      ) : (
        <div className="space-y-3">
          {analyses.map((a) => (
            <AnalysisCard
              key={a.id}
              patientId={patientId}
              visitId={visitId}
              analysisId={a.id}
              initial={a}
            />
          ))}
        </div>
      )}
    </div>
  )
}

function UploadForm({
  patientId,
  visitId,
}: {
  patientId: string
  visitId: string
}) {
  const createAnalysis = useCreateAnalysis(patientId, visitId)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [video, setVideo] = useState<File | null>(null)
  const [action, setAction] = useState('drink')
  const [hand, setHand] = useState('left')
  const [keepVideo, setKeepVideo] = useState(false)

  const handleRun = () => {
    if (!video) return
    createAnalysis.mutate(
      { video, action, hand, keepVideo },
      {
        onSuccess: () => {
          // Clear the form so another video can be uploaded.
          setVideo(null)
          if (fileInputRef.current) fileInputRef.current.value = ''
        },
      },
    )
  }

  return (
    <div className="space-y-3 rounded-lg border border-gray-200 p-4">
      <div className="flex flex-wrap items-end gap-4">
        <div className="flex flex-col gap-1 text-sm">
          <span className="font-medium text-gray-700">Video</span>
          <div className="flex items-center gap-2">
            <input
              ref={fileInputRef}
              type="file"
              accept="video/*"
              onChange={(e) => setVideo(e.target.files?.[0] ?? null)}
              className="hidden"
            />
            <Button
              variant="secondary"
              onClick={() => fileInputRef.current?.click()}
            >
              Browse…
            </Button>
            <span className="max-w-40 truncate text-gray-500">
              {video?.name ?? 'No file selected'}
            </span>
          </div>
        </div>

        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium text-gray-700">Action</span>
          <select
            value={action}
            onChange={(e) => setAction(e.target.value)}
            className="rounded border border-gray-300 px-2 py-1.5 text-sm"
          >
            {ACTIONS.map((a) => (
              <option key={a.value} value={a.value}>
                {a.label}
              </option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium text-gray-700">Hand</span>
          <select
            value={hand}
            onChange={(e) => setHand(e.target.value)}
            className="rounded border border-gray-300 px-2 py-1.5 text-sm"
          >
            {HANDS.map((h) => (
              <option key={h.value} value={h.value}>
                {h.label}
              </option>
            ))}
          </select>
        </label>

        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={keepVideo}
            onChange={(e) => setKeepVideo(e.target.checked)}
          />
          <span className="text-gray-700">Keep video after processing</span>
        </label>

        <Button onClick={handleRun} disabled={!video || createAnalysis.isPending}>
          {createAnalysis.isPending ? 'Uploading…' : 'Run Analysis'}
        </Button>
      </div>
      {createAnalysis.isError && (
        <p className="text-sm text-red-600">
          {createAnalysis.error instanceof ApiError
            ? createAnalysis.error.message
            : 'Upload failed. Try again.'}
        </p>
      )}
    </div>
  )
}

function AnalysisCard({
  patientId,
  visitId,
  analysisId,
  initial,
}: {
  patientId: string
  visitId: string
  analysisId: string
  initial: Analysis
}) {
  const { data } = useAnalysis(patientId, visitId, analysisId)
  const analysis = data ?? initial

  return (
    <div className="rounded-lg border border-gray-200 p-4">
      <div className="mb-2 flex items-baseline justify-between">
        <span className="font-medium text-gray-900">
          {actionLabel(analysis.action)} · {analysis.hand}
        </span>
        <span className="text-xs text-gray-500">
          {formatDateTime(analysis.created_at)}
        </span>
      </div>
      <AnalysisBody analysis={analysis} />
    </div>
  )
}

function AnalysisBody({ analysis }: { analysis: Analysis }) {
  if (analysis.status === 'queued' || analysis.status === 'processing') {
    return (
      <div className="flex items-center gap-2 text-sm text-gray-600">
        <span className="inline-block h-3 w-3 animate-pulse rounded-full bg-blue-500" />
        Processing… (this can take a minute)
      </div>
    )
  }

  if (analysis.status === 'failed') {
    return (
      <div className="rounded border border-red-200 bg-red-50 p-3 text-sm text-red-700">
        Analysis failed: {analysis.error_message ?? 'unknown error'}
      </div>
    )
  }

  const rows = analysis.result?.kinematics_json ?? []
  return (
    <div className="space-y-2">
      <span className="inline-block rounded bg-green-100 px-2 py-0.5 text-sm font-semibold text-green-800">
        OKAY
      </span>
      <KinematicsHead rows={rows} />
    </div>
  )
}
function KinematicsHead({ rows }: { rows: KinematicsRow[] }) {
  const head = rows.slice(0, 5)
  if (head.length === 0) {
    return <p className="text-sm text-gray-500">No kinematics data.</p>
  }
  // All columns, derived from the data so it tracks the pipeline output.
  const columns = Object.keys(head[0]) as (keyof KinematicsRow)[]
  return (
    <div className="overflow-x-auto">
      <table className="text-sm">
        <thead>
          <tr className="text-left text-gray-600">
            {columns.map((c) => (
              <th key={c} className="whitespace-nowrap px-2 py-1 font-medium">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {head.map((row, i) => (
            <tr key={i} className="border-t border-gray-100">
              {columns.map((c) => (
                <td key={c} className="px-2 py-1 tabular-nums">
                  {row[c].toFixed(2)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
