import { useState } from 'react'
import type { SyntheticEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { usePatient, useDeletePatient } from '@/features/patients/api'
import { useCreateVisit, useVisits } from '@/features/visits/api'
import { ConfirmButton } from '@/shared/components/ConfirmButton'
import { formatDate } from '@/shared/format'

export function PatientDetailPage() {
  const { patientId } = useParams()
  if (!patientId) {
    return <p>Missing patient id.</p>
  }
  return <PatientDetail patientId={patientId} />
}

function PatientDetail({ patientId }: { patientId: string }) {
  const navigate = useNavigate()
  const patientQuery = usePatient(patientId)
  const visitsQuery = useVisits(patientId)
  const createVisit = useCreateVisit(patientId)
  const deletePatient = useDeletePatient()

  const today = new Date().toISOString().slice(0, 10)
  const [date, setDate] = useState(today)

  const handleCreate = (e: SyntheticEvent) => {
    e.preventDefault()
    createVisit.mutate(
      { date, notes: '' },
      { onSuccess: () => setDate(today) },
    )
  }

  const handleDelete = () => {
    deletePatient.mutate(patientId, {
      onSuccess: () => navigate('/'),
    })
  }

  if (patientQuery.isLoading) return <p>Loading patient…</p>
  if (patientQuery.isError || !patientQuery.data) {
    return <p style={{ color: 'crimson' }}>Could not load patient.</p>
  }

  const patient = patientQuery.data

  return (
    <div>
      <p>
        <Link to="/">← All patients</Link>
      </p>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <h1>{patient.name}</h1>
        <span style={{ display: 'inline-flex', gap: '0.5rem' }}>
          <Link to={`/patients/${patientId}/edit`}>
            <button>Edit</button>
          </Link>
          <ConfirmButton
            label="Delete"
            confirmLabel="Delete patient"
            onConfirm={handleDelete}
            pending={deletePatient.isPending}
            pendingLabel="Deleting…"
          />
        </span>
      </div>
      <p style={{ color: '#666' }}>
        {patient.participant_code} · DOB {formatDate(patient.date_of_birth)}
      </p>

      <h2>Visits</h2>

      <form onSubmit={handleCreate} style={{ marginBottom: '1rem' }}>
        <input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          required
        />
        <button
          type="submit"
          disabled={createVisit.isPending}
          style={{ marginLeft: '0.5rem' }}
        >
          {createVisit.isPending ? 'Adding…' : 'Add visit'}
        </button>
      </form>

      {visitsQuery.isLoading && <p>Loading visits…</p>}
      {visitsQuery.isError && (
        <p style={{ color: 'crimson' }}>Could not load visits.</p>
      )}
      {visitsQuery.data && visitsQuery.data.length === 0 && (
        <p>No visits yet.</p>
      )}
      {visitsQuery.data && visitsQuery.data.length > 0 && (
        <ul>
          {visitsQuery.data.map((visit) => (
            <li key={visit.id}>
              <Link to={`/patients/${patientId}/visits/${visit.id}`}>
                {formatDate(visit.date)}
              </Link>
              {visit.notes && (
                <span style={{ color: '#888' }}>
                  {' '}
                  — {visit.notes.slice(0, 60)}
                  {visit.notes.length > 60 ? '…' : ''}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
