import { useState } from 'react'
import type { SyntheticEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useCreatePatient } from '@/features/patients/api'

export function NewPatientPage() {
  const navigate = useNavigate()
  const createPatient = useCreatePatient()

  const [name, setName] = useState('')
  const [dateOfBirth, setDateOfBirth] = useState('')
  const [participantCode, setParticipantCode] = useState('')

  const handleSubmit = (e: SyntheticEvent) => {
    e.preventDefault()
    createPatient.mutate(
      {
        name,
        date_of_birth: dateOfBirth,
        participant_code: participantCode,
      },
      {
        onSuccess: (patient) => navigate(`/patients/${patient.id}`),
      },
    )
  }

  return (
    <div style={{ maxWidth: 420 }}>
      <p>
        <Link to="/">← All patients</Link>
      </p>
      <h1>New patient</h1>
      <form onSubmit={handleSubmit}>
        <div style={{ marginBottom: '1rem' }}>
          <label htmlFor="name" style={{ display: 'block' }}>
            Name
          </label>
          <input
            id="name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            style={{ width: '100%' }}
          />
        </div>
        <div style={{ marginBottom: '1rem' }}>
          <label htmlFor="dob" style={{ display: 'block' }}>
            Date of birth
          </label>
          <input
            id="dob"
            type="date"
            value={dateOfBirth}
            onChange={(e) => setDateOfBirth(e.target.value)}
            required
            style={{ width: '100%' }}
          />
        </div>
        <div style={{ marginBottom: '1rem' }}>
          <label htmlFor="code" style={{ display: 'block' }}>
            Participant code
          </label>
          <input
            id="code"
            value={participantCode}
            onChange={(e) => setParticipantCode(e.target.value)}
            required
            style={{ width: '100%' }}
          />
        </div>
        {createPatient.isError && (
          <p style={{ color: 'crimson' }}>
            Could not create patient. The participant code may already be in
            use.
          </p>
        )}
        <button type="submit" disabled={createPatient.isPending}>
          {createPatient.isPending ? 'Creating…' : 'Create patient'}
        </button>
      </form>
    </div>
  )
}
