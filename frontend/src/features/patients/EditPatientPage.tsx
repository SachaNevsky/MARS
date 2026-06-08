import { useEffect, useState } from 'react'
import type { SyntheticEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { usePatient, useUpdatePatient } from '@/features/patients/api'

export function EditPatientPage() {
    const { patientId } = useParams()
    if (!patientId) {
        return <p>Missing patient id.</p>
    }
    return <EditPatient patientId={patientId} />
}

function EditPatient({ patientId }: { patientId: string }) {
    const navigate = useNavigate()
    const patientQuery = usePatient(patientId)
    const updatePatient = useUpdatePatient(patientId)

    const [name, setName] = useState('')
    const [dateOfBirth, setDateOfBirth] = useState('')
    const [participantCode, setParticipantCode] = useState('')
    const [loaded, setLoaded] = useState(false)

    // Seed the form once when the patient loads.
    useEffect(() => {
        if (patientQuery.data && !loaded) {
            setName(patientQuery.data.name)
            setDateOfBirth(patientQuery.data.date_of_birth)
            setParticipantCode(patientQuery.data.participant_code)
            setLoaded(true)
        }
    }, [patientQuery.data, loaded])

    if (patientQuery.isLoading) return <p>Loading patient…</p>
    if (patientQuery.isError || !patientQuery.data) {
        return <p style={{ color: 'crimson' }}>Could not load patient.</p>
    }

    const handleSubmit = (e: SyntheticEvent) => {
        e.preventDefault()
        updatePatient.mutate(
            {
                name,
                date_of_birth: dateOfBirth,
                participant_code: participantCode,
            },
            {
                onSuccess: () => navigate(`/patients/${patientId}`),
            },
        )
    }

    return (
        <div style={{ maxWidth: 420 }}>
            <p>
                <Link to={`/patients/${patientId}`}>← Back to patient</Link>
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