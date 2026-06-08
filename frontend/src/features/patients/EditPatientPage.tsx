import { useState } from 'react'
import type { SyntheticEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { usePatient, useUpdatePatient } from '@/features/patients/api'
import type { Patient } from '@/types/models'

export function EditPatientPage() {
    const { patientId } = useParams()
    if (!patientId) {
        return <p>Missing patient id.</p>
    }
    return <EditPatientLoader patientId={patientId} />
}

function EditPatientLoader({ patientId }: { patientId: string }) {
    const patientQuery = usePatient(patientId)

    if (patientQuery.isLoading) return <p>Loading patient…</p>
    if (patientQuery.isError || !patientQuery.data) {
        return <p style={{ color: 'crimson' }}>Could not load patient.</p>
    }

    // The inner form initialises its state from this patient. Because the
    // form only mounts once the data exists, useState can seed directly —
    // no effect needed.
    return <EditPatientForm patient={patientQuery.data} />
}

function EditPatientForm({ patient }: { patient: Patient }) {
    const navigate = useNavigate()
    const updatePatient = useUpdatePatient(patient.id)

    const [name, setName] = useState(patient.name)
    const [dateOfBirth, setDateOfBirth] = useState(patient.date_of_birth)
    const [participantCode, setParticipantCode] = useState(
        patient.participant_code,
    )

    const handleSubmit = (e: SyntheticEvent) => {
        e.preventDefault()
        updatePatient.mutate(
            {
                name,
                date_of_birth: dateOfBirth,
                participant_code: participantCode,
            },
            {
                onSuccess: () => navigate(`/patients/${patient.id}`),
            },
        )
    }

    return (
        <div style={{ maxWidth: 420 }}>
            <p>
                <Link to={`/patients/${patient.id}`}>← Back to patient</Link>
            </p>
            <h1>Edit patient</h1>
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
                {updatePatient.isError && (
                    <p style={{ color: 'crimson' }}>
                        Could not save changes. The participant code may already be in use.
                    </p>
                )}
                <button type="submit" disabled={updatePatient.isPending}>
                    {updatePatient.isPending ? 'Saving…' : 'Save changes'}
                </button>
            </form>
        </div>
    )
}