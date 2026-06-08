import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  useDeleteVisit,
  useUpdateVisit,
  useVisit,
} from '@/features/visits/api'
import { ConfirmButton } from '@/shared/components/ConfirmButton'
import { formatDate } from '@/shared/format'

export function VisitPage() {
  const { patientId, visitId } = useParams()
  if (!patientId || !visitId) {
    return <p>Missing visit identifiers.</p>
  }
  return <VisitEditor patientId={patientId} visitId={visitId} />
}

function VisitEditor({
  patientId,
  visitId,
}: {
  patientId: string
  visitId: string
}) {
  const navigate = useNavigate()
  const visitQuery = useVisit(patientId, visitId)
  const updateVisit = useUpdateVisit(patientId, visitId)
  const deleteVisit = useDeleteVisit(patientId)

  const [notes, setNotes] = useState('')
  const [loaded, setLoaded] = useState(false)

  useEffect(() => {
    if (visitQuery.data && !loaded) {
      setNotes(visitQuery.data.notes)
      setLoaded(true)
    }
  }, [visitQuery.data, loaded])

  if (visitQuery.isLoading) return <p>Loading visit…</p>
  if (visitQuery.isError || !visitQuery.data) {
    return <p style={{ color: 'crimson' }}>Could not load visit.</p>
  }

  const visit = visitQuery.data

  const handleSave = () => {
    updateVisit.mutate({ notes })
  }

  const handleDelete = () => {
    deleteVisit.mutate(visitId, {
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
