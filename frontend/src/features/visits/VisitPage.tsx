import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  useDeleteVisit,
  useUpdateVisit,
  useVisit,
} from '@/features/visits/api'
import { ConfirmButton } from '@/shared/components/ConfirmButton'
import { formatDate } from '@/shared/format'
import type { Visit } from '@/types/models'

export function VisitPage() {
  const { patientId, visitId } = useParams()
  if (!patientId || !visitId) {
    return <p>Missing visit identifiers.</p>
  }
  return <VisitLoader patientId={patientId} visitId={visitId} />
}

function VisitLoader({
  patientId,
  visitId,
}: {
  patientId: string
  visitId: string
}) {
  const visitQuery = useVisit(patientId, visitId)

  if (visitQuery.isLoading) return <p>Loading visit…</p>
  if (visitQuery.isError || !visitQuery.data) {
    return <p style={{ color: 'crimson' }}>Could not load visit.</p>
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
    <div>
      <p>
        <Link to={`/patients/${patientId}`}>← Back to patient</Link>
      </p>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <h1>Visit · {formatDate(visit.date)}</h1>
        <ConfirmButton
          label="Delete visit"
          confirmLabel="Delete visit"
          onConfirm={handleDelete}
          pending={deleteVisit.isPending}
          pendingLabel="Deleting…"
        />
      </div>

      <h2>SOAP note</h2>
      <textarea
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        rows={16}
        style={{ width: '100%', fontFamily: 'inherit', fontSize: '1rem' }}
        placeholder="S: subjective&#10;O: objective&#10;A: assessment&#10;P: plan"
      />
      <div style={{ marginTop: '0.5rem' }}>
        <button onClick={handleSave} disabled={updateVisit.isPending}>
          {updateVisit.isPending ? 'Saving…' : 'Save note'}
        </button>
        {updateVisit.isSuccess && !updateVisit.isPending && (
          <span style={{ marginLeft: '0.5rem', color: 'green' }}>Saved</span>
        )}
        {updateVisit.isError && (
          <span style={{ marginLeft: '0.5rem', color: 'crimson' }}>
            Save failed
          </span>
        )}
      </div>
    </div>
  )
}