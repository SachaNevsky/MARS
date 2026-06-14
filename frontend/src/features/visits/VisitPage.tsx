import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  useCreateVisit,
  useDeleteVisit,
  useUpdateVisit,
  useVisit,
} from '@/features/visits/api'
import { ConfirmButton } from '@/shared/components/ConfirmButton'
import { Button } from '@/shared/components/ui/Button'
import { TextArea } from '@/shared/components/ui/TextArea'
import { formatDate, formatDateTime } from '@/shared/format'
import type { Visit } from '@/types/models'

export function VisitPage() {
  const { patientId, visitId } = useParams()
  if (!patientId) return <p>Missing patient id.</p>

  // "new" mode: no visit exists yet. Created on first save.
  if (!visitId) {
    return <NewAssessment patientId={patientId} />
  }
  return <VisitLoader patientId={patientId} visitId={visitId} />
}

// --- New (unsaved) assessment ---
function NewAssessment({ patientId }: { patientId: string }) {
  const navigate = useNavigate()
  const createVisit = useCreateVisit(patientId)
  const [notes, setNotes] = useState('')

  const today = new Date().toISOString().slice(0, 10)

  const handleSave = () => {
    const trimmed = notes.trim()
    if (trimmed.length === 0) return // don't create a blank assessment
    createVisit.mutate(
      { date: today, notes: trimmed },
      {
        onSuccess: (visit) =>
          // Replace the URL with the real visit so refreshes work and
          // there's no duplicate "new" page in history.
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
          Nothing is saved until you save.
        </span>
        {createVisit.isError && (
          <span className="text-sm text-red-600">Save failed</span>
        )}
      </div>
    </div>
  )
}

// --- Existing visit ---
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
    </div>
  )
}
