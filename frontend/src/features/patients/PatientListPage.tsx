import { Link } from 'react-router-dom'
import { usePatients } from '@/features/patients/api'

export function PatientListPage() {
  const { data: patients, isLoading, isError, error } = usePatients()

  if (isLoading) {
    return <p>Loading patients…</p>
  }

  if (isError) {
    return (
      <div>
        <h1>Patients</h1>
        <p style={{ color: 'crimson' }}>
          Could not load patients: {error.message}
        </p>
        <p style={{ color: '#666', fontSize: '0.9rem' }}>
          (Expected for now - the backend API does not exist yet.)
        </p>
      </div>
    )
  }

  return (
    <div>
      <h1>Patients</h1>
      {patients && patients.length > 0 ? (
        <ul>
          {patients.map((patient) => (
            <li key={patient.id}>
              <Link to={`/patients/${patient.id}`}>
                {patient.name} ({patient.participant_code})
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p>No patients yet.</p>
      )}
    </div>
  )
}
